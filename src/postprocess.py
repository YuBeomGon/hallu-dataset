"""Audio post-processing transforms (reverb, packet loss)."""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import numpy as np
import pyroomacoustics as pra

from .configs import PacketLossConfig, ReverbConfig


def apply_convolution_reverb(
    x: np.ndarray,
    sr: int = 16_000,
    rt60: float = 0.8,
    room_dim: Tuple[float, float, float] = (6.0, 5.0, 3.0),
    src: Tuple[float, float, float] = (2.0, 2.0, 1.5),
    mic: Tuple[float, float, float] = (4.0, 3.0, 1.5),
    wet: float = 0.3,
) -> np.ndarray:
    e_absorption, max_order = pra.inverse_sabine(rt60, room_dim)
    room = pra.ShoeBox(room_dim, fs=sr, materials=pra.Material(e_absorption), max_order=max_order)
    room.add_source(src)
    mic_array = np.array(mic, dtype=float).reshape(-1, 1)
    room.add_microphone_array(mic_array)
    room.compute_rir()
    h = room.rir[0][0]
    y = np.convolve(x, h, mode="full")[: len(x)]
    return ((1 - wet) * x + wet * y).astype(np.float32)


def simulate_packet_loss_inplace(
    x: np.ndarray,
    sr: int = 16_000,
    frame_ms: int = 20,
    loss_rate: float = 0.08,
    mode: str = "mute",
    xfade_ms: int = 5,
    bandlimit: bool = False,
    seed: Optional[int] = None,
    return_stats: bool = False,
):
    from scipy.signal import butter, lfilter

    assert x.ndim == 1
    x = x.astype(np.float32, copy=True)
    n = int(sr * frame_ms / 1000)
    L0 = len(x)
    L = ((L0 + n - 1) // n) * n
    if L != L0:
        x = np.pad(x, (0, L - L0)).astype(np.float32)
    Y = x.reshape(-1, n)
    F = Y.shape[0]

    rng = np.random.default_rng(seed)
    drop = rng.random(F) < float(loss_rate)

    if mode == "repeat" and drop[0]:
        drop[0] = False

    if mode == "mute":
        Y[drop, :] = 0.0
    elif mode == "repeat":
        idx = np.where(drop)[0]
        for i in idx:
            Y[i, :] = Y[i - 1, :] if i > 0 else 0.0
    elif mode == "noise":
        k = int(drop.sum())
        if k > 0:
            Y[drop, :] = 0.002 * rng.standard_normal((k, n)).astype(np.float32)
    dropped = int(drop.sum())

    xf = int(sr * xfade_ms / 1000)
    if xf > 0:
        xf = min(xf, n)
    if xf > 0 and F > 1:
        w = 0.5 * (1 - np.cos(np.linspace(0, math.pi, xf))).astype(np.float32)
        for i in range(1, F):
            if drop[i] or drop[i - 1]:
                prev_tail = Y[i - 1, -xf:]
                next_head = Y[i, :xf]
                Y[i, :xf] = prev_tail * (1.0 - w) + next_head * w

    y = Y.reshape(-1)[:L0]
    if bandlimit:
        b, a = butter(4, [300 / (sr / 2), 3400 / (sr / 2)], btype="band")
        y = lfilter(b, a, y).astype(np.float32, copy=False)

    if return_stats:
        return y, {"frames": F, "dropped": dropped, "loss_rate_eff": dropped / F if F else 0.0}
    return y


def sample_point_in_room(room_dim: Tuple[float, float, float], rng) -> Tuple[float, float, float]:
    return tuple(rng.uniform(0.2 * d, 0.8 * d) for d in room_dim)


def maybe_apply_reverb(audio: np.ndarray, sr: int, rng, cfg: ReverbConfig) -> Tuple[np.ndarray, Optional[Dict[str, float]]]:
    if rng.random() > cfg.apply_probability:
        return audio, None

    room_dim = cfg.room_presets[rng.randrange(len(cfg.room_presets))]
    rt60 = rng.uniform(*cfg.rt60_range)
    wet = rng.uniform(*cfg.wet_range)
    src = sample_point_in_room(room_dim, rng)
    mic = sample_point_in_room(room_dim, rng)

    processed = apply_convolution_reverb(audio, sr=sr, rt60=rt60, room_dim=room_dim, src=src, mic=mic, wet=wet)
    meta = {
        "rt60": rt60,
        "wet": wet,
        "room_dim_x": room_dim[0],
        "room_dim_y": room_dim[1],
        "room_dim_z": room_dim[2],
        "src_x": src[0],
        "src_y": src[1],
        "src_z": src[2],
        "mic_x": mic[0],
        "mic_y": mic[1],
        "mic_z": mic[2],
    }
    return processed, meta


def maybe_apply_packet_loss(audio: np.ndarray, sr: int, rng, cfg: PacketLossConfig) -> Tuple[np.ndarray, Optional[Dict[str, float]]]:
    if rng.random() > cfg.apply_probability:
        return audio, None

    loss_rate = rng.uniform(*cfg.loss_rate_range)
    mode = cfg.modes[rng.randrange(len(cfg.modes))]
    xfade_ms = rng.randint(cfg.xfade_ms_range[0], cfg.xfade_ms_range[1] + 1)

    processed = simulate_packet_loss_inplace(
        audio,
        sr=sr,
        frame_ms=cfg.frame_ms,
        loss_rate=loss_rate,
        mode=mode,
        xfade_ms=xfade_ms,
        bandlimit=cfg.bandlimit,
        seed=int(rng.random() * 1_000_000),
    )
    meta = {
        "loss_rate": loss_rate,
        "mode": mode,
        "frame_ms": cfg.frame_ms,
        "xfade_ms": int(xfade_ms),
        "bandlimit": cfg.bandlimit,
    }
    return processed, meta
