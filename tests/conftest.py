import os

import pytest
from fastapi.testclient import TestClient

# app.main reads the settings at import time to configure the session cookie.
os.environ.setdefault("UI_PASSWORD", "test-password")
os.environ.setdefault("SESSION_SECRET", "s" * 32)

TEST_PASSWORD = os.environ["UI_PASSWORD"]


def https_client() -> TestClient:
    """The session cookie is Secure, so it only travels over https."""
    from app.main import app

    return TestClient(app, base_url="https://testserver")


def logged_in_client() -> TestClient:
    client = https_client()
    response = client.post(
        "/login", data={"password": TEST_PASSWORD}, follow_redirects=False
    )
    assert response.status_code == 303
    return client


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UI_PASSWORD", TEST_PASSWORD)
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
