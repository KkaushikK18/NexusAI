import os
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def keys(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, timeout=3)


def principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> tuple[str, str]:
    if credentials is None:
        raise HTTPException(
            401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        token = credentials.credentials
        if os.getenv("NEXUS_AUTH_MODE") == "local":
            issuer = "nexus-local"
            audience = "nexus-api"
            secret = os.environ["NEXUS_LOCAL_SECRET"]
            if len(secret) < 32:
                raise ValueError("Invalid configuration")
            key: str | jwt.PyJWK = secret
            algorithm = "HS256"
        else:
            issuer = os.environ["OIDC_ISSUER"]
            audience = os.environ["OIDC_AUDIENCE"]
            url = os.environ["OIDC_JWKS_URL"]
            if not url.startswith("https://") or not issuer.startswith("https://"):
                raise ValueError("Invalid configuration")
            key = keys(url).get_signing_key_from_jwt(token)
            algorithm = "RS256"
        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
        if not isinstance(claims["sub"], str) or not claims["sub"].strip():
            raise ValueError("Missing subject")
        return issuer, claims["sub"]
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(
            401, "Invalid bearer token", headers={"WWW-Authenticate": "Bearer"}
        ) from exc
