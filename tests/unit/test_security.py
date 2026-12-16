import pytest
from starlette.requests import Request

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    SESSION_KEY,
    is_authenticated,
    password_matches,
    require_session,
)


def make_request(session: dict[str, object]) -> Request:
    return Request({"type": "http", "session": session})


@pytest.mark.parametrize(
    ("password", "expected"),
    [("secret", True), ("wrong", False), ("", False), ("sécret", False)],
)
def test_password_matches(password: str, expected: bool) -> None:
    settings = Settings(_env_file=None, ui_password="secret")

    assert password_matches(password, settings) is expected


@pytest.mark.parametrize(
    ("session", "expected"),
    [({SESSION_KEY: True}, True), ({}, False), ({SESSION_KEY: "yes"}, False)],
)
def test_is_authenticated(session: dict[str, object], expected: bool) -> None:
    assert is_authenticated(make_request(session)) is expected


def test_require_session_rejects_missing_session() -> None:
    with pytest.raises(UnauthorizedError):
        require_session(make_request({}))


def test_require_session_accepts_valid_session() -> None:
    assert require_session(make_request({SESSION_KEY: True})) is None
