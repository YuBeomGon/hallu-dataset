#!/usr/bin/env python3
"""Resample and downmix noise assets to 16 kHz mono WAV files.

Usage example:
    python scripts/noise/resample_to_16k.py \\
        --input-root data/raw/noises/demand/extracted \\
        --output-root data/processed/noises_16k/demand
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import soundfile as sf


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-root",
        type=Path,
        required=True,
        help="Source directory to scan for WAV files.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        required=True,
        help="Destination directory for resampled files.",
    )
    parser.add_argument(
        "--pattern",
        type=str,
        default="*.wav",
        help="Glob pattern (relative to input root) for audio files.",
    )
    parser.add_argument(
        "--target-sr",
        type=int,
        default=16_000,
        help="Target sample rate in Hz.",
    )
    parser.add_argument(
        "--mono",
        action="store_true",
        help="Force mono downmix using the highest-RMS channel.",
    )
    parser.add_argument(
        "--sox",
        type=str,
        default="sox",
        help="Path to the sox executable.",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip processing when the destination file already exists.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List the files that would be processed without running sox.",
    )
    return parser.parse_args()


def iter_audio_files(root: Path, pattern: str) -> Iterable[Path]:
    yield from root.rglob(pattern)


def rms_per_channel(path: Path, dtype: str = "float32") -> np.ndarray:
    with sf.SoundFile(path) as handle:
        channels = handle.channels
        sums = np.zeros(channels, dtype=np.float64)
        total = 0
        handle.seek(0)
        while True:
            block = handle.read(65536, dtype=dtype, always_2d=True)
            if not len(block):
                break
            sums += np.sum(block * block, axis=0, dtype=np.float64)
            total += block.shape[0]

        if total == 0:
            return np.zeros(channels, dtype=np.float64)
        return np.sqrt(sums / total)


def choose_channel(path: Path) -> int:
    rms = rms_per_channel(path)
    if rms.size == 0:
        return 1
    return int(np.argmax(rms) + 1)


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def run_sox(
    sox_bin: str,
    src: Path,
    dst: Path,
    target_sr: int,
    channel_index: Optional[int],
) -> None:
    command = [sox_bin, str(src)]
    command += ["-r", str(target_sr)]
    if channel_index is not None:
        command += ["-c", "1", str(dst), "remix", str(channel_index)]
    else:
        command += [str(dst)]
    if channel_index is None:
        # Preserve channel count; but ensure sample rate change.
        pass
    subprocess.run(command, check=True)


def main() -> int:
    args = parse_args()
    input_root = args.input_root.resolve()
    output_root = args.output_root.resolve()

    if not input_root.exists():
        print(f"[!] Input root does not exist: {input_root}", file=sys.stderr)
        return 1

    processed = 0
    files = sorted(iter_audio_files(input_root, args.pattern))
    total = len(files)

    if total == 0:
        print(f"[!] No files matched pattern '{args.pattern}' under {input_root}", file=sys.stderr)
        return 1

    for idx, src in enumerate(files, start=1):
        rel = src.relative_to(input_root)
        dst = output_root / rel

        if args.skip_existing and dst.exists():
            continue

        ensure_parent(dst)

        channel_index: Optional[int] = None
        if args.mono:
            with sf.SoundFile(src) as handle:
                channels = handle.channels
            if channels > 1:
                channel_index = choose_channel(src)
            else:
                channel_index = 1

        label = f"ch{channel_index}" if channel_index else "orig-ch"
        if args.dry_run:
            print(f"[dry-run {idx}/{total}] {src} -> {dst} ({label})")
            continue

        sys.stdout.write(f"\r[{idx}/{total}] {rel}")
        sys.stdout.flush()

        cmd: list[str] = [args.sox, str(src)]
        cmd += ["-r", str(args.target_sr)]
        if channel_index:
            cmd += ["-c", "1", str(dst), "remix", str(channel_index)]
        else:
            cmd += [str(dst)]

        subprocess.run(cmd, check=True)
        processed += 1
    if not args.dry_run:
        sys.stdout.write("\n")

    print(f"[+] Processed {processed} files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
