from urllib.parse import parse_qs, urlparse

from app.core.config import settings
from app.modules.cv import router as cv_router


def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _configure(monkeypatch, *, client_id: str = "client-123", secret: str = "secret-456") -> None:
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_ID", client_id)
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_SECRET", secret)


class _FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: dict | None = None,
        content: bytes = b"",
        headers: dict | None = None,
    ) -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.content = content
        self.headers = headers or {}

    def json(self) -> dict:
        return self._payload


class _FakeClient:
    token_status = 200
    profile_status = 200
    picture_status = 200
    picture_headers = {"content-type": "image/png"}

    def __init__(self, *args, **kwargs) -> None:
        self.calls: list[tuple[str, str]] = []

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, *exc_info) -> bool:
        return False

    def post(self, url: str, data=None, headers=None) -> _FakeResponse:
        self.calls.append(("POST", url))
        return _FakeResponse(self.token_status, {"access_token": "token-abc"})

    def get(self, url: str, headers=None) -> _FakeResponse:
        self.calls.append(("GET", url))
        if "userinfo" in url:
            return _FakeResponse(
                self.profile_status,
                {
                    "given_name": "Jean",
                    "last_name": "Dupont",
                    "name": "Jean Dupont",
                    "email": "jean.dupont@example.com",
                    "picture": "https://media.linkedin.com/photo.png",
                },
            )
        return _FakeResponse(
            self.picture_status,
            {},
            content=b"\x89PNG\r\n\x1a\n" + b"0" * 32,
            headers=self.picture_headers,
        )


def test_linkedin_authorize_unconfigured_returns_not_configured(
    client, register, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_ID", "")
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_SECRET", "")
    headers = _auth(client, register, "li-unconfigured@example.com")

    response = client.get("/api/v1/cv/import/linkedin/authorize", headers=headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["configured"] is False
    assert body["authorize_url"] is None


def test_linkedin_authorize_configured_builds_url(client, register, monkeypatch) -> None:
    _configure(monkeypatch)
    headers = _auth(client, register, "li-authorize@example.com")

    response = client.get("/api/v1/cv/import/linkedin/authorize", headers=headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["configured"] is True
    url = body["authorize_url"]
    assert url.startswith("https://www.linkedin.com/oauth/v2/authorization?")
    query = parse_qs(urlparse(url).query)
    assert query["client_id"] == ["client-123"]
    assert query["response_type"] == ["code"]
    assert query["state"][0]
    assert query["redirect_uri"] == [settings.LINKEDIN_REDIRECT_URI]
    assert "openid" in query["scope"][0]
    assert "email" in query["scope"][0]


def test_linkedin_callback_maps_profile(client, register, monkeypatch) -> None:
    _configure(monkeypatch)
    monkeypatch.setattr(cv_router.httpx, "Client", _FakeClient)
    headers = _auth(client, register, "li-callback@example.com")

    response = client.post(
        "/api/v1/cv/import/linkedin/callback",
        json={"code": "auth-code"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    content = body["content"]
    assert content["basics"]["first_name"] == "Jean"
    assert content["basics"]["last_name"] == "Dupont"
    assert content["basics"]["email"] == "jean.dupont@example.com"
    assert content["basics"]["headline"] == "Jean Dupont"
    assert body["warnings"]
    assert body["photo_base64"]
    assert body["photo_extension"] == "png"


def test_linkedin_callback_unconfigured_returns_503(client, register, monkeypatch) -> None:
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_ID", "")
    monkeypatch.setattr(settings, "LINKEDIN_CLIENT_SECRET", "")
    headers = _auth(client, register, "li-callback-unconfigured@example.com")

    response = client.post(
        "/api/v1/cv/import/linkedin/callback",
        json={"code": "auth-code"},
        headers=headers,
    )

    assert response.status_code == 503
    assert "configuré" in response.json()["error"]["message"]


def test_linkedin_callback_token_failure_returns_error(
    client, register, monkeypatch
) -> None:
    _configure(monkeypatch)

    class _FailingTokenClient(_FakeClient):
        token_status = 400

    monkeypatch.setattr(cv_router.httpx, "Client", _FailingTokenClient)
    headers = _auth(client, register, "li-callback-token-fail@example.com")

    response = client.post(
        "/api/v1/cv/import/linkedin/callback",
        json={"code": "bad-code"},
        headers=headers,
    )

    assert response.status_code in {400, 502}
    assert response.json()["error"]["message"]


def test_linkedin_callback_profile_failure_returns_error(
    client, register, monkeypatch
) -> None:
    _configure(monkeypatch)

    class _FailingProfileClient(_FakeClient):
        profile_status = 500

    monkeypatch.setattr(cv_router.httpx, "Client", _FailingProfileClient)
    headers = _auth(client, register, "li-callback-profile-fail@example.com")

    response = client.post(
        "/api/v1/cv/import/linkedin/callback",
        json={"code": "auth-code"},
        headers=headers,
    )

    assert response.status_code in {400, 502}
    assert response.json()["error"]["message"]
