import structlog
from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from app.api.upload import read_audio
from app.core.config import Settings, get_settings
from app.core.constants import DEFAULT_LANGUAGE
from app.core.security import require_session
from app.models.schemas import TranscriptResponse
from app.services.transcription import TranscriptionService, get_transcription_service

router = APIRouter()
log = structlog.get_logger()


@router.post(
    "/transcript",
    response_model=TranscriptResponse,
    dependencies=[Depends(require_session)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "audio/ogg": {"schema": {"type": "string", "format": "binary"}}
            },
        }
    },
)
async def transcript(
    request: Request,
    language: str = DEFAULT_LANGUAGE,
    settings: Settings = Depends(get_settings),
    service: TranscriptionService = Depends(get_transcription_service),
) -> TranscriptResponse:
    # The body is read here, after require_session, never before authentication.
    audio = await read_audio(request, settings.max_upload_size_bytes)
    result = await run_in_threadpool(service.transcribe, audio, language)
    log.info("transcription_completed", source="transcript")
    return result
