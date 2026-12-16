import secrets

from fastapi import Request

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError

SESSION_KEY = "authenticated"
SESSION_MAX_AGE_SECONDS = 30 * 24 * 60 * 60


def password_matches(password: str, settings: Settings) -> bool:
    expected = settings.ui_password.get_secret_value()
    return secrets.compare_digest(password.encode(), expected.encode())


def is_authenticated(request: Request) -> bool:
    return request.session.get(SESSION_KEY) is True


def require_session(request: Request) -> None:
    if not is_authenticated(request):
        raise UnauthorizedError("Session missing or expired")
