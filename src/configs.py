"""Configuration dataclasses for hallucination sweeps."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence, Tuple


@dataclass
class NoiseFilterConfig:
    source: str = "aihub_130"
    tags: Sequence[str] = field(default_factory=tuple)
    subset: Optional[str] = "train"
    min_duration: float = 0.0
    max_duration: Optional[float] = None
    min_active_ratio: Optional[float] = None
    max_active_ratio: Optional[float] = None
    min_speech_ratio: Optional[float] = None
    max_speech_ratio: Optional[float] = 0.02


@dataclass
class MixConfig:
    margin_start_range: Tuple[float, float] = (2.0, 3.0)
    tail_margin_range: Tuple[float, float] = (5.0, 10.0)
    snr_range_db: Tuple[float, float] = (10.0, 15.0)
    ducking_db: Optional[float] = None
    target_sr: int = 16_000
    headroom_db: float = -6.0


@dataclass
class ReverbConfig:
    apply_probability: float = 0.5
    rt60_range: Tuple[float, float] = (0.4, 1.2)
    wet_range: Tuple[float, float] = (0.25, 0.55)
    room_presets: Sequence[Tuple[float, float, float]] = field(
        default_factory=lambda: (
            (5.0, 4.0, 2.8),
            (7.0, 5.0, 3.0),
            (10.0, 7.0, 3.5),
        )
    )


@dataclass
class PacketLossConfig:
    apply_probability: float = 0.5
    loss_rate_range: Tuple[float, float] = (0.05, 0.15)
    modes: Sequence[str] = field(default_factory=lambda: ("mute", "repeat", "noise"))
    frame_ms: int = 20
    xfade_ms_range: Tuple[int, int] = (1, 5)
    bandlimit: bool = False


@dataclass
class SweepConfig:
    manifest_path: Path
    noise_catalog_path: Path
    clean_reference_path: Path
    output_dir: Path
    noise_filter: NoiseFilterConfig = field(default_factory=NoiseFilterConfig)
    mix: MixConfig = field(default_factory=MixConfig)
    reverb: ReverbConfig = field(default_factory=ReverbConfig)
    packet_loss: PacketLossConfig = field(default_factory=PacketLossConfig)
    seed: Optional[int] = None
    iterations: int = 10
    save_audio: bool = True
