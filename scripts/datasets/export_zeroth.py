#!/usr/bin/env python
"""Export Zeroth Korean (kresnik/zeroth_korean) to WAV + JSONL metadata.

This script reads the Hugging Face dataset, converts each utterance to a WAV file
organised by split/speaker/chapter, and writes a JSONL manifest with basic metadata.
It is intentionally self-contained so that we can rebuild old pipelines.

Notes:
- Audio is cast with decode=False to avoid torchcodec dependency.
- For audio["path"] that is a repo-relative path, we resolve it to a local absolute
  path by indexing the Hugging Face datasets cache under downloads/extracted/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from io import BytesIO
import numpy as np
import soundfile as sf
from datasets import Audio, Dataset, load_dataset
from tqdm import tqdm

LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path resolution helpers (ported from legacy approach)
# ---------------------------------------------------------------------------

AUDIO_EXTS = {".flac", ".wav", ".ogg", ".mp3", ".m4a"}
_AUDIO_INDEX_CACHE: Dict[Path, Dict[str, Path]] = {}


def _build_cache_index(extracted_root: Path) -> Dict[str, Path]:
    """
    Scan downloads/extracted/ once and build an index that maps:
      - repo-relative paths (with forward slashes) -> absolute path
      - base filenames                           -> absolute path
    """
    index: Dict[str, Path] = {}
    if not extracted_root.exists():
        return index

    LOGGER.info("Indexing audio files under %s (one-time scan)", extracted_root)
    for file_path in extracted_root.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in AUDIO_EXTS:
            continue

        rel_path = file_path.relative_to(extracted_root)
        rel_key = str(rel_path).replace("\\", "/")
        index.setdefault(rel_key, file_path)
        index.setdefault(file_path.name, file_path)

    return index


def resolve_audio_path(
    audio_candidates: Sequence[str | None],
    dataset: Dataset,
) -> Path | None:
    """
    Try to resolve audio path candidates to a real local path:
      1) If any candidate is an existing absolute path -> return it
      2) Else, locate Hugging Face datasets cache root from dataset.cache_files,
         then look under <CACHE>/downloads/extracted and try to match:
           - original candidate
           - candidate without leading './' or '/'
           - with split prefixes: 'train/', 'test/', 'validation/' + candidate
    """
    # 1) short-circuit: absolute, existing
    normalized_candidates: List[str] = []
    for cand in audio_candidates:
        if not cand:
            continue
        cand_norm = cand.replace("\\", "/")
        normalized_candidates.append(cand_norm)
        p = Path(cand).expanduser()
        if p.is_absolute() and p.exists():
            return p

    # 2) find datasets cache root from dataset.cache_files
    datasets_root: Path | None = None
    for entry in dataset.cache_files or []:
        filename = entry.get("filename")
        if not filename:
            continue
        file_path = Path(filename).resolve()
        # walk up to .../<CACHE>/datasets
        for parent in file_path.parents:
            if parent.name == "datasets":
                datasets_root = parent
                break
        if datasets_root:
            break

    if datasets_root is None:
        return None

    extracted_root = datasets_root.parent / "downloads" / "extracted"

    # 3) build/load index for this extracted_root
    index = _AUDIO_INDEX_CACHE.get(extracted_root)
    if index is None:
        index = _build_cache_index(extracted_root)
        _AUDIO_INDEX_CACHE[extracted_root] = index

    # 4) try candidate variants
    candidate_keys: List[str] = []
    for cand in normalized_candidates:
        candidate_keys.append(cand)
        candidate_keys.append(cand.lstrip("./"))
        candidate_keys.append(cand.lstrip("/"))

    # exact matches
    for key in candidate_keys:
        if key in index:
            return index[key]

    # allow split prefixes (common for repo-relative paths)
    for key in candidate_keys:
        for prefix in ("train/", "test/", "validation/"):
            comp = prefix + key
            if comp in index:
                return index[comp]

    return None


# ---------------------------------------------------------------------------
# Dataclasses / helpers
# ---------------------------------------------------------------------------

@dataclass
class ExportRecord:
    sample_id: str
    dataset: str
    split: str
    speaker_id: str
    chapter_id: str
    source_id: str
    text: str
    audio_relpath: Path
    sr_hz: int
    channels: int
    duration_sec: float
    original_path: str | None
    index: int

    def to_json(self) -> Dict[str, object]:
        return {
            "sample_id": self.sample_id,
            "dataset": self.dataset,
            "split": self.split,
            "speaker_id": self.speaker_id,
            "chapter_id": self.chapter_id,
            "source_id": self.source_id,
            "text": self.text,
            "audio_path": str(self.audio_relpath).replace("\\", "/"),
            "sr_hz": self.sr_hz,
            "channels": self.channels,
            "duration_sec": round(self.duration_sec, 4),
            "original_path": self.original_path,
            "index": self.index,
        }


def deterministic_id(*parts: object) -> str:
    payload = "::".join(str(p) for p in parts)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def sanitise(value: str) -> str:
    return value.replace("\\", "_").replace("/", "_").replace(" ", "_").strip()


def format_speaker(raw: int | str | None) -> str:
    if raw is None:
        return "spk_unknown"
    try:
        return f"spk_{int(raw):03d}"
    except (TypeError, ValueError):
        return sanitise(str(raw))


def format_chapter(raw: int | str | None) -> str:
    if raw is None:
        return "chap_unknown"
    try:
        return f"chap_{int(raw):03d}"
    except (TypeError, ValueError):
        return sanitise(str(raw))


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )


# ---------------------------------------------------------------------------
# Core export logic
# ---------------------------------------------------------------------------

def load_split(
    dataset_name: str,
    split: str,
    cache_dir: Path | None,
    target_sr: int,
) -> Dataset:
    LOGGER.info("Loading %s split '%s'", dataset_name, split)
    dataset = load_dataset(
        dataset_name,
        split=split,
        cache_dir=str(cache_dir) if cache_dir else None,
    )
    # decode=False to avoid torchcodec; we will read the files ourselves
    dataset = dataset.cast_column(
        "audio",
        Audio(decode=False, sampling_rate=target_sr),
    )
    return dataset


def save_audio(samples: np.ndarray, sr: int, path: Path) -> None:
    ensure_dir(path.parent)
    if samples.dtype != np.float32:
        samples = samples.astype(np.float32)
    sf.write(path, samples, sr)


def export_split(
    dataset: Dataset,
    split: str,
    dataset_name: str,
    audio_root: Path,
    limit: int | None,
    target_sr: int,
) -> List[ExportRecord]:
    records: List[ExportRecord] = []

    iterable: Iterable[dict] = dataset
    if limit is not None:
        iterable = dataset.select(range(min(limit, len(dataset))))

    for idx, row in enumerate(tqdm(iterable, desc=f"Exporting {split}")):
        row = dict(row)
        text = row.get("text", "")
        speaker_raw = row.get("speaker_id")
        chapter_raw = row.get("chapter_id")
        source_id = str(row.get("id", row.get("path", "")) or f"{split}_{idx:06d}")

        speaker_id = format_speaker(speaker_raw)
        chapter_id = format_chapter(chapter_raw)

        audio_info = row["audio"]
        samples: np.ndarray | None = None
        sr: int | None = None

        # --- NEW: resolve relative repo paths to absolute local paths
        resolved = resolve_audio_path(
            [
                audio_info.get("path"),
                row.get("path"),
                audio_info.get("file"),
            ],
            dataset,
        )

        try:
            if resolved and resolved.exists():
                samples, sr = sf.read(str(resolved), dtype="float32", always_2d=False)
                original_path = str(resolved)
            elif audio_info.get("bytes"):
                buffer = BytesIO(audio_info["bytes"])
                samples, sr = sf.read(buffer, dtype="float32", always_2d=False)
                original_path = audio_info.get("path") or row.get("path")
            elif audio_info.get("array") is not None:
                arr = np.asarray(audio_info["array"], dtype=np.float32)
                samples = arr
                sr = audio_info.get("sampling_rate") or target_sr
                original_path = audio_info.get("path") or row.get("path")
            else:
                LOGGER.warning(
                    "Row %s missing audio content; candidates=%s",
                    source_id,
                    [audio_info.get("path"), row.get("path"), audio_info.get("file")],
                )
                continue
        except sf.LibsndfileError as e:
            LOGGER.warning("SoundFile failed for %s (%s); skipping.", source_id, e)
            continue

        if sr is None:
            sr = audio_info.get("sampling_rate") or target_sr
        sr = int(sr)

        # shape/channels normalization
        if samples.ndim == 1:
            channels = 1
        else:
            if samples.shape[0] < samples.shape[-1]:
                # soundfile returns (frames, channels); keep as-is
                pass
            else:
                # if shape (channels, frames) convert to (frames, channels)
                samples = samples.T
            channels = samples.shape[1] if samples.ndim == 2 else 1

        frames = samples.shape[0] if samples.ndim == 2 else len(samples)
        duration = float(frames / sr)

        filename = sanitise(source_id) + ".wav"
        audio_path = audio_root / split / speaker_id / chapter_id / filename
        save_audio(samples, sr, audio_path)

        rel_path = audio_path.relative_to(audio_root)
        sample_id = deterministic_id(dataset_name, split, speaker_id, source_id)

        record = ExportRecord(
            sample_id=sample_id,
            dataset=dataset_name,
            split=split,
            speaker_id=speaker_id,
            chapter_id=chapter_id,
            source_id=source_id,
            text=text,
            audio_relpath=rel_path,
            sr_hz=sr,
            channels=int(channels),
            duration_sec=duration,
            original_path=original_path,
            index=int(row.get("index", idx)),
        )
        records.append(record)

    LOGGER.info("Collected %d records for split '%s'", len(records), split)
    return records


def write_manifest(path: Path, records: List[ExportRecord]) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record.to_json(), ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=str,
        default="kresnik/zeroth_korean",
        help="Dataset identifier on Hugging Face.",
    )
    parser.add_argument(
        "--splits",
        type=str,
        nargs="+",
        default=["train", "test"],
        help="Dataset splits to export.",
    )
    parser.add_argument(
        "--audio-dir",
        type=Path,
        default=Path("data/processed/zeroth/wav"),
        help="Directory where WAV files will be written.",
    )
    parser.add_argument(
        "--manifest-dir",
        type=Path,
        default=Path("data/processed/zeroth/manifests"),
        help="Directory that will contain raw_samples_<split>.jsonl files.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional Hugging Face datasets cache directory override.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional limit on number of samples per split (for smoke testing).",
    )
    parser.add_argument(
        "--target-sr",
        type=int,
        default=16_000,
        help="Target sampling rate for decoding (dataset audio is 16kHz by default).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    configure_logging(args.verbose)

    if args.cache_dir:
        os.environ["HF_DATASETS_CACHE"] = str(args.cache_dir)

    ensure_dir(args.audio_dir)
    ensure_dir(args.manifest_dir)

    all_records: Dict[str, List[ExportRecord]] = {}

    for split in args.splits:
        dataset = load_split(
            dataset_name=args.dataset,
            split=split,
            cache_dir=args.cache_dir,
            target_sr=args.target_sr,
        )
        records = export_split(
            dataset=dataset,
            split=split,
            dataset_name=args.dataset,
            audio_root=args.audio_dir,
            limit=args.limit,
            target_sr=args.target_sr,
        )
        manifest_path = args.manifest_dir / f"raw_samples_{split}.jsonl"
        write_manifest(manifest_path, records)
        LOGGER.info("Wrote manifest: %s", manifest_path)
        all_records[split] = records

    LOGGER.info("Finished exporting splits: %s", ", ".join(all_records.keys()))


if __name__ == "__main__":
    main()
