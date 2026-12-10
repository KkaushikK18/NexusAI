"""Request-boundary controls shared by every authenticated API route."""

import asyncio
import os
from urllib.parse import urlsplit

from anyio import CapacityLimiter, WouldBlock
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

JSON_BYTES = 64 * 1024
UPLOAD_BYTES = 2 * 1024 * 1024 + 64 * 1024


def production() -> bool:
    return os.getenv("NEXUS_DEPLOYMENT") == "production"


def https_endpoint(value: str) -> bool:
    try:
        parts = urlsplit(value)
        return bool(
            parts.scheme == "https"
            and parts.hostname
            and not parts.username
            and parts.password is None
            and not parts.fragment
        )
    except ValueError:
        return False


def check_deployment() -> None:
    if not production():
        return
    mode = os.getenv("NEXUS_AUTH_MODE")
    if mode == "password":
        origin = os.getenv("NEXUS_PUBLIC_ORIGIN", "").rstrip("/")
        if (
            not https_endpoint(origin)
            or urlsplit(origin).path
            or urlsplit(origin).query
        ):
            raise RuntimeError(
                "Production password sign-in requires an HTTPS public origin."
            )
    elif (
        mode != "oidc"
        or not all(
            https_endpoint(os.getenv(key, ""))
            for key in ("OIDC_ISSUER", "OIDC_JWKS_URL")
        )
        or not os.getenv("OIDC_AUDIENCE", "").strip()
    ):
        raise RuntimeError(
            "Production requires explicit OIDC settings and HTTPS issuer and JWKS endpoints, or the HTTPS password profile."
        )
    if any(
        not os.getenv(key)
        for key in ("NEXUS_RUNTIME_URL", "NEXUS_ANALYTICS_URL", "REDIS_URL")
    ):
        raise RuntimeError(
            "Production requires the configured runtime, analytics and cache connections."
        )


class RequestLimits:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.active = CapacityLimiter(32)
        self.streams = CapacityLimiter(8)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        streaming = path.endswith(("/events", "/stream", "/agents/investigate"))
        limiter = self.streams if streaming else self.active
        try:
            limiter.acquire_nowait()
        except WouldBlock:
            await JSONResponse(
                {"detail": "API capacity reached."}, 503, headers={"Retry-After": "1"}
            )(scope, receive, send)
            return
        try:
            if scope["method"] not in {"POST", "PUT", "PATCH"}:
                await self.app(scope, receive, send)
                return
            upload = scope["method"] == "POST" and path.endswith("/knowledge/documents")
            limit = UPLOAD_BYTES if upload else JSON_BYTES
            headers = dict(scope["headers"])
            declared = headers.get(b"content-length")
            status = 0
            if declared is not None and (not declared.isdigit() or len(declared) > 10):
                status = 400
            elif declared is not None and int(declared) > limit:
                status = 413
            elif headers.get(b"content-encoding", b"identity").lower() != b"identity":
                status = 415
            body = bytearray()
            if not status:
                try:
                    async with asyncio.timeout(10):
                        while True:
                            packet = await receive()
                            if packet["type"] == "http.disconnect":
                                return
                            chunk = packet.get("body", b"")
                            if len(body) + len(chunk) > limit:
                                status = 413
                                break
                            body.extend(chunk)
                            if not packet.get("more_body"):
                                break
                except TimeoutError:
                    status = 408
            if status:
                await JSONResponse({"detail": "Request body rejected."}, status)(
                    scope, receive, send
                )
                return

            pending = True

            async def replay() -> Message:
                nonlocal pending
                if pending:
                    pending = False
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }
                return await receive()

            await self.app(scope, replay, send)
        finally:
            limiter.release()
