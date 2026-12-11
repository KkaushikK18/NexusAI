import base64
import hashlib
import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx2
import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from test_enterprise import database  # noqa: F401

from nexus import browser_session
from nexus.local import ROOT, store_password
from nexus.main import app

START = "/api/v1/session"


@pytest.fixture
def session_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    # Use the existing local cache. Random session IDs keep tests isolated.
    url = dotenv_values(ROOT / ".env.runtime").get("REDIS_URL")
    assert url
    monkeypatch.setenv("REDIS_URL", url)


@pytest.mark.usefixtures("database", "session_cache")
def test_password_browser_roles() -> None:
    _, address = str(uuid4()).split("-", 1)
    origin = {"Origin": "http://127.0.0.1:3000"}
    shared_password = secrets.token_urlsafe(24)
    roles = ("administrator", "analyst", "operator", "viewer")
    identities = {}
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        for role in roles:
            email = f"{role}-{address}@example.test"
            user = db.execute(
                "SELECT identity.resolve_user('nexus-password',%s)", (email,)
            ).fetchone()
            assert user
            store_password(db, user[0], email, shared_password)
            identities[role] = (email, user[0])
        space = uuid4()
        db.execute(
            "INSERT INTO identity.workspaces(id,name,creator) VALUES (%s,'Password test',%s)",
            (space, identities["administrator"][1]),
        )
        for role, (_, uid) in identities.items():
            db.execute(
                "INSERT INTO identity.workspace_members VALUES(%s,%s,%s)",
                (space, uid, role),
            )
    for role, (email, uid) in identities.items():
        with TestClient(app, base_url="http://127.0.0.1:3000") as client:
            assert client.get(START + "/options").json() == {"mode": "password"}
            assert client.post(START + "/demo", headers=origin).status_code == 404
            assert client.get("/api/v1/workspaces").status_code == 401
            response = client.post(
                START + "/login",
                headers=origin,
                json={"email": email, "password": "Incorrect password"},
            )
            assert response.status_code == 401
            assert (
                client.post(
                    START + "/login",
                    headers=origin,
                    json={"email": email.upper(), "password": shared_password},
                ).status_code
                == 204
            )
            cookie = client.cookies.get(browser_session.SESSION)
            assert cookie and len(cookie) == 43
            assert client.get("/api/v1/workspaces").json()[0]["role"] == role
            assert client.get(f"/api/v1/workspaces/{space}/actions").status_code == (
                200 if role in ("operator", "administrator") else 403
            )
            assert client.post(START + "/logout").status_code == 403
            if role == "administrator":
                with psycopg.connect(os.environ["DATABASE_URL"]) as db:
                    store_password(db, uid, email, secrets.token_urlsafe(24))
                assert client.get("/api/v1/me").status_code == 401
            assert client.post(START + "/logout", headers=origin).status_code == 204
            assert (
                client.get(
                    "/api/v1/me",
                    headers={"Cookie": f"{browser_session.SESSION}={cookie}"},
                ).status_code
                == 401
            )


@pytest.mark.usefixtures("database", "session_cache")
def test_oidc_cookie_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = "https://identity.example.test"
    origin = "https://nexus.example.test"
    client_secret = secrets.token_urlsafe(24)
    settings = {
        "NEXUS_AUTH_MODE": "oidc",
        "NEXUS_PUBLIC_ORIGIN": origin,
        "OIDC_ISSUER": issuer,
        "OIDC_JWKS_URL": issuer + "/keys",
        "OIDC_CLIENT_ID": "browser",
        "OIDC_CLIENT_SECRET": client_secret,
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
            assert kwargs["auth"] == ("browser", client_secret)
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


@pytest.mark.usefixtures("database", "session_cache")
def test_workspace_invitation_signup() -> None:
    from test_enterprise import headers

    origin = {"Origin": "http://127.0.0.1:3000"}
    admin = headers("invitation-owner")
    visitor = headers("uninvited")
    email = f"{uuid4().hex}@example.test"
    password = secrets.token_urlsafe(24)
    with TestClient(app, base_url=origin["Origin"]) as client:
        workspace = client.post(
            "/api/v1/workspaces", headers=admin, json={"name": "Invite test"}
        )
        assert workspace.status_code == 201
        path = f"/api/v1/workspaces/{workspace.json()['id']}/invites"
        assert (
            client.post(
                path, headers=visitor, json={"email": email, "role": "administrator"}
            ).status_code
            == 404
        )
        issued = client.post(
            path, headers=admin, json={"email": email, "role": "viewer"}
        )
        assert issued.status_code == 201
        payload = {
            "email": email,
            "password": password,
            "invitation": issued.json()["code"],
        }
        assert client.post(START + "/signup", json=payload).status_code == 403
        assert (
            client.post(
                START + "/signup",
                headers=origin,
                json={**payload, "email": f"{uuid4().hex}@example.test"},
            ).status_code
            == 409
        )
        assert (
            client.post(START + "/signup", headers=origin, json=payload).status_code
            == 204
        )
        assert client.get("/api/v1/workspaces").json()[0]["role"] == "viewer"
        assert (
            client.post(START + "/signup", headers=origin, json=payload).status_code
            == 409
        )
        assert (
            client.post(
                path, headers=origin, json={"email": email, "role": "administrator"}
            ).status_code
            == 403
        )
        assert client.post(START + "/logout", headers=origin).status_code == 204
