from collections.abc import Iterator

import pytest

from app.core.config import Settings, get_settings
from app.core.exceptions import TranscriptionBusyError
from app.main import app
from app.models.schemas import TranscriptResponse
from app.services.transcription import get_transcription_service
from tests.conftest import https_client, logged_in_client


class FakeTranscriptionService:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    def transcribe(self, audio_bytes: bytes, language: str) -> TranscriptResponse:
        self.calls.append((audio_bytes, language))
        if self.error is not None:
            raise self.error
        return TranscriptResponse(
            text="hello world", language="en", duration_seconds=1.2, segment_count=1
        )


@pytest.fixture
def service() -> Iterator[FakeTranscriptionService]:
    fake = FakeTranscriptionService()
    app.dependency_overrides[get_transcription_service] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("query", "expected_language"),
    [("?language=en", "en"), ("", "fr")],
)
def test_transcript_returns_transcription_result(
    service: FakeTranscriptionService, query: str, expected_language: str
) -> None:
    response = logged_in_client().post(f"/transcript{query}", content=b"audio")

    assert response.status_code == 200
    assert response.json() == {
        "text": "hello world",
        "language": "en",
        "duration_seconds": 1.2,
        "segment_count": 1,
    }
    assert service.calls == [(b"audio", expected_language)]


@pytest.mark.parametrize(
    ("content", "max_bytes", "status_code", "error_code"),
    [
        (b"", 100, 400, "empty_file"),
        (b"too-large-audio", 4, 413, "file_too_large"),
    ],
)
def test_transcript_rejects_invalid_upload(
    service: FakeTranscriptionService,
    content: bytes,
    max_bytes: int,
    status_code: int,
    error_code: str,
) -> None:
    settings = Settings(_env_file=None, max_upload_size_bytes=max_bytes)
    app.dependency_overrides[get_settings] = lambda: settings

    response = logged_in_client().post("/transcript", content=content)

    assert response.status_code == status_code
    assert response.json()["error_code"] == error_code
    assert service.calls == []


def test_transcript_rejects_missing_session(service: FakeTranscriptionService) -> None:
    response = https_client().post("/transcript", content=b"audio")

    assert response.status_code == 401
    assert response.json()["error_code"] == "unauthorized"
    assert service.calls == []


def test_transcript_reports_busy_engine(service: FakeTranscriptionService) -> None:
    service.error = TranscriptionBusyError("busy")

    response = logged_in_client().post("/transcript", content=b"audio")

    assert response.status_code == 429
    assert response.json()["error_code"] == "transcription_busy"
