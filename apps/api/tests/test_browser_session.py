import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from test_enterprise import database  # noqa: F401

from nexus import browser_session
from nexus.local import ROOT
from nexus.main import app

START = "/api/v1/session"


@pytest.fixture
def session_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    # Use the existing local cache. Random session IDs keep tests isolated.
    url = dotenv_values(ROOT / ".env.runtime").get("REDIS_URL")
    assert url
    monkeypatch.setenv("REDIS_URL", url)


@pytest.mark.usefixtures("database", "session_cache")
def test_demo_browser_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_LOCAL_WEB_LOGIN", "1")
    monkeypatch.delenv("NEXUS_PUBLIC_ORIGIN", raising=False)
    with TestClient(app, base_url="http://127.0.0.1:3000") as client:
        origin = {"Origin": "http://127.0.0.1:3000"}
        assert client.get(START + "/options").json() == {"mode": "demo"}
        assert client.get("/api/v1/workspaces").status_code == 401
        assert client.post(START + "/demo", headers=origin).status_code == 204
        cookie = client.cookies.get(browser_session.SESSION)
        assert cookie and len(cookie) == 43
        assert client.get("/api/v1/me").status_code == 200
        assert client.post(START + "/logout").status_code == 403
        assert client.get("/api/v1/me").status_code == 200
        assert client.post(START + "/logout", headers=origin).status_code == 204
        assert client.get("/api/v1/me").status_code == 401
        assert (
            client.get(
                "/api/v1/me", headers={"Cookie": f"{browser_session.SESSION}={cookie}"}
            ).status_code
            == 401
        )
        monkeypatch.setenv("NEXUS_LOCAL_WEB_LOGIN", "0")
        assert client.post(START + "/demo", headers=origin).status_code == 404


@pytest.mark.usefixtures("database", "session_cache")
def test_oidc_cookie_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = "https://identity.example.test"
    origin = "https://nexus.example.test"
    settings = {
        "NEXUS_AUTH_MODE": "oidc",
        "NEXUS_PUBLIC_ORIGIN": origin,
        "OIDC_ISSUER": issuer,
        "OIDC_JWKS_URL": issuer + "/keys",
        "OIDC_CLIENT_ID": "browser",
        "OIDC_CLIENT_SECRET": "fixture-secret",
        "OIDC_AUTHORIZATION_URL": issuer + "/authorize",
        "OIDC_TOKEN_URL": issuer + "/token",
    }
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.PyJWK.from_dict(
        json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    )
    monkeypatch.setattr(
        jwt,
        "PyJWKClient",
        lambda *a, **k: Mock(get_signing_key_from_jwt=Mock(return_value=jwk)),
    )

    with TestClient(app, base_url=origin, follow_redirects=False) as client:
        assert client.get(START + "/options").json() == {"mode": "oidc"}
        start = client.get(START + "/login")
        params = parse_qs(urlsplit(start.headers["location"]).query)
        assert params["code_challenge_method"] == ["S256"]
        assert params["redirect_uri"] == [origin + START + "/callback"]
        assert "Secure" in start.headers["set-cookie"]
        nonce = params["nonce"][0]
        now = datetime.now(UTC)
        token = jwt.encode(
            {
                "iss": issuer,
                "sub": "fixture-user",
                "aud": "browser",
                "nonce": nonce,
                "iat": now,
                "exp": now + timedelta(minutes=5),
            },
            private,
            algorithm="RS256",
        )

        def token_request(url: str, **kwargs: object) -> Mock:
            assert url == issuer + "/token"
            assert kwargs["auth"] == ("browser", "fixture-secret")
            data = kwargs["data"]
            assert isinstance(data, dict)
            hashed = hashlib.sha256(data["code_verifier"].encode()).digest()
            assert (
                base64.urlsafe_b64encode(hashed).decode().rstrip("=")
                == params["code_challenge"][0]
            )
            return Mock(json=Mock(return_value={"id_token": token}))

        monkeypatch.setattr(httpx2, "post", token_request)
        response = client.get(
            START + "/callback",
            params={"state": params["state"][0], "code": "fixture-code"},
        )
        assert response.headers["location"] == "/console"
        cookie_headers = response.headers.get_list("set-cookie")
        assert any(
            "__Host-nexus_session=" in cookie
            and "HttpOnly" in cookie
            and "Secure" in cookie
            for cookie in cookie_headers
        )
        assert client.get("/api/v1/me").status_code == 200
        assert (
            client.post(START + "/logout", headers={"Origin": origin}).status_code
            == 204
        )
        assert client.get("/api/v1/me").status_code == 401
