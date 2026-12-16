from fastapi import Request

from app.core.exceptions import EmptyFileError, FileTooLargeError


async def read_audio(request: Request, max_bytes: int) -> bytes:
    """Read the raw request body as audio, stopping as soon as it exceeds max_bytes."""
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > max_bytes:
            raise FileTooLargeError(f"Audio file exceeds the {max_bytes} byte limit")
    if not audio:
        raise EmptyFileError("Uploaded audio file is empty")
    return bytes(audio)
