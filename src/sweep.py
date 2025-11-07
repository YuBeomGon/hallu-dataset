"""Sweep driver for hallucination data generation."""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
import yaml
from tqdm import trange, tqdm

ALERT_WER_THRESHOLD = 0.7

from .configs import MixConfig, NoiseFilterConfig, PacketLossConfig, ReverbConfig, SweepConfig
from .noise_mix import filter_noise_records, load_manifest, run_mix, select_speech_record
from .postprocess import maybe_apply_packet_loss, maybe_apply_reverb
from .transcribe import build_reference_map, compare_with_reference, load_model, transcribe_array, transcription_kwargs


def _build_config(data: Dict[str, object]) -> SweepConfig:
    def _path(key: str) -> Path:
        value = data.get(key)
        if value is None:
            raise ValueError(f"config missing required key '{key}'")
        return Path(value)

    noise_filter = NoiseFilterConfig(**data.get("noise_filter", {}))
    mix = MixConfig(**data.get("mix", {}))
    reverb = ReverbConfig(**data.get("reverb", {}))
    packet_loss = PacketLossConfig(**data.get("packet_loss", {}))

    cfg = SweepConfig(
        manifest_path=_path("manifest_path"),
        noise_catalog_path=_path("noise_catalog_path"),
        clean_reference_path=_path("clean_reference_path"),
        output_dir=_path("output_dir"),
        noise_filter=noise_filter,
        mix=mix,
        reverb=reverb,
        packet_loss=packet_loss,
        seed=data.get("seed"),
        iterations=data.get("iterations", 10),
        save_audio=data.get("save_audio", True),
    )
    return cfg


def _ensure_output_dirs(cfg: SweepConfig) -> Tuple[Path, Path]:
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = cfg.output_dir / "audio"
    if cfg.save_audio:
        audio_dir.mkdir(parents=True, exist_ok=True)
    csv_path = cfg.output_dir / "results.csv"
    return audio_dir, csv_path


def _choose_noise_record(noise_records: List[dict], required_duration: float, rng: random.Random) -> dict:
    candidates = [rec for rec in noise_records if rec.get("duration_sec", 0.0) >= required_duration]
    if not candidates:
        raise ValueError("요구 조건에 맞는 노이즈를 찾지 못했습니다.")
    return rng.choice(candidates)


def run_iteration(
    idx: int,
    speech_records: List[dict],
    noise_catalog: List[dict],
    cfg: SweepConfig,
    rng: random.Random,
    speech_audio_root: Path,
    noise_audio_root: Path,
) -> Dict[str, object]:
    mix_cfg = cfg.mix

    speech_rec = select_speech_record(speech_records, rng)
    sample_id = speech_rec.get("source_id")
    speech_duration = float(speech_rec.get("duration_sec", 0.0))

    required_duration = speech_duration + mix_cfg.margin_start_range[1] + mix_cfg.tail_margin_range[1]
    noise_candidates = filter_noise_records(
        source=cfg.noise_filter.source,
        catalog=noise_catalog,
        filters=cfg.noise_filter,
        required_duration=required_duration,
    )
    noise_rec = _choose_noise_record(noise_candidates, required_duration, rng)

    mix_result = run_mix(
        speech_rec=speech_rec,
        noise_rec=noise_rec,
        catalog_audio_root=noise_audio_root,
        speech_audio_root=speech_audio_root,
        mix_cfg=mix_cfg,
        rng=rng,
    )

    audio = mix_result["audio"]
    sr = mix_result["sr"]

    reverb_audio, reverb_meta = maybe_apply_reverb(audio, sr, rng, cfg.reverb)
    if reverb_meta:
        audio = reverb_audio
    pkt_audio, pkt_meta = maybe_apply_packet_loss(audio, sr, rng, cfg.packet_loss)
    if pkt_meta:
        audio = pkt_audio

    return {
        "audio": audio,
        "sr": sr,
        "mix": mix_result,
        "speech_record": speech_rec,
        "noise_record": noise_rec,
        "sample_id": sample_id,
        "reverb_meta": reverb_meta,
        "packet_meta": pkt_meta,
    }


def run_sweep(cfg: SweepConfig, device: str = "cuda", compute_type: Optional[str] = None) -> Path:
    rng = random.Random(cfg.seed)
    audio_dir, csv_path = _ensure_output_dirs(cfg)

    speech_records = load_manifest(cfg.manifest_path)
    noise_catalog = load_manifest(cfg.noise_catalog_path)
    reference_map = build_reference_map(cfg.clean_reference_path)

    speech_audio_root = cfg.manifest_path.parent.parent / "wav"
    noise_audio_root = cfg.noise_catalog_path.parent / "noises_16k"

    model = load_model(device=device, compute_type=compute_type)
    kwargs = transcription_kwargs()

    fieldnames = [
        "iteration",
        "sample_id",
        "speech_text",
        "clean_transcript",
        "noise_source",
        "noise_path",
        "snr_target_db",
        "snr_actual_db",
        "margin_start_sec",
        "tail_margin_sec",
        "tail_nonspeech_sec",
        "noise_slice_start_sec",
        "speech_duration_sec",
        "output_path",
        "reverb_applied",
        "packet_loss_applied",
        "reverb_rt60",
        "reverb_wet",
        "reverb_room_dim_x",
        "reverb_room_dim_y",
        "reverb_room_dim_z",
        "reverb_src_x",
        "reverb_src_y",
        "reverb_src_z",
        "reverb_mic_x",
        "reverb_mic_y",
        "reverb_mic_z",
        "packet_loss_rate",
        "packet_mode",
        "packet_frame_ms",
        "packet_xfade_ms",
        "packet_bandlimit",
        "wer_clean",
        "insertions",
        "deletions",
        "substitutions",
        "avg_logprob",
        "compression_ratio",
        "no_speech_prob",
        "transcript",
    ]

    with csv_path.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for i in trange(cfg.iterations, desc="Sweep"):
            result = run_iteration(
                i,
                speech_records,
                noise_catalog,
                cfg,
                rng,
                speech_audio_root=speech_audio_root,
                noise_audio_root=noise_audio_root,
            )

            audio = result["audio"]
            sr = result["sr"]
            sample_id = result["sample_id"]
            mix = result["mix"]
            speech_rec = result["speech_record"]
            noise_rec = result["noise_record"]

            output_path = ""
            if cfg.save_audio:
                out_file = audio_dir / f"{cfg.noise_filter.source}_{i:05d}.wav"
                sf.write(out_file, audio.astype(np.float32), sr)
                output_path = str(out_file)

            transcript, trans_meta = transcribe_array(model, audio.astype(np.float32), kwargs)
            metrics = compare_with_reference(sample_id, transcript, reference_map)
            ref_entry = reference_map.get(str(sample_id), {})

            if metrics.get("wer") is not None and metrics.get("wer", 0.0) >= ALERT_WER_THRESHOLD:
                tqdm.write(
                    f"[Hallucination?] iter={i} sample={sample_id} wer={metrics.get('wer'):.2f} "
                    f"ins={metrics.get('insertions')} tail={mix['tail_nonspeech_sec']:.2f}s"
                )

            row = {
                "iteration": i,
                "sample_id": sample_id,
                "speech_text": speech_rec.get("text", ""),
                "clean_transcript": ref_entry.get("transcript") or ref_entry.get("text_reference") or "",
                "noise_source": cfg.noise_filter.source,
                "noise_path": noise_rec.get("path"),
                "snr_target_db": mix["snr_target_db"],
                "snr_actual_db": mix["snr_actual_db"],
                "margin_start_sec": mix["margin_start_sec"],
                "tail_margin_sec": mix["tail_margin_sec"],
                "tail_nonspeech_sec": mix["tail_nonspeech_sec"],
                "noise_slice_start_sec": mix["noise_slice_start_sec"],
                "speech_duration_sec": mix["speech_duration_sec"],
                "output_path": output_path,
                "reverb_applied": bool(result["reverb_meta"]),
                "packet_loss_applied": bool(result["packet_meta"]),
                "wer_clean": metrics.get("wer"),
                "insertions": metrics.get("insertions"),
                "deletions": metrics.get("deletions"),
                "substitutions": metrics.get("substitutions"),
                "avg_logprob": trans_meta.get("avg_logprob"),
                "compression_ratio": trans_meta.get("compression_ratio"),
                "no_speech_prob": trans_meta.get("no_speech_prob"),
                "transcript": transcript,
            }

            if result["reverb_meta"]:
                for key, value in result["reverb_meta"].items():
                    row[f"reverb_{key}"] = value
            if result["packet_meta"]:
                for key, value in result["packet_meta"].items():
                    row[f"packet_{key}"] = value

            writer.writerow(row)

    return csv_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run hallucination sweep")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--compute-type")
    parser.add_argument("--iterations", type=int)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args(argv)

    with args.config.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    cfg = _build_config(data)

    if args.iterations is not None:
        cfg.iterations = args.iterations
    if args.seed is not None:
        cfg.seed = args.seed

    run_sweep(cfg, device=args.device, compute_type=args.compute_type)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
