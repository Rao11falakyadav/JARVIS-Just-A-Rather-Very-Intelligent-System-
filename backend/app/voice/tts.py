"""Text-to-Speech provider supporting local Piper CLI binary with honest browser TTS fallback."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.core.config import get_settings


class TTSService:
    def _resolve_piper(self) -> tuple[str | None, str | None]:
        settings = get_settings()
        bin_path = settings.jarvis_piper_bin.strip() or shutil.which("piper")
        model_path = settings.jarvis_piper_model_path.strip()
        if bin_path and Path(bin_path).exists() and model_path and Path(model_path).exists():
            return bin_path, model_path
        return None, None

    def status(self) -> dict[str, Any]:
        settings = get_settings()
        bin_path, model_path = self._resolve_piper()
        piper_ready = bool(bin_path and model_path) and settings.jarvis_tts_provider != "browser_only"
        return {
            "configured_provider": settings.jarvis_tts_provider,
            "piper_binary_found": bool(settings.jarvis_piper_bin or shutil.which("piper")),
            "piper_model_configured": bool(settings.jarvis_piper_model_path and Path(settings.jarvis_piper_model_path).exists()),
            "active_backend": "piper" if piper_ready else "browser_speech_synthesis",
            "interruptible": True,
            "note": (
                "Piper local neural TTS is ready."
                if piper_ready
                else "Piper binary/voice model (.onnx) is not installed; browser SpeechSynthesis (interruptible, zero extra RAM) is active."
            ),
        }

    async def synthesize(self, text: str) -> tuple[bytes | None, dict[str, Any]]:
        clean = text.strip()[:2000]
        if not clean:
            return None, {"engine": "none", "fallback": "browser_speech_synthesis", "message": "Empty text"}

        settings = get_settings()
        bin_path, model_path = self._resolve_piper()
        if settings.jarvis_tts_provider == "browser_only" or not (bin_path and model_path):
            return None, {
                "engine": "browser_speech_synthesis",
                "fallback": "browser_speech_synthesis",
                "text": clean,
                "message": "Piper not installed; speak client-side with interruptible SpeechSynthesis.",
            }

        def _run_piper() -> bytes:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                out_path = Path(tmp.name)
            try:
                proc = subprocess.run(
                    [bin_path, "--model", model_path, "--output_file", str(out_path)],
                    input=clean.encode("utf-8"),
                    capture_output=True,
                    timeout=30,
                    shell=False,
                )
                if proc.returncode != 0:
                    raise RuntimeError(proc.stderr.decode("utf-8", errors="replace")[:300])
                return out_path.read_bytes()
            finally:
                out_path.unlink(missing_ok=True)

        try:
            wav_bytes = await asyncio.to_thread(_run_piper)
            return wav_bytes, {"engine": "piper", "content_type": "audio/wav"}
        except Exception as exc:
            return None, {
                "engine": "piper_error",
                "fallback": "browser_speech_synthesis",
                "message": str(exc),
            }


tts_service = TTSService()
