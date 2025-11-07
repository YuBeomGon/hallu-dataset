#!/usr/bin/env python3
"""Transcribe Zeroth manifests with faster-whisper (clean reference)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable, Iterator, List, Optional

import soundfile as sf
from tqdm import tqdm

try:
    from faster_whisper import WhisperModel
except ImportError as exc:  # pragma: no cover
    raise SystemExit("faster-whisper 패키지가 필요합니다. pip install faster-whisper") from exc


DEFAULT_MODEL_ID = "deepdml/faster-whisper-large-v3-turbo-ct2"
DEFAULT_OUTPUT_PATTERN = "clean_transcript_{split}.jsonl"


def load_manifest(path: Path) -> Iterator[dict]:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def transcribe_record(model: WhisperModel, audio_path: Path, kwargs: dict) -> tuple[str, dict]:
    segments, info = model.transcribe(str(audio_path), **kwargs)
    transcript = " ".join(seg.text.strip() for seg in segments).strip()
    meta = {
        "avg_logprob": getattr(info, "avg_logprob", None),
        "compression_ratio": getattr(info, "compression_ratio", None),
        "no_speech_prob": getattr(info, "no_speech_prob", None),
        "language": getattr(info, "language", None),
        "duration": getattr(info, "duration", None),
    }
    return transcript, meta


def resolve_audio_path(project_root: Path, record: dict) -> Path:
    rel_path = Path(record["audio_path"])  # relative to processed wav root
    audio_path = project_root / "data/processed/zeroth/wav" / rel_path
    if not audio_path.exists():
        raise FileNotFoundError(f"오디오 파일을 찾을 수 없습니다: {audio_path}")
    return audio_path


def compute_reference_wer(reference: str, hypothesis: str) -> Optional[float]:
    try:
        from jiwer import wer
    except ImportError:  # pragma: no cover
        return None
    return float(wer(reference, hypothesis))


def dump_records(output_path: Path, records: Iterable[dict]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False) + "\n")


def build_transcription_kwargs() -> dict:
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


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Transcribe Zeroth manifest with faster-whisper")
    parser.add_argument("--manifest", type=Path, required=True, help="원본 manifest(jsonl)")
    parser.add_argument(
        "--output",
        type=Path,
        help="저장할 JSONL 경로 (지정하지 않으면 manifest 이름 기반으로 생성)",
    )
    parser.add_argument("--model", default=DEFAULT_MODEL_ID)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--compute-type", default=None)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--skip-existing", action="store_true", help="이미 존재하는 output 파일은 건너뜁니다")
    args = parser.parse_args(argv)

    project_root = Path.cwd()
    for candidate in [project_root, *project_root.parents]:
        if (candidate / "data").exists() and (candidate / "scripts").exists():
            project_root = candidate
            break

    output_path = args.output
    if output_path is None:
        split = args.manifest.stem.replace("raw_samples_", "")
        output_path = project_root / "data/processed/zeroth/manifests" / DEFAULT_OUTPUT_PATTERN.format(split=split)

    if args.skip_existing and output_path.exists():
        print(f"이미 존재하는 출력 파일을 건너뜁니다: {output_path}")
        return 0

    compute_type = args.compute_type
    if compute_type is None:
        try:
            import torch

            if args.device == "cuda" and torch.cuda.is_available():
                compute_type = "int8"
            else:
                compute_type = "float32"
        except ImportError:
            compute_type = "float32"

    print(f"Loading model {args.model} (device={args.device}, compute_type={compute_type})")
    model = WhisperModel(args.model, device=args.device, compute_type=compute_type)
    transcribe_kwargs = build_transcription_kwargs()

    print(f"Manifest: {args.manifest}")
    records = []
    iterator = load_manifest(args.manifest)
    if args.limit is not None:
        from itertools import islice

        iterator = islice(iterator, args.limit)

    for record in tqdm(iterator, desc="Transcribing"):
        audio_path = resolve_audio_path(project_root, record)
        transcript, meta = transcribe_record(model, audio_path, transcribe_kwargs)
        reference = (record.get("text") or "").strip()
        rec = {
            "sample_id": record.get("source_id"),
            "audio_path": record.get("audio_path"),
            "text_reference": reference,
            "transcript": transcript,
            "avg_logprob": meta.get("avg_logprob"),
            "compression_ratio": meta.get("compression_ratio"),
            "no_speech_prob": meta.get("no_speech_prob"),
            "language": meta.get("language"),
            "duration": meta.get("duration"),
        }
        wer_value = compute_reference_wer(reference, transcript)
        if wer_value is not None:
            rec["wer_reference"] = wer_value
        records.append(rec)

    dump_records(output_path, records)
    print(f"Wrote {len(records)} entries to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
