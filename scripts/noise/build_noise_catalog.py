#!/usr/bin/env python3
"""Build a unified noise catalog JSONL with train/val splits and active segments.

Sources are expected under a common root (default: data/processed/noises_16k)
with top-level folders such as:
  - musan
  - demand
  - aihub_130
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

import numpy as np
import soundfile as sf


@dataclass
class Segment:
    start_sample: int
    end_sample: int
    duration_ms: float
    rms_dbfs: float
    peak_dbfs: float

    def to_json(self) -> Dict[str, float]:
        return {
            "start_sample": self.start_sample,
            "end_sample": self.end_sample,
            "duration_ms": round(self.duration_ms, 3),
            "rms_dbfs": round(self.rms_dbfs, 3),
            "peak_dbfs": round(self.peak_dbfs, 3),
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-root",
        type=Path,
        default=Path("data/processed/noises_16k"),
        help="Root directory containing processed noise sources.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/noise_catalog.jsonl"),
        help="Destination JSONL path.",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("data/processed/noise_catalog.summary.json"),
        help="Path to write summary statistics JSON.",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        default=None,
        help="Optional subset of sources to process (defaults to all top-level dirs).",
    )
    parser.add_argument(
        "--demand-val-scenes",
        type=str,
        default="NRIVER,OOFFICE,STRAFFIC",
        help="Comma-separated list of DEMAND scenes to reserve for validation.",
    )
    parser.add_argument(
        "--musan-val-percent",
        type=float,
        default=10.0,
        help="Validation percentage for MUSAN (applied per category).",
    )
    parser.add_argument(
        "--frame-ms",
        type=float,
        default=25.0,
        help="Frame size in milliseconds for RMS analysis.",
    )
    parser.add_argument(
        "--hop-ms",
        type=float,
        default=10.0,
        help="Hop size in milliseconds for RMS analysis.",
    )
    parser.add_argument(
        "--min-segment-ms",
        type=float,
        default=200.0,
        help="Minimum active segment duration in milliseconds.",
    )
    parser.add_argument(
        "--base-threshold-db",
        type=float,
        default=-60.0,
        help="Floor for dynamic RMS threshold (dBFS).",
    )
    parser.add_argument(
        "--dynamic-range-db",
        type=float,
        default=40.0,
        help="Dynamic offset from max frame level (dB) to set the activity threshold.",
    )
    parser.add_argument(
        "--quiet-ratio",
        type=float,
        default=0.05,
        help="Active ratio below which a file is tagged as quiet.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional limit on number of files per source (for debugging).",
    )
    return parser.parse_args()


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in normalized.lower())
    return "_".join(filter(None, cleaned.split("_"))) or "unknown"


def dbfs(value: float) -> float:
    return 20.0 * math.log10(max(value, 1e-12))


def analyze_audio(
    path: Path,
    frame_ms: float,
    hop_ms: float,
    min_segment_ms: float,
    base_threshold_db: float,
    dynamic_range_db: float,
) -> Dict[str, object]:
    audio, sr = sf.read(path, dtype="float32")
    if audio.size == 0:
        return {
            "sr": sr,
            "channels": 1 if audio.ndim == 1 else int(audio.shape[1]),
            "duration_sec": 0.0,
            "overall_rms_dbfs": -120.0,
            "peak_dbfs": -120.0,
            "active_ratio": 0.0,
            "segments": [],
        }

    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    total_samples = int(audio.shape[0])
    duration_sec = total_samples / sr
    overall_rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    peak = float(np.max(np.abs(audio)))

    frame_length = max(1, int(round(sr * frame_ms / 1000.0)))
    hop_length = max(1, int(round(sr * hop_ms / 1000.0)))
    min_frames = max(1, int(math.ceil(min_segment_ms / hop_ms)))

    rms_values: List[float] = []
    frame_starts: List[int] = []
    for start in range(0, total_samples - frame_length + 1, hop_length):
        chunk = audio[start : start + frame_length]
        rms = float(np.sqrt(np.mean(np.square(chunk, dtype=np.float64))))
        rms_values.append(rms)
        frame_starts.append(start)

    segments: List[Segment] = []
    active_ratio = 0.0

    if rms_values:
        rms_arr = np.array(rms_values, dtype=np.float64)
        rms_db = np.array([dbfs(val) for val in rms_arr])
        max_db = float(np.max(rms_db))
        threshold = max(max_db - dynamic_range_db, base_threshold_db)
        active_mask = rms_db >= threshold

        idx = 0
        total_active_samples = 0
        while idx < len(active_mask):
            if not active_mask[idx]:
                idx += 1
                continue
            start_idx = idx
            while idx < len(active_mask) and active_mask[idx]:
                idx += 1
            length = idx - start_idx
            if length < min_frames:
                continue
            start_sample = frame_starts[start_idx]
            end_sample = min(
                total_samples,
                frame_starts[start_idx] + frame_length + (length - 1) * hop_length,
            )
            segment_audio = audio[start_sample:end_sample]
            seg_rms = float(np.sqrt(np.mean(np.square(segment_audio, dtype=np.float64))))
            seg_peak = float(np.max(np.abs(segment_audio))) if segment_audio.size else 0.0
            segments.append(
                Segment(
                    start_sample=start_sample,
                    end_sample=end_sample,
                    duration_ms=(end_sample - start_sample) * 1000.0 / sr,
                    rms_dbfs=dbfs(seg_rms),
                    peak_dbfs=dbfs(seg_peak),
                )
            )
            total_active_samples += end_sample - start_sample

        if total_samples > 0:
            active_ratio = total_active_samples / total_samples

    return {
        "sr": sr,
        "channels": 1,
        "duration_sec": round(duration_sec, 6),
        "overall_rms_dbfs": round(dbfs(overall_rms), 3),
        "peak_dbfs": round(dbfs(peak), 3),
        "active_ratio": round(active_ratio, 4),
        "segments": [segment.to_json() for segment in segments],
    }


def demand_subset(scene: str, val_scenes: Sequence[str]) -> str:
    scene_upper = scene.upper()
    return "val" if scene_upper in val_scenes else "train"


def musan_subset(rel_path: str, percent: float) -> str:
    hashed = int(hashlib.sha1(rel_path.encode("utf-8")).hexdigest(), 16)
    if percent <= 0:
        return "train"
    base = 1000
    threshold = max(1, min(base, int(round(percent / 100.0 * base))))
    return "val" if (hashed % base) < threshold else "train"


def ai_hub_subset(part: str) -> str:
    return "train" if part.startswith("1.") else "val"


def ai_hub_tags(parts: Sequence[str]) -> List[str]:
    tags = []
    for comp in parts:
        if comp == "원천데이터":
            continue
        tags.append(slugify(comp))
    return tags


def musan_tags(parts: Sequence[str]) -> List[str]:
    return [slugify(comp) for comp in parts]


def demand_tags(scene: str) -> List[str]:
    return [slugify(scene)]


def process_source(
    source_root: Path,
    source_name: str,
    args: argparse.Namespace,
    writer,
    summary: Dict[str, Dict[str, float]],
) -> None:
    files = sorted(source_root.rglob("*.wav"))
    if args.limit is not None:
        files = files[: args.limit]

    if not files:
        print(f"[!] No WAV files under {source_root}", file=sys.stderr)
        return

    val_scenes = [scene.strip().upper() for scene in args.demand_val_scenes.split(",") if scene.strip()]
    processed = 0

    for idx, path in enumerate(files, start=1):
        rel = path.relative_to(args.input_root)
        rel_parts = rel.parts
        try:
            analysis = analyze_audio(
                path,
                frame_ms=args.frame_ms,
                hop_ms=args.hop_ms,
                min_segment_ms=args.min_segment_ms,
                base_threshold_db=args.base_threshold_db,
                dynamic_range_db=args.dynamic_range_db,
            )
        except Exception as exc:  # pylint: disable=broad-except
            print(f"[!] Failed to analyze {path}: {exc}", file=sys.stderr)
            continue

        record: Dict[str, object] = {
            "source": source_name,
            "path": str(rel).replace("\\", "/"),
            "sr_hz": int(analysis["sr"]),
            "channels": int(analysis["channels"]),
            "duration_sec": analysis["duration_sec"],
            "overall_rms_dbfs": analysis["overall_rms_dbfs"],
            "peak_dbfs": analysis["peak_dbfs"],
            "active_ratio": analysis["active_ratio"],
            "segments": analysis["segments"],
        }

        if source_name == "demand":
            scene = rel_parts[1] if len(rel_parts) > 1 else "unknown"
            subset = demand_subset(scene, val_scenes)
            record["subset"] = subset
            record["scene"] = scene
            record["tags"] = demand_tags(scene)
        elif source_name.startswith("aihub"):
            subset_key = rel_parts[1] if len(rel_parts) > 1 else ""
            subset = ai_hub_subset(subset_key)
            record["subset"] = subset
            record["tags"] = ai_hub_tags(rel_parts[3:-1])
            record["raw_labels"] = rel_parts[3:-1]
        elif source_name == "musan":
            rel_norm = "/".join(rel.parts)
            subset = musan_subset(rel_norm, args.musan_val_percent)
            record["subset"] = subset
            record["tags"] = musan_tags(rel_parts[1:-1])
            if len(rel_parts) > 1:
                record["category"] = rel_parts[1]
        else:
            record["subset"] = "train"
            record["tags"] = [slugify(part) for part in rel_parts[:-1]]

        record["quiet"] = bool(analysis["active_ratio"] < args.quiet_ratio)
        record["segments_count"] = len(analysis["segments"])

        writer.write(json.dumps(record, ensure_ascii=False) + "\n")

        summary[source_name]["count"] += 1
        summary[source_name][record["subset"]] += 1
        summary[source_name]["duration_sec"] += analysis["duration_sec"]
        summary[source_name]["segments"] += record["segments_count"]
        summary[source_name]["quiet"] += int(record["quiet"])

        processed += 1
        if processed % 500 == 0 or processed == len(files):
            print(
                f"[{source_name}] processed {processed}/{len(files)} "
                f"({summary[source_name]['duration_sec']:.1f}s total)",
                file=sys.stderr,
            )


def main() -> int:
    args = parse_args()
    input_root = args.input_root.resolve()
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)

    if not input_root.exists():
        print(f"[!] Input root does not exist: {input_root}", file=sys.stderr)
        return 1
    args.input_root = input_root

    sources = args.sources or [
        entry.name for entry in input_root.iterdir() if entry.is_dir()
    ]

    summary: Dict[str, Dict[str, float]] = defaultdict(
        lambda: defaultdict(float)  # type: ignore[return-value]
    )

    with output_path.open("w", encoding="utf-8") as writer:
        for source in sorted(sources):
            source_root = input_root / source
            if not source_root.exists():
                print(f"[!] Skipping missing source: {source_root}", file=sys.stderr)
                continue
            process_source(source_root, source, args, writer, summary)

    for source_name, stats in summary.items():
        stats["duration_hours"] = round(stats["duration_sec"] / 3600.0, 3)

    with args.summary.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    print(f"[+] Catalog written to {output_path}")
    print(f"[+] Summary written to {args.summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
