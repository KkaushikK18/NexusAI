import json
import time
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from nexus import auth


def test_oidc_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = "https://identity.example.test"
    monkeypatch.setenv("NEXUS_AUTH_MODE", "oidc")
    monkeypatch.setenv("OIDC_ISSUER", issuer)
    monkeypatch.setenv("OIDC_JWKS_URL", issuer + "/keys")
    monkeypatch.setenv("OIDC_AUDIENCE", "nexus")
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.PyJWK.from_dict(
        json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    )
    monkeypatch.setattr(
        auth, "keys", lambda _: Mock(get_signing_key_from_jwt=Mock(return_value=jwk))
    )
    now = int(time.time())
    claims = {
        "sub": "person",
        "iss": issuer,
        "aud": "nexus",
        "iat": now,
        "exp": now + 120,
    }

    def credentials(token: str) -> HTTPAuthorizationCredentials:
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    assert auth.bearer_identity(
        credentials(jwt.encode(claims, private, algorithm="RS256"))
    ) == (issuer, "person")
    invalid = [
        jwt.encode(
            {**claims, "iss": "https://other.example.test"}, private, algorithm="RS256"
        ),
        jwt.encode({**claims, "aud": "other"}, private, algorithm="RS256"),
        jwt.encode(claims, "x" * 40, algorithm="HS256"),
    ]
    for token in invalid:
        with pytest.raises(HTTPException) as error:
            auth.bearer_identity(credentials(token))
        assert error.value.status_code == 401
