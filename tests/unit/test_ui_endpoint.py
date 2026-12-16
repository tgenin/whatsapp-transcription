import pytest

from tests.conftest import TEST_PASSWORD, https_client, logged_in_client


def test_index_redirects_to_login_without_session() -> None:
    response = https_client().get("/", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_index_serves_page_with_session() -> None:
    response = logged_in_client().get("/")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"


def test_login_page_redirects_when_already_logged_in() -> None:
    response = logged_in_client().get("/login", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/"


@pytest.mark.parametrize(
    ("password", "expected_location"),
    [(TEST_PASSWORD, "/"), ("wrong-password", "/login?error=1")],
)
def test_login_redirects_according_to_password(
    monkeypatch: pytest.MonkeyPatch, password: str, expected_location: str
) -> None:
    monkeypatch.setattr("app.web.router.FAILED_LOGIN_DELAY_SECONDS", 0)
    client = https_client()

    response = client.post(
        "/login", data={"password": password}, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == expected_location
    assert (client.get("/", follow_redirects=False).status_code == 200) is (
        password == TEST_PASSWORD
    )


def test_session_cookie_is_secure_and_http_only() -> None:
    response = https_client().post(
        "/login", data={"password": TEST_PASSWORD}, follow_redirects=False
    )

    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_logout_clears_session() -> None:
    client = logged_in_client()

    response = client.post("/logout", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.get("/", follow_redirects=False).status_code == 303


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/login", "text/html; charset=utf-8"),
        ("/manifest.json", "application/manifest+json"),
        ("/sw.js", "application/javascript"),
        ("/icon.svg", "image/svg+xml"),
    ],
)
def test_public_assets_are_served_without_session(path: str, content_type: str) -> None:
    response = https_client().get(path)

    assert response.status_code == 200
    assert response.headers["content-type"] == content_type


def test_share_target_fallback_redirects_to_index() -> None:
    response = https_client().post("/share-target", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/"
