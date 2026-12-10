"""Server-side browser sessions and OpenID Connect sign-in."""

import base64
import hashlib
import json
import os
import secrets
from functools import lru_cache
from typing import Literal
from urllib.parse import urlencode, urlsplit

import httpx2
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from redis import Redis
from redis.exceptions import RedisError

from nexus.security import https_endpoint, production

PREFIX = "/api/v1/session"
router = APIRouter(prefix=PREFIX, tags=["Browser session"])
SESSION = "nexus_session"
FLOW = "nexus_sign_in"
LIFETIME = 8 * 60 * 60
LOOPBACK = ("http://127.0.0.1:3000", "http://localhost:3000")


@lru_cache(maxsize=2)
def redis_at(url: str) -> Redis:
    return Redis.from_url(
        url, socket_timeout=2, socket_connect_timeout=2, decode_responses=True
    )


def cache() -> Redis:
    return redis_at(os.environ["REDIS_URL"])


def key(namespace: str, value: str) -> str:
    return f"nexus:web:{namespace}:" + hashlib.sha256(value.encode()).hexdigest()


def public_origin() -> str:
    return os.getenv("NEXUS_PUBLIC_ORIGIN", "").rstrip("/")


def cookie_name(name: str) -> str:
    return ("__Host-" if secure() else "") + name


def secure() -> bool:
    return production() or public_origin().startswith("https://")


def check_origin(request: Request) -> None:
    allowed = (public_origin(),) if production() or public_origin() else LOOPBACK
    if not request.headers.get("origin") or request.headers["origin"] not in allowed:
        raise HTTPException(403, "Same-origin browser request required.")


class OIDCError(ValueError):
    pass


def provider() -> dict[str, str]:
    values = {
        name: os.getenv("OIDC_" + name.upper(), "")
        for name in (
            "issuer",
            "jwks_url",
            "authorization_url",
            "token_url",
            "client_id",
            "client_secret",
        )
    }
    origin = public_origin()
    if (
        not https_endpoint(origin)
        or urlsplit(origin).path
        or urlsplit(origin).query
        or not all(
            https_endpoint(values[name])
            for name in ("issuer", "jwks_url", "authorization_url", "token_url")
        )
        or not values["client_id"]
        or not values["client_secret"]
    ):
        raise OIDCError(
            "Browser sign-in requires an HTTPS origin and a configured OIDC client."
        )
    values["redirect_uri"] = origin + PREFIX + "/callback"
    return values


def mode() -> Literal["demo", "oidc", "unavailable"]:
    if (
        not production()
        and os.getenv("NEXUS_AUTH_MODE") == "local"
        and os.getenv("NEXUS_LOCAL_WEB_LOGIN") == "1"
    ):
        return "demo" if public_origin() in ("", *LOOPBACK) else "unavailable"
    if os.getenv("NEXUS_AUTH_MODE") == "oidc":
        try:
            provider()
        except OIDCError:
            return "unavailable"
        return "oidc"
    return "unavailable"


@router.get("/options")
def options() -> dict[str, str]:
    return {"mode": mode()}


def remember(
    response: Response, identity: tuple[str, str], login: str, request: Request
) -> None:
    secret = secrets.token_urlsafe(32)
    try:
        if old := request.cookies.get(cookie_name(SESSION)):
            cache().delete(key("session", old))
        cache().set(key("session", secret), json.dumps([login, *identity]), ex=LIFETIME)
    except RedisError:
        raise HTTPException(503, "Browser sessions temporarily unavailable.") from None
    response.set_cookie(
        cookie_name(SESSION),
        secret,
        max_age=LIFETIME,
        httponly=True,
        secure=secure(),
        samesite="lax",
    )


def browser_identity(request: Request) -> tuple[str, str] | None:
    secret = request.cookies.get(cookie_name(SESSION), "")
    if not secret or len(secret) != 43:
        return None
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_origin(request)
    try:
        stored = cache().get(key("session", secret))
    except RedisError:
        raise HTTPException(503, "Browser sessions temporarily unavailable.") from None
    if not isinstance(stored, str):
        return None
    login, issuer, subject = json.loads(stored)
    if login == "demo" and mode() == "demo" and issuer == "nexus-local":
        return issuer, subject
    if login == "oidc" and mode() == "oidc" and issuer == os.getenv("OIDC_ISSUER"):
        return issuer, subject
    return None


@router.post("/demo", status_code=204)
def demo(request: Request) -> Response:
    if mode() != "demo":
        raise HTTPException(404, "Local demo sign-in is disabled.")
    check_origin(request)
    response = Response(status_code=204)
    remember(response, ("nexus-local", "meridian-admin"), "demo", request)
    return response


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    check_origin(request)
    if secret := request.cookies.get(cookie_name(SESSION)):
        try:
            cache().delete(key("session", secret))
        except RedisError:
            raise HTTPException(
                503, "Browser sessions temporarily unavailable."
            ) from None
    response = Response(status_code=204)
    response.delete_cookie(
        cookie_name(SESSION), httponly=True, secure=secure(), samesite="lax"
    )
    return response


@router.get("/login")
def login() -> RedirectResponse:
    if mode() != "oidc":
        raise HTTPException(404, "OIDC sign-in is unavailable.")
    settings = provider()
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    probe = secrets.token_urlsafe(32)
    payload = {"state": state, "nonce": nonce, "verifier": verifier}
    try:
        cache().set(key("flow", probe), json.dumps(payload), ex=300)
    except RedisError:
        raise HTTPException(503, "Browser sessions temporarily unavailable.") from None
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    args = urlencode(
        {
            "response_type": "code",
            "client_id": settings["client_id"],
            "redirect_uri": settings["redirect_uri"],
            "scope": "openid",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    endpoint = settings["authorization_url"]
    response = RedirectResponse(
        endpoint + ("&" if urlsplit(endpoint).query else "?") + args, status_code=303
    )
    response.set_cookie(
        cookie_name(FLOW),
        probe,
        max_age=300,
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return response


def exchange(
    settings: dict[str, str], code: str, flow: dict[str, str]
) -> tuple[str, str]:
    result = httpx2.post(
        settings["token_url"],
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings["redirect_uri"],
            "code_verifier": flow["verifier"],
        },
        auth=(settings["client_id"], settings["client_secret"]),
        timeout=8,
        follow_redirects=False,
    )
    result.raise_for_status()
    token = result.json().get("id_token")
    if not isinstance(token, str) or len(token) > 8192:
        raise OIDCError("Missing ID token.")
    signing_key = jwt.PyJWKClient(
        settings["jwks_url"], timeout=3
    ).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key,
        algorithms=["RS256"],
        audience=settings["client_id"],
        issuer=settings["issuer"],
        options={"require": ["sub", "iss", "aud", "exp", "iat", "nonce"]},
    )
    if claims["nonce"] != flow["nonce"] or (
        ("azp" in claims or isinstance(claims["aud"], list) and len(claims["aud"]) > 1)
        and claims.get("azp") != settings["client_id"]
    ):
        raise OIDCError("Invalid ID token binding.")
    subject = claims["sub"]
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
        raise OIDCError("Invalid subject.")
    return settings["issuer"], subject


@router.get("/callback")
def callback(request: Request, code: str = "", state: str = "") -> RedirectResponse:
    if mode() != "oidc":
        raise HTTPException(404, "OIDC sign-in is unavailable.")
    response = RedirectResponse("/console?signin=failed", status_code=303)
    response.delete_cookie(
        cookie_name(FLOW), httponly=True, secure=True, samesite="lax"
    )
    probe = request.cookies.get(cookie_name(FLOW), "")
    try:
        if len(probe) != 43 or len(state) != 43 or not 0 < len(code) <= 4096:
            return response
        data = cache().getdel(key("flow", probe))
        if not isinstance(data, str):
            return response
        flow = json.loads(data)
        if not secrets.compare_digest(state, flow["state"]):
            return response
        identity = exchange(provider(), code, flow)
        remember(response, identity, "oidc", request)
        response.headers["location"] = "/console"
    except (httpx2.HTTPError, jwt.PyJWTError, ValueError, RedisError, KeyError):
        return response
    return response
