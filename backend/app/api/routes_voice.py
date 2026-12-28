"""Voice intelligence routes: STT capability/transcription, VAD analysis, TTS capability/synthesis."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, require_role
from app.core.errors import ValidationError
from app.core.security import Role
from app.db.models import User
from app.voice.stt import stt_service
from app.voice.tts import tts_service

router = APIRouter(prefix="/api/voice", tags=["voice"])


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.get("/status")
def voice_status(_user: User = Depends(get_current_user)) -> dict:
    return {
        "stt": stt_service.status(),
        "tts": tts_service.status(),
    }


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    _user: User = Depends(require_role(Role.OPERATOR)),
) -> dict:
    audio_bytes = await file.read()
    if len(audio_bytes) > 15 * 1024 * 1024:
        raise ValidationError("Audio upload exceeds 15 MB limit.")
    if not audio_bytes:
        raise ValidationError("Audio upload is empty.")
    return await stt_service.transcribe_wav(audio_bytes, filename=file.filename or "recording.wav")


@router.post("/synthesize")
async def synthesize_speech(
    body: SynthesizeRequest,
    _user: User = Depends(require_role(Role.OPERATOR)),
):
    wav_bytes, meta = await tts_service.synthesize(body.text)
    if wav_bytes is not None:
        return Response(content=wav_bytes, media_type="audio/wav", headers={"X-Voice-Engine": meta["engine"]})
    return JSONResponse(status_code=200, content=meta)
