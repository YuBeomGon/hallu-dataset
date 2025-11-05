
#!/usr/bin/env python3
"""Add Silero VAD-based speech ratio metadata to noise_catalog.jsonl."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import librosa
import numpy as np
import torch
from tqdm import tqdm


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("data/processed/noise_catalog.jsonl"),
        help="Input noise catalog JSONL path.",
    )
    parser.add_argument(
        "--audio-root",
        type=Path,
        default=Path("data/processed/noises_16k"),
        help="Root directory containing noise WAV files (relative paths in catalog).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/noise_catalog_with_vad.jsonl"),
        help="Output JSONL path with VAD metadata added.",
    )
    parser.add_argument(
        "--target-sr",
        type=int,
        default=16_000,
        help="Sampling rate to load audio for VAD analysis.",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
        help="torch device for Silero VAD (e.g. cpu, cuda).",
    )
    return parser.parse_args()


def load_silero_vad(device: str = "cpu"):
    model, utils = torch.hub.load(
        repo_or_dir="snakers4/silero-vad",
        model="silero_vad",
        force_reload=False,
        trust_repo=True,
    )
    model.to(device)
    (get_speech_ts, *_) = utils
    return model, get_speech_ts


def compute_speech_ratio(audio: np.ndarray, sr: int, model, get_speech_ts, device: str) -> float:
    if audio.size == 0:
        return 0.0
    audio_t = torch.from_numpy(audio).float().to(device)
    speech_segments = get_speech_ts(audio_t, model, sampling_rate=sr)
    speech_samples = sum(seg["end"] - seg["start"] for seg in speech_segments)
    return float(speech_samples) / max(1, audio.shape[0])


def main() -> int:
    args = parse_args()
    catalog_path = args.catalog.resolve()
    audio_root = args.audio_root.resolve()
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not catalog_path.exists():
        raise FileNotFoundError(f"Catalog not found: {catalog_path}")

    model, get_speech_ts = load_silero_vad(args.device)
    meta_model_name = "silero_vad_snakers4"

    with catalog_path.open("r", encoding="utf-8") as fin, output_path.open("w", encoding="utf-8") as fout:
        for line in tqdm(fin, desc="Annotating VAD"):
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            rel_path = Path(record.get("path", ""))

            candidates = [audio_root / rel_path, Path.cwd() / rel_path]
            audio_path = next((cand for cand in candidates if cand.exists()), None)
            if audio_path is None:
                record["speech_ratio_vad"] = None
                record["vad_model"] = meta_model_name
                fout.write(json.dumps(record, ensure_ascii=False) + "\n")
                continue

            audio, sr = librosa.load(audio_path, sr=args.target_sr, mono=True)
            ratio = compute_speech_ratio(audio, sr, model, get_speech_ts, args.device)
            record["speech_ratio_vad"] = round(ratio, 4)
            record["vad_model"] = meta_model_name
            fout.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"[+] VAD metadata written to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
