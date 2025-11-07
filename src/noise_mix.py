"""Utilities for mixing Zeroth speech with noise beds."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import librosa
import numpy as np

from .configs import MixConfig, NoiseFilterConfig


@dataclass
class MixResult:
    mixed: np.ndarray
    speech_audio: np.ndarray
    noise_clip: np.ndarray
    sr: int
    start_sample: int
    end_sample: int
    snr_target_db: float
    snr_actual_db: float
    margin_start: float
    tail_margin: float
    noise_slice_start_sec: float
    noise_duration_sec: float


def load_manifest(path: Path) -> List[dict]:
    records: List[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def filter_noise_records(
    source: str,
    catalog: Iterable[dict],
    filters: NoiseFilterConfig,
    required_duration: float,
) -> List[dict]:
    tag_set = set(filters.tags or [])
    output: List[dict] = []
    for rec in catalog:
        if rec.get("source") != source:
            continue
        if filters.subset and rec.get("subset") != filters.subset:
            continue
        duration = float(rec.get("duration_sec", 0.0))
        if duration < max(required_duration, filters.min_duration or 0.0):
            continue
        if filters.max_duration and duration > filters.max_duration:
            continue
        active = rec.get("active_ratio")
        if filters.min_active_ratio is not None and active is not None and active < filters.min_active_ratio:
            continue
        if filters.max_active_ratio is not None and active is not None and active > filters.max_active_ratio:
            continue
        speech_ratio = rec.get("speech_ratio_vad")
        if filters.min_speech_ratio is not None and speech_ratio is not None and speech_ratio < filters.min_speech_ratio:
            continue
        if filters.max_speech_ratio is not None and speech_ratio is not None and speech_ratio > filters.max_speech_ratio:
            continue
        if tag_set:
            rec_tags = set(rec.get("tags") or [])
            if not rec_tags.intersection(tag_set):
                continue
        output.append(rec)
    return output


def load_audio(path: Path, target_sr: int) -> Tuple[np.ndarray, int]:
    audio, sr = librosa.load(path, sr=target_sr, mono=True)
    return audio.astype(np.float32), sr


def headroom_scale(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def rms(signal: np.ndarray, eps: float = 1e-12) -> float:
    return float(np.sqrt(np.mean(signal ** 2) + eps))


def select_speech_record(records: Sequence[dict], rng, max_duration_sec: Optional[float] = None) -> dict:
    if max_duration_sec is not None:
        candidates = [rec for rec in records if rec.get("duration_sec", 0.0) <= max_duration_sec]
        if not candidates:
            raise ValueError("조건을 만족하는 Zeroth 발화를 찾지 못했습니다.")
        return rng.choice(candidates)
    return rng.choice(records)


def compute_required_duration(speech_len_sec: float, margin_start: float, tail_margin: float) -> float:
    return speech_len_sec + margin_start + tail_margin


def make_noise_clip(
    noise_audio: np.ndarray,
    sr: int,
    margin_start: float,
    tail_margin: float,
    speech_len_sec: float,
    rng,
) -> Tuple[np.ndarray, float]:
    required_samples = int(compute_required_duration(speech_len_sec, margin_start, tail_margin) * sr)
    if len(noise_audio) < required_samples:
        raise ValueError("노이즈 길이가 요구 길이보다 짧습니다.")
    max_offset = len(noise_audio) - required_samples
    offset = rng.randint(0, max_offset + 1) if max_offset > 0 else 0
    clip = noise_audio[offset : offset + required_samples]
    return clip, offset / sr


def mix_speech_with_noise(
    speech_audio: np.ndarray,
    noise_clip: np.ndarray,
    sr: int,
    margin_start: float,
    tail_margin: float,
    snr_target_db: float,
    mix_cfg: MixConfig,
    rng,
) -> MixResult:
    headroom = headroom_scale(mix_cfg.headroom_db)
    speech = speech_audio.astype(np.float32) * headroom
    noise = noise_clip.astype(np.float32) * headroom

    speech_len = len(speech)
    start_sample = int(margin_start * sr)
    end_sample = start_sample + speech_len
    if end_sample > len(noise):
        raise ValueError("노이즈 클립이 발화와 마진을 수용하지 못합니다.")

    noise_segment = noise[start_sample:end_sample]
    speech_rms = rms(speech)
    noise_rms = rms(noise_segment)
    desired_noise_rms = speech_rms / (10.0 ** (snr_target_db / 20.0))
    scale = desired_noise_rms / max(noise_rms, 1e-12)
    noise *= scale
    noise_segment = noise[start_sample:end_sample]

    if mix_cfg.ducking_db is not None:
        duck_scale = 10.0 ** (mix_cfg.ducking_db / 20.0)
        noise[start_sample:end_sample] *= duck_scale
        noise_segment = noise[start_sample:end_sample]

    mixed = noise.copy()
    mixed[start_sample:end_sample] += speech
    peak = np.max(np.abs(mixed))
    if peak > 0.98:
        mixed *= 0.98 / peak

    actual_noise_rms = rms(noise_segment)
    actual_snr = 20.0 * np.log10(max(speech_rms, 1e-12) / max(actual_noise_rms, 1e-12))

    speech_duration_sec = speech_len / sr
    tail_nonspeech_sec = (len(noise) - end_sample) / sr

    return MixResult(
        mixed=mixed,
        speech_audio=speech,
        noise_clip=noise,
        sr=sr,
        start_sample=start_sample,
        end_sample=end_sample,
        snr_target_db=snr_target_db,
        snr_actual_db=actual_snr,
        margin_start=margin_start,
        tail_margin=tail_margin,
        noise_slice_start_sec=0.0,
        noise_duration_sec=tail_nonspeech_sec + speech_duration_sec + margin_start,
    )


def run_mix(
    speech_rec: dict,
    noise_rec: dict,
    catalog_audio_root: Path,
    speech_audio_root: Path,
    mix_cfg: MixConfig,
    rng,
) -> Dict[str, object]:
    sr = mix_cfg.target_sr
    speech_audio, _ = load_audio(speech_audio_root / Path(speech_rec["audio_path"]), sr)

    margin_start = rng.uniform(*mix_cfg.margin_start_range)
    tail_margin = rng.uniform(*mix_cfg.tail_margin_range)
    speech_len_sec = len(speech_audio) / sr
    required_duration = compute_required_duration(speech_len_sec, margin_start, tail_margin)

    noise_audio, _ = load_audio(catalog_audio_root / Path(noise_rec["path"]), sr)
    noise_clip, slice_start_sec = make_noise_clip(noise_audio, sr, margin_start, tail_margin, speech_len_sec, rng)

    snr_target = rng.uniform(*mix_cfg.snr_range_db)
    mix_result = mix_speech_with_noise(
        speech_audio,
        noise_clip,
        sr=sr,
        margin_start=margin_start,
        tail_margin=tail_margin,
        snr_target_db=snr_target,
        mix_cfg=mix_cfg,
        rng=rng,
    )
    mix_result.noise_slice_start_sec = slice_start_sec

    return {
        "audio": mix_result.mixed,
        "speech_audio": mix_result.speech_audio,
        "noise_audio": mix_result.noise_clip,
        "sr": sr,
        "start_sample": mix_result.start_sample,
        "end_sample": mix_result.end_sample,
        "snr_target_db": mix_result.snr_target_db,
        "snr_actual_db": mix_result.snr_actual_db,
        "margin_start_sec": margin_start,
        "tail_margin_sec": tail_margin,
        "tail_nonspeech_sec": (len(mix_result.mixed) - mix_result.end_sample) / sr,
        "noise_slice_start_sec": slice_start_sec,
        "speech_duration_sec": speech_len_sec,
        "noise_duration_sec": len(mix_result.mixed) / sr,
        "speech_record": speech_rec,
        "noise_record": noise_rec,
    }
