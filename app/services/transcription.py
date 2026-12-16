import io
from functools import lru_cache
from threading import Lock

import av.error
import structlog
from faster_whisper import WhisperModel

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AudioDecodingError,
    InvalidLanguageError,
    TranscriptionBusyError,
    TranscriptionEngineError,
)
from app.models.schemas import TranscriptResponse

log = structlog.get_logger()


class TranscriptionService:
    def __init__(self, settings: Settings) -> None:
        log.info("whisper_model_loading")
        self._model = WhisperModel(
            settings.whisper_model_path or settings.whisper_model,
            device="cpu",
            compute_type=settings.whisper_compute_type,
        )
        # One inference at a time: a second one would only compete for the CPU.
        self._lock = Lock()

    def transcribe(self, audio_bytes: bytes, language: str) -> TranscriptResponse:
        if not self._lock.acquire(blocking=False):
            raise TranscriptionBusyError("Another transcription is running")
        try:
            return self._transcribe(audio_bytes, language)
        finally:
            self._lock.release()

    def _transcribe(self, audio_bytes: bytes, language: str) -> TranscriptResponse:
        try:
            segments, info = self._model.transcribe(
                io.BytesIO(audio_bytes), language=language
            )
            segment_list = list(segments)
        except av.error.FFmpegError as exc:
            raise AudioDecodingError("Could not decode the uploaded audio") from exc
        except ValueError as exc:
            raise InvalidLanguageError(
                f"'{language}' is not a valid language code"
            ) from exc
        except Exception as exc:
            raise TranscriptionEngineError("Transcription failed") from exc

        return TranscriptResponse(
            text=" ".join(segment.text.strip() for segment in segment_list).strip(),
            language=info.language,
            duration_seconds=info.duration,
            segment_count=len(segment_list),
        )


@lru_cache
def get_transcription_service() -> TranscriptionService:
    return TranscriptionService(get_settings())
