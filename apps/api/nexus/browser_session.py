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
from pydantic import BaseModel, ConfigDict, Field, SecretStr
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


def mode() -> Literal["password", "oidc", "unavailable"]:
    config = os.getenv("NEXUS_AUTH_MODE")
    if (
        not production() and config == "local" and public_origin() in ("", *LOOPBACK)
    ) or (
        config == "password"
        and https_endpoint(public_origin())
        and not urlsplit(public_origin()).path
        and not urlsplit(public_origin()).query
    ):
        return "password"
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
    response: Response,
    identity: tuple[str, str],
    login: str,
    request: Request,
    *,
    version: str = "",
) -> None:
    secret = secrets.token_urlsafe(32)
    try:
        if old := request.cookies.get(cookie_name(SESSION)):
            cache().delete(key("session", old))
        cache().set(
            key("session", secret), json.dumps([login, *identity, version]), ex=LIFETIME
        )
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
    session = json.loads(stored)
    login, issuer, subject = session[:3]
    if login == "password" and mode() == "password" and len(session) == 4:
        from nexus.passwords import version_for

        if version_for(issuer, subject) == session[3]:
            return issuer, subject
    if login == "oidc" and mode() == "oidc" and issuer == os.getenv("OIDC_ISSUER"):
        return issuer, subject
    return None


class PasswordLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)


def count_attempt(bucket: str, limit: int) -> None:
    # Fixed-duration counters avoid lockouts with a sliding expiration.
    with cache().pipeline(transaction=True) as pipeline:
        pipeline.incr(bucket)
        pipeline.expire(bucket, 60, nx=True)
        attempts, _ = pipeline.execute()
    if attempts > limit:
        raise HTTPException(
            429,
            "Too many sign-in attempts. Try again shortly.",
            headers={"Retry-After": "60"},
        )


@router.post("/login", status_code=204)
def password_login(body: PasswordLogin, request: Request) -> Response:
    from nexus.passwords import HASH_SLOTS, email_key, verify_password

    if mode() != "password":
        raise HTTPException(404, "Password sign-in is unavailable.")
    check_origin(request)
    try:
        email = email_key(body.email)
    except ValueError:
        raise HTTPException(401, "Email or password is incorrect.") from None
    bucket = key("login-attempt", email)
    try:
        count_attempt(key("login-attempt", "all"), 90)
        count_attempt(bucket, 8)
    except RedisError:
        raise HTTPException(503, "Browser sessions temporarily unavailable.") from None
    if not HASH_SLOTS.acquire(blocking=False):
        raise HTTPException(
            503, "Sign-in is busy. Try again shortly.", headers={"Retry-After": "1"}
        )
    try:
        identity = verify_password(email, body.password.get_secret_value())
    finally:
        HASH_SLOTS.release()
    if not identity:
        raise HTTPException(401, "Email or password is incorrect.")
    issuer, subject, version = identity
    response = Response(status_code=204)
    remember(response, (issuer, subject), "password", request, version=version)
    return response


class Signup(PasswordLogin):
    invitation: str = Field(
        min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]{43}$"
    )


@router.post("/signup", status_code=204)
def signup(body: Signup, request: Request) -> Response:
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from nexus.passwords import HASH_SLOTS, SALT_BYTES, email_key, password_hash
    from nexus.workspaces import engine

    if mode() != "password":
        raise HTTPException(404, "Password signup is unavailable.")
    check_origin(request)
    value = body.password.get_secret_value()
    if len(value) < 14:
        raise HTTPException(422, "Use a password with at least 14 characters.")
    try:
        address = email_key(body.email)
    except ValueError:
        raise HTTPException(422, "Enter a valid email address.") from None
    try:
        count_attempt(key("signup-attempt", "all"), 60)
        count_attempt(key("signup-attempt", address), 8)
    except RedisError:
        raise HTTPException(503, "Browser sessions temporarily unavailable.") from None
    if not HASH_SLOTS.acquire(blocking=False):
        raise HTTPException(
            503, "Signup is busy. Try again shortly.", headers={"Retry-After": "1"}
        )
    try:
        salt = secrets.token_bytes(SALT_BYTES)
        hashed = password_hash(value, salt)
    finally:
        HASH_SLOTS.release()
    try:
        with engine().begin() as db:
            result = db.execute(
                text(
                    "SELECT * FROM identity.redeem_workspace_invite(:digest,:email,:salt,:hashed)"
                ),
                {
                    "digest": hashlib.sha256(body.invitation.encode()).hexdigest(),
                    "email": address,
                    "salt": salt,
                    "hashed": hashed,
                },
            ).one_or_none()
    except IntegrityError:
        result = None
    if result is None:
        raise HTTPException(
            409,
            "The invitation cannot be used with this email. If you already have an account, sign in.",
        )
    response = Response(status_code=204)
    remember(
        response,
        ("nexus-password", str(result.subject)),
        "password",
        request,
        version=str(result.version),
    )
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
