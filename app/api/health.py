from fastapi import APIRouter, Depends

from app.models.schemas import HealthResponse, ReadyResponse
from app.services.health import check_health
from app.services.transcription import TranscriptionService, get_transcription_service

router = APIRouter()


@router.get("/ready", response_model=ReadyResponse)
def ready(
    service: TranscriptionService = Depends(get_transcription_service),
) -> ReadyResponse:
    """Cheap probe for Docker: the model is loaded, no inference is run."""
    return ReadyResponse(status="ready")


@router.get("/health", response_model=HealthResponse)
def health(
    service: TranscriptionService = Depends(get_transcription_service),
) -> HealthResponse:
    """End-to-end probe: transcribes the bundled sample."""
    return check_health(service)
