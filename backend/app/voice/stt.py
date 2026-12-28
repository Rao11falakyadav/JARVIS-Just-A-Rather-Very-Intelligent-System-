"""Speech-to-Text provider supporting lazy-loaded faster-whisper (int8 CPU) with honest capability probing."""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import logging
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.voice.vad import analyze_wav_vad

logger = logging.getLogger("jarvis.voice.stt")


def _faster_whisper_installed() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


class STTService:
    def __init__(self) -> None:
        self._model = None
        self._loaded_name: str | None = None
        self._last_used: float = 0.0
        self._lock = threading.Lock()

    def status(self) -> dict[str, Any]:
        settings = get_settings()
        installed = _faster_whisper_installed()
        configured = settings.jarvis_stt_provider
        active_backend = "faster_whisper" if (installed and configured != "browser_only") else "browser_speech_api"
        return {
            "configured_provider": configured,
            "faster_whisper_installed": installed,
            "model_name": settings.jarvis_whisper_model,
            "compute_type": settings.jarvis_whisper_compute_type,
            "model_loaded_in_ram": self._model is not None,
            "active_backend": active_backend,
            "text_fallback_available": True,
            "note": (
                "faster-whisper ready (lazy-loaded on demand to conserve 8 GB RAM)."
                if active_backend == "faster_whisper"
                else "faster-whisper is not installed; browser Web Speech API and text fallback are active. Install optional extra `faster-whisper` for offline STT."
            ),
        }

    def maybe_unload_idle(self) -> bool:
        settings = get_settings()
        with self._lock:
            if self._model is not None and (time.time() - self._last_used) > settings.jarvis_whisper_idle_unload_seconds:
                self._model = None
                self._loaded_name = None
                logger.info("Unloaded idle faster-whisper model to free RAM", extra={"event": "stt_unload"})
                return True
        return False

    def _ensure_model(self):
        settings = get_settings()
        with self._lock:
            if self._model is None or self._loaded_name != settings.jarvis_whisper_model:
                whisper_mod = importlib.import_module("faster_whisper")
                whisper_cls = getattr(whisper_mod, "WhisperModel")

                self._model = whisper_cls(
                    settings.jarvis_whisper_model,
                    device="cpu",
                    compute_type=settings.jarvis_whisper_compute_type,
                )
                self._loaded_name = settings.jarvis_whisper_model
            self._last_used = time.time()
            return self._model

    async def transcribe_wav(self, audio_bytes: bytes, filename: str = "audio.wav") -> dict[str, Any]:
        """Run VAD on WAV audio and transcribe via faster-whisper if installed."""
        t0 = time.perf_counter()
        vad_info: dict[str, Any] = {}
        if filename.lower().endswith(".wav") or audio_bytes[:4] == b"RIFF":
            try:
                vad_info = analyze_wav_vad(audio_bytes)
            except Exception as exc:
                vad_info = {"error": f"VAD parse failed: {exc}"}

        settings = get_settings()
        if settings.jarvis_stt_provider == "browser_only" or not _faster_whisper_installed():
            return {
                "transcribed": False,
                "engine": "browser_speech_api_fallback",
                "text": "",
                "vad": vad_info,
                "message": (
                    "Offline faster-whisper is not installed on this machine. "
                    "Use the browser Web Speech microphone mode or install: uv pip install faster-whisper"
                ),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        def _run_whisper() -> tuple[str, str]:
            model = self._ensure_model()
            suffix = Path(filename).suffix or ".wav"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)
            try:
                segments, info = model.transcribe(str(tmp_path), vad_filter=True)
                text = " ".join(seg.text.strip() for seg in segments).strip()
                return text, getattr(info, "language", "en")
            finally:
                tmp_path.unlink(missing_ok=True)
                self._last_used = time.time()

        try:
            text, language = await asyncio.to_thread(_run_whisper)
            return {
                "transcribed": True,
                "engine": f"faster_whisper:{settings.jarvis_whisper_model}",
                "text": text,
                "language": language,
                "vad": vad_info,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        except Exception as exc:
            return {
                "transcribed": False,
                "engine": "faster_whisper_error",
                "text": "",
                "vad": vad_info,
                "message": str(exc),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }


stt_service = STTService()
