# whatsapp-transcription

A single-user FastAPI service that transcribes WhatsApp voice notes (Opus audio) to text, running fully locally via [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)

No `ffmpeg` system install is needed — audio decoding is handled by PyAV, which bundles its own FFmpeg libraries.

## Setup

```bash
uv sync
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"  # paste as SESSION_SECRET
```

The first transcription request needs internet access once, to download the Whisper model weights (cached locally afterwards under `~/.cache/huggingface`). Every request after that — including the model inference itself — runs fully offline; no audio or transcript ever leaves the machine.

To avoid any Hugging Face Hub dependency at runtime (e.g. a server with no outbound internet access), pre-download the CTranslate2 model files on a machine that has internet access and point `WHISPER_MODEL_PATH` at that local directory instead — see [Offline deployment](#offline-deployment).

## Configuration

Settings are read from environment variables (see `.env.example`):

| Variable                | Default    | Description                                          |
| ------------------------ | ---------- | ----------------------------------------------------- |
| `WHISPER_MODEL`          | `small`    | faster-whisper model size (used when `WHISPER_MODEL_PATH` is unset) |
| `WHISPER_MODEL_PATH`     | _unset_    | Local directory with a pre-downloaded CTranslate2 model; takes priority over `WHISPER_MODEL` |
| `WHISPER_COMPUTE_TYPE`   | `int8`     | CTranslate2 compute type                               |
| `MAX_UPLOAD_SIZE_BYTES`  | `26214400` | Upload size cap (25 MB)                                |
| `LOG_LEVEL`              | `INFO`     | structlog log level                                    |
| `UI_PASSWORD`            | _required_ | Password for the login page                            |
| `SESSION_SECRET`         | _required_ | Signs the session cookie (≥ 32 characters); changing it signs out every device |

## Running

```bash
make run
```

Starts the app at `http://localhost:8000` with auto-reload. Use `localhost` rather than `127.0.0.1`: the session cookie is `Secure`, and browsers only accept it over plain HTTP on `localhost`.

## Usage

Log in on the web page. The page sends the audio file as the raw request body:

```
POST /transcript?language=fr
Content-Type: audio/ogg
<audio bytes>
```

The endpoint requires the session cookie (`401 unauthorized` otherwise) and reads the body only after checking it. Response:

```json
{
  "text": "...",
  "language": "en",
  "duration_seconds": 3.2,
  "segment_count": 1
}
```

`language` defaults to `fr` and is never auto-detected. A file that cannot be decoded returns `422 audio_decoding_error`; only one transcription runs at a time, a second one gets `429 transcription_busy`.

### Web UI

The upload page is served at `/`. Without a session it redirects to `/login`, which asks for `UI_PASSWORD` and sets a signed, `HttpOnly`, `Secure`, `SameSite=Lax` cookie valid for 30 days. The page shows upload progress and lets you cancel, retry and copy the transcript.

#### Share from WhatsApp (Android)

The web page is a PWA that can be installed and set as a share target, so a WhatsApp voice note can be sent to it directly from the Android share sheet:

1. Open the app's HTTPS URL in Chrome on Android and log in.
2. Use Chrome's install prompt (or menu → "Add to Home screen").
3. In WhatsApp, open a voice message → Share → pick the installed app.

This lands directly on the upload page with the audio file already attached — just pick the language and submit. Requirements/caveats:

- Requires HTTPS (Chrome only allows PWA install and share targets over HTTPS or `localhost`).
- Android/Chrome only — Safari on iOS doesn't support the Web Share Target API.
- If the session has expired, you log in first; the shared file is kept by the service worker and attached once the page loads.
- `/manifest.json`, `/icon.svg` and `/sw.js` are public (no secrets in them): Android's WebAPK minting service fetches the manifest and icon from its own servers, without our cookie.
- If you installed the app before this share-target support existed (or before this fix), remove it from your home screen and reinstall from Chrome — Android only registers share targets at (re)install time.

## Health checks

Both endpoints are unauthenticated.

- `GET /ready` returns `{"status": "ready"}` once the model is loaded, without running inference. The Docker `HEALTHCHECK` calls it every 30 seconds.
- `GET /health` runs a real transcription of a bundled sample clip that only says "Bonjour". A `200` response means the model is loaded and actually producing correct output, not just that the process is up:

```json
{
  "status": "ok",
  "transcribed_text": "Bonjour."
}
```

If inference errors out or the output doesn't match, it returns `503` with `error_code: model_unavailable`; `429` if a transcription is already running.

## Logs

JSON logs via structlog. They never contain transcripts, audio, error messages or tracebacks, only event names and codes. `transcription_completed` carries `source=transcript` or `source=health`. Uvicorn access logs are disabled.

## Offline deployment

To deploy without giving the server access to the Hugging Face Hub, download the model on a machine that does have internet access, then ship the resulting directory alongside the app (e.g. baked into the Docker image or mounted as a volume):

```bash
uv run huggingface-cli download Systran/faster-whisper-small --local-dir ./models/faster-whisper-small
```

On the server, set:

```bash
WHISPER_MODEL_PATH=/path/to/models/faster-whisper-small
```

`WHISPER_MODEL_PATH` takes priority over `WHISPER_MODEL` and is passed straight to faster-whisper as a local model directory, so no network call to the Hub is made at startup.

## Development

```bash
make test        # full test suite (unit + integration)
make test-unit    # unit tests only, no model inference
make lint          # ruff check
make typecheck     # mypy
make format        # ruff format
```

The integration test (`@pytest.mark.integration`) runs a real transcription with the `tiny` model and downloads its weights on first run.

## Known limitations

- **Single user by design**: one transcription at a time, no per-user limits.
- **Cancelling in the page** aborts the request, but the server finishes the current transcription.
- **No duration guard**: only a byte-size cap is enforced on upload. A long, low-bitrate recording could pass the size check but still be slow to transcribe.
- **No request timeout**: a stuck or very long transcription will hold the connection open indefinitely.
