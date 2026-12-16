import asyncio
from pathlib import Path

import structlog
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from app.core.config import Settings, get_settings
from app.core.security import SESSION_KEY, is_authenticated, password_matches

STATIC_DIR = Path(__file__).parent / "static"
FAILED_LOGIN_DELAY_SECONDS = 1.0

router = APIRouter()
log = structlog.get_logger()


@router.get("/", response_model=None)
def index(request: Request) -> Response:
    if not is_authenticated(request):
        return RedirectResponse("/login", status_code=303)
    return FileResponse(
        STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"}
    )


@router.get("/login", response_model=None)
def login_page(request: Request) -> Response:
    if is_authenticated(request):
        return RedirectResponse("/", status_code=303)
    return FileResponse(STATIC_DIR / "login.html")


@router.post("/login")
async def login(
    request: Request,
    password: str = Form(...),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    if not password_matches(password, settings):
        log.warning("login_failed")
        # Slow down guessing; the proxy rate limit is the real barrier.
        await asyncio.sleep(FAILED_LOGIN_DELAY_SECONDS)
        return RedirectResponse("/login?error=1", status_code=303)
    request.session.clear()
    request.session[SESSION_KEY] = True
    log.info("login_succeeded")
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request) -> RedirectResponse:
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# The manifest, icon and service worker hold no secrets. Android's WebAPK
# minting service fetches the manifest and icon from its own servers without
# our cookie, so gating them would silently break PWA install.
@router.get("/manifest.json")
def manifest() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "manifest.json", media_type="application/manifest+json"
    )


@router.get("/icon.svg")
def icon() -> FileResponse:
    return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")


@router.get("/sw.js")
def service_worker() -> FileResponse:
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@router.post("/share-target")
def share_target() -> RedirectResponse:
    # The service worker intercepts this POST before it reaches the network.
    # This fallback only runs if the worker has not taken control yet.
    return RedirectResponse("/", status_code=303)
