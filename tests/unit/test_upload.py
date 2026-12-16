import asyncio

import pytest
from starlette.requests import Request

from app.api.upload import read_audio
from app.core.exceptions import EmptyFileError, FileTooLargeError


def make_request(chunks: list[bytes]) -> Request:
    messages = [
        {"type": "http.request", "body": chunk, "more_body": i < len(chunks) - 1}
        for i, chunk in enumerate(chunks)
    ] or [{"type": "http.request", "body": b"", "more_body": False}]

    async def receive() -> dict[str, object]:
        return messages.pop(0)

    return Request({"type": "http", "method": "POST", "headers": []}, receive)


@pytest.mark.parametrize(
    ("chunks", "max_bytes", "expected"),
    [
        ([b"abc"], 10, b"abc"),
        ([b"ab", b"cd", b"ef"], 6, b"abcdef"),
    ],
)
def test_read_audio_returns_body(
    chunks: list[bytes], max_bytes: int, expected: bytes
) -> None:
    assert asyncio.run(read_audio(make_request(chunks), max_bytes)) == expected


@pytest.mark.parametrize(
    ("chunks", "max_bytes", "error"),
    [
        ([], 10, EmptyFileError),
        ([b"abcd", b"efgh"], 6, FileTooLargeError),
    ],
)
def test_read_audio_rejects_invalid_body(
    chunks: list[bytes], max_bytes: int, error: type[Exception]
) -> None:
    with pytest.raises(error):
        asyncio.run(read_audio(make_request(chunks), max_bytes))
