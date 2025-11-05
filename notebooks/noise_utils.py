
"""Reusable helpers for noise selection notebooks."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

import librosa
import numpy as np


# ---------------------------------------------------------------------------
# Catalog loading
# ---------------------------------------------------------------------------

def load_catalog(path: Path) -> List[dict]:
    """Load noise catalog JSONL into a list of dict records."""
    records: List[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


# ---------------------------------------------------------------------------
# Filtering utilities
# ---------------------------------------------------------------------------

def filter_records(
    source: str,
    catalog: Iterable[dict],
    tags: Optional[Sequence[str]] = None,
    subset: Optional[str] = None,
    quiet_only: Optional[bool] = None,
    min_duration: Optional[float] = None,
    max_duration: Optional[float] = None,
    min_active_ratio: Optional[float] = None,
    max_active_ratio: Optional[float] = None,
    min_speech_ratio: Optional[float] = None,
    max_speech_ratio: Optional[float] = None,
) -> List[dict]:
    """Filter catalog entries by common numeric/tag attributes."""

    tag_set = set(tags or [])
    output: List[dict] = []
    for rec in catalog:
        if rec.get("source") != source:
            continue
        if subset and rec.get("subset") != subset:
            continue
        if quiet_only is not None and rec.get("quiet") != quiet_only:
            continue
        duration = rec.get("duration_sec")
        if min_duration is not None and duration < min_duration:
            continue
        if max_duration is not None and duration > max_duration:
            continue
        active = rec.get("active_ratio")
        if min_active_ratio is not None and active < min_active_ratio:
            continue
        if max_active_ratio is not None and active > max_active_ratio:
            continue
        speech_ratio = rec.get("speech_ratio_vad")
        if speech_ratio is not None:
            if min_speech_ratio is not None and speech_ratio < min_speech_ratio:
                continue
            if max_speech_ratio is not None and speech_ratio > max_speech_ratio:
                continue
        elif min_speech_ratio is not None or max_speech_ratio is not None:
            # If VAD metadata is required but missing, reject the sample
            continue
        if tag_set:
            rec_tags = set(rec.get("tags") or [])
            if not rec_tags.intersection(tag_set):
                continue
        output.append(rec)
    return output


def choose_record(records: Sequence[dict], seed: Optional[int] = None) -> dict:
    if not records:
        raise ValueError("필터 조건에 맞는 레코드가 없습니다.")
    if seed is None:
        return random.choice(records)
    rng = random.Random(seed)
    return rng.choice(records)


# ---------------------------------------------------------------------------
# Audio windowing / leveling
# ---------------------------------------------------------------------------

def pick_segment_window(
    record: dict,
    sr: int,
    clip_min_sec: float,
    clip_max_sec: float,
    rng: Optional[random.Random] = None,
) -> Tuple[int, int]:
    """Choose a start/end sample indices for a clip from active segments."""

    rng = rng or random.Random()
    segments = record.get("segments") or []
    target_len_sec = rng.uniform(clip_min_sec, clip_max_sec)
    target_samples = int(round(target_len_sec * sr))

    viable: List[Tuple[int, int]] = []
    for seg in segments:
        start = int(seg.get("start_sample", 0))
        end = int(seg.get("end_sample", 0))
        if end - start >= target_samples:
            viable.append((start, end))

    if viable:
        start, end = rng.choice(viable)
        start = rng.randint(start, end - target_samples)
        return start, start + target_samples

    # Fallback: uniform within entire file
    total_samples = int(record.get("duration_sec", 0) * sr)
    if total_samples <= target_samples:
        return 0, total_samples
    start = rng.randint(0, total_samples - target_samples)
    return start, start + target_samples


def extract_clip(signal: np.ndarray, start: int, end: int) -> np.ndarray:
    return signal[start:end]


def rms_dbfs(signal: np.ndarray, eps: float = 1e-12) -> float:
    rms = float(np.sqrt(np.mean(np.square(signal, dtype=np.float64))))
    return 20.0 * np.log10(max(rms, eps))


def apply_gain_db(signal: np.ndarray, gain_db: float, clamp: bool = True) -> np.ndarray:
    """Apply gain in dB. Clamp to [-1,1] if requested."""
    scale = 10.0 ** (gain_db / 20.0)
    adjusted = signal * scale
    if clamp:
        max_val = np.max(np.abs(adjusted))
        if max_val > 1.0:
            adjusted = adjusted / max_val
    return adjusted


def load_noise_wav(
    record: dict,
    audio_root: Path,
    project_root: Path,
    target_sr: int,
) -> Tuple[np.ndarray, int, Path]:
    """Resolve relative path and load the WAV."""
    rel_path = Path(record.get("path", ""))
    candidates = [audio_root / rel_path, project_root / rel_path]
    for candidate in candidates:
        if candidate.exists():
            audio, sr = librosa.load(candidate, sr=target_sr, mono=True)
            return audio, sr, candidate
    raise FileNotFoundError(f"노이즈 파일을 찾을 수 없습니다: {rel_path}")
