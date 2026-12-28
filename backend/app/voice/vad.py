"""Real WAV audio parser and RMS energy-based Voice Activity Detection (no ffmpeg required)."""

from __future__ import annotations

import io
import wave
from typing import Any

import numpy as np


def analyze_wav_vad(
    wav_bytes: bytes,
    *,
    frame_ms: int = 30,
    energy_threshold: float = 0.015,
    min_speech_frames: int = 3,
) -> dict[str, Any]:
    """Parse PCM WAV bytes and detect speech segments using frame RMS energy."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sample_rate = wf.getframerate()
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sample_width == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sample_width == 4:
        samples = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sample_width} bytes")

    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    duration_s = round(len(samples) / max(sample_rate, 1), 3)
    frame_len = max(1, int(sample_rate * frame_ms / 1000))
    n_chunks = len(samples) // frame_len

    segments: list[dict[str, float]] = []
    speech_start: int | None = None
    active_count = 0
    rms_values: list[float] = []

    for i in range(n_chunks):
        chunk = samples[i * frame_len : (i + 1) * frame_len]
        rms = float(np.sqrt(np.mean(chunk * chunk))) if chunk.size else 0.0
        rms_values.append(rms)
        if rms >= energy_threshold:
            if speech_start is None:
                speech_start = i
            active_count += 1
        else:
            if speech_start is not None:
                if active_count >= min_speech_frames:
                    segments.append(
                        {
                            "start_s": round(speech_start * frame_ms / 1000.0, 3),
                            "end_s": round(i * frame_ms / 1000.0, 3),
                        }
                    )
                speech_start = None
                active_count = 0

    if speech_start is not None and active_count >= min_speech_frames:
        segments.append(
            {
                "start_s": round(speech_start * frame_ms / 1000.0, 3),
                "end_s": round(n_chunks * frame_ms / 1000.0, 3),
            }
        )

    return {
        "sample_rate": sample_rate,
        "channels": channels,
        "duration_s": duration_s,
        "peak_rms": round(max(rms_values), 4) if rms_values else 0.0,
        "mean_rms": round(float(np.mean(rms_values)), 4) if rms_values else 0.0,
        "has_speech": len(segments) > 0,
        "segments": segments,
    }
