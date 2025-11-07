"""faster-whisper transcription helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from faster_whisper import WhisperModel

try:
    from jiwer import process_words
except ImportError:  # pragma: no cover
    process_words = None  # type: ignore


DEFAULT_MODEL_ID = "deepdml/faster-whisper-large-v3-turbo-ct2"


def load_model(model_id: str = DEFAULT_MODEL_ID, device: str = "cuda", compute_type: Optional[str] = None) -> WhisperModel:
    if compute_type is None:
        try:
            import torch

            compute_type = "int8" if device == "cuda" and torch.cuda.is_available() else "float32"
        except ImportError:
            compute_type = "float32"
    return WhisperModel(model_id, device=device, compute_type=compute_type)


def transcription_kwargs() -> Dict[str, object]:
    return dict(
        language="ko",
        beam_size=5,
        best_of=5,
        patience=1.0,
        temperature=[0.0],
        compression_ratio_threshold=2.4,
        log_prob_threshold=-1.0,
        no_speech_threshold=0.6,
        condition_on_previous_text=True,
        vad_filter=True,
        word_timestamps=False,
        hallucination_silence_threshold=None,
    )


def _run_transcription(model: WhisperModel, source, kwargs: Optional[Dict[str, object]] = None) -> Tuple[str, Dict[str, float]]:
    kwargs = dict(kwargs or {})
    segments, info = model.transcribe(source, **kwargs)
    transcript = " ".join(seg.text.strip() for seg in segments).strip()
    meta = {
        "avg_logprob": getattr(info, "avg_logprob", None),
        "compression_ratio": getattr(info, "compression_ratio", None),
        "no_speech_prob": getattr(info, "no_speech_prob", None),
        "duration": getattr(info, "duration", None),
        "language": getattr(info, "language", None),
    }
    return transcript, meta


def transcribe_path(model: WhisperModel, audio_path: Path, kwargs: Optional[Dict[str, object]] = None) -> Tuple[str, Dict[str, float]]:
    return _run_transcription(model, str(audio_path), kwargs)


def transcribe_array(model: WhisperModel, audio: np.ndarray, kwargs: Optional[Dict[str, object]] = None) -> Tuple[str, Dict[str, float]]:
    return _run_transcription(model, audio, kwargs)


def compute_measures(reference: str, hypothesis: str) -> Dict[str, float]:
    reference = reference.strip()
    hypothesis = hypothesis.strip()
    if process_words is None:  # pragma: no cover
        return {"wer": float("nan"), "insertions": float("nan"), "deletions": float("nan"), "substitutions": float("nan")}
    counts = process_words(reference, hypothesis)
    total = counts.hits + counts.substitutions + counts.deletions
    total = max(total, 1)
    wer = (counts.substitutions + counts.deletions + counts.insertions) / total
    return {
        "wer": wer,
        "insertions": counts.insertions,
        "deletions": counts.deletions,
        "substitutions": counts.substitutions,
    }


def build_reference_map(clean_manifest: Path) -> Dict[str, dict]:
    mapping: Dict[str, dict] = {}
    with clean_manifest.open("r", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            sample_id = str(record.get("sample_id"))
            mapping[sample_id] = record
    return mapping


def compare_with_reference(sample_id: str, transcript: str, reference_map: Dict[str, dict]) -> Dict[str, float]:
    ref_entry = reference_map.get(str(sample_id))
    if not ref_entry:
        return {"wer": float("nan"), "insertions": float("nan"), "deletions": float("nan"), "substitutions": float("nan")}
    reference_text = ref_entry.get("transcript") or ref_entry.get("text_reference") or ""
    return compute_measures(reference_text, transcript)
