"""Password verification and restricted account lookups."""

import hashlib
import re
import secrets
from threading import BoundedSemaphore

from sqlalchemy import text

from nexus.workspaces import engine

SALT_BYTES = 16
HASH_SLOTS = BoundedSemaphore(2)


def email_key(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not re.fullmatch(
        r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+", email
    ):
        raise ValueError("Enter a valid email address.")
    return email


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=2**17,
        r=8,
        p=1,
        maxmem=160 * 1024 * 1024,
        dklen=32,
    )


def verify_password(email: str, password: str) -> tuple[str, str, str] | None:
    with engine().connect() as db:
        record = db.execute(
            text("SELECT * FROM identity.password_login(:email)"), {"email": email}
        ).one_or_none()
    salt = bytes(record.salt) if record else b"\0" * SALT_BYTES
    actual = password_hash(password, salt)
    if not record or not secrets.compare_digest(actual, bytes(record.password_hash)):
        return None
    return str(record.issuer), str(record.subject), str(record.version)


def version_for(issuer: str, subject: str) -> str | None:
    with engine().connect() as db:
        version = db.scalar(
            text("SELECT identity.password_version(:issuer,:subject)"),
            {"issuer": issuer, "subject": subject},
        )
    return str(version) if version else None
