"""Local-only credential setup and short-lived demo identities."""

import argparse
import os
import secrets
from datetime import UTC, datetime, timedelta
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

import jwt
import psycopg
from dotenv import dotenv_values, load_dotenv
from psycopg import sql

from nexus.passwords import SALT_BYTES, email_key, password_hash

ROOT = Path(__file__).resolve().parents[3]


def init_env() -> None:
    path = ROOT / ".env"
    if path.exists():
        print("Local .env already exists and was left unchanged.")
        return
    value = secrets.token_urlsafe(36)
    local = {
        "POSTGRES_PASSWORD": value,
        "DATABASE_URL": f"postgresql://nexus:{value}@127.0.0.1:55432/nexus",
    }
    template = (ROOT / ".env.example").read_text(encoding="utf8").splitlines()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf8") as out:
        for line in template:
            name = line.partition("=")[0]
            out.write((f"{name}={local[name]}" if name in local else line) + "\n")
    print("Created .env with a random local database credential.")


def bootstrap() -> None:
    load_dotenv(ROOT / ".env")
    path = ROOT / ".env.runtime"
    if not path.exists():
        url = urlsplit(os.environ["DATABASE_URL"])
        password = secrets.token_urlsafe(36)
        host = url.netloc.rsplit("@", 1)[-1]
        runtime = urlunsplit(url._replace(netloc=f"nexus_app:{password}@{host}"))
        with path.open("x", encoding="utf8") as out:
            out.write(
                f"NEXUS_RUNTIME_URL={runtime}\nDATABASE_URL={runtime}\nREDIS_URL={os.environ['REDIS_URL']}\nNEXUS_AUTH_MODE=local\nNEXUS_LOCAL_SECRET={secrets.token_urlsafe(48)}\n"
            )
    settings = dotenv_values(path)
    password = urlsplit(str(settings["NEXUS_RUNTIME_URL"])).password or ""
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='nexus_app'"
        ).fetchone():
            db.execute(
                sql.SQL("CREATE ROLE nexus_app LOGIN PASSWORD {}").format(
                    sql.Literal(password)
                )
            )
        db.execute("GRANT nexus_runtime TO nexus_app")
        reader_url = settings.get("NEXUS_ANALYTICS_URL")
        if not reader_url:
            base = urlsplit(str(settings["NEXUS_RUNTIME_URL"]))
            secret = secrets.token_urlsafe(36)
            reader_url = urlunsplit(
                base._replace(
                    netloc=f"nexus_analytics:{secret}@{base.netloc.rsplit('@', 1)[-1]}"
                )
            )
            with path.open("a", encoding="utf8") as out:
                out.write(f"\nNEXUS_ANALYTICS_URL={reader_url}\n")
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='nexus_analytics'"
        ).fetchone():
            db.execute(
                sql.SQL("CREATE ROLE nexus_analytics LOGIN PASSWORD {}").format(
                    sql.Literal(urlsplit(reader_url).password)
                )
            )
        db.execute("GRANT nexus_analysis_reader TO nexus_analytics")
        db.execute("ALTER ROLE nexus_analytics SET default_transaction_read_only=on")
        worker_url = settings.get("NEXUS_WORKER_URL")
        if not worker_url:
            base = urlsplit(str(settings["NEXUS_RUNTIME_URL"]))
            secret = secrets.token_urlsafe(36)
            worker_url = urlunsplit(
                base._replace(
                    netloc=f"nexus_worker:{secret}@{base.netloc.rsplit('@', 1)[-1]}"
                )
            )
            with path.open("a", encoding="utf8") as out:
                out.write(f"\nNEXUS_WORKER_URL={worker_url}\n")
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='nexus_worker'"
        ).fetchone():
            db.execute(
                sql.SQL("CREATE ROLE nexus_worker LOGIN PASSWORD {}").format(
                    sql.Literal(urlsplit(worker_url).password)
                )
            )
        db.execute("GRANT nexus_ingest TO nexus_worker")
    with psycopg.connect(str(settings["NEXUS_RUNTIME_URL"])) as db:
        db.execute("SELECT identity.actor()")


def store_password(
    db: psycopg.Connection[tuple[object, ...]], user: object, email: str, value: str
) -> None:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = password_hash(value, salt)
    db.execute(
        """
        INSERT INTO identity.password_accounts(user_id,email,salt,password_hash) VALUES(%s,%s,%s,%s)
        ON CONFLICT (user_id) DO UPDATE SET email=excluded.email,salt=excluded.salt,
          password_hash=excluded.password_hash,version=gen_random_uuid()
    """,
        (user, email, salt, digest),
    )


def setup_passwords() -> None:
    load_dotenv(ROOT / ".env")
    storage = (
        Path(os.getenv("LOCALAPPDATA") or (Path.home() / ".local/share")) / "NexusAI"
    )
    storage.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = storage / "meridian-initial-passwords.txt"
    if target.exists():
        raise SystemExit(f"Initial credentials already exist at {target}")
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        admin = db.execute(
            "SELECT id FROM identity.users WHERE issuer='nexus-local' AND subject='meridian-admin'"
        ).fetchone()
        if not admin:
            raise SystemExit("No seeded Meridian administrator was found.")
        workspace = db.execute(
            """
            SELECT w.id FROM identity.workspaces w JOIN commerce.dataset_versions d ON d.workspace_id=w.id
            WHERE w.creator=%s AND w.name ILIKE 'Meridian%%'
            ORDER BY w.created_at LIMIT 1
        """,
            (admin[0],),
        ).fetchone()
        if not workspace:
            raise SystemExit("No seeded Meridian workspace was found.")
        records = []
        for role, subject in (
            ("administrator", "admin"),
            ("analyst", "analyst"),
            ("operator", "operator"),
            ("viewer", "viewer"),
        ):
            email = f"{subject}@meridian.example"
            if db.execute(
                "SELECT 1 FROM identity.password_accounts WHERE email=%s", (email,)
            ).fetchone():
                continue
            user = (
                admin
                if subject == "admin"
                else db.execute(
                    "SELECT identity.resolve_user('nexus-password',%s)", (email,)
                ).fetchone()
            )
            assert user
            value = secrets.token_urlsafe(21)
            store_password(db, user[0], email, value)
            db.execute(
                """
                INSERT INTO identity.workspace_members(workspace_id,user_id,role) VALUES(%s,%s,%s)
                ON CONFLICT (workspace_id,user_id) DO NOTHING
            """,
                (workspace[0], user[0], role),
            )
            records.append(f"{role}	{email}	{value}")
        if not records:
            raise SystemExit(
                "Meridian password accounts already exist. Use set-password to reset one."
            )
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf8") as out:
            out.write(
                "Role	Email	Temporary password\n" + "\n".join(records) + "\n"
            )
    print(f"Initial credentials are in {target}")


def set_password(email: str, workspace: str | None, role: str | None) -> None:
    load_dotenv(ROOT / ".env")
    address = email_key(email)
    value = getpass("New password: ")
    if not 14 <= len(value) <= 256 or value != getpass("Confirm password: "):
        raise SystemExit("Passwords must match and contain 14 to 256 characters.")
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        user = db.execute(
            "SELECT user_id FROM identity.password_accounts WHERE email=%s", (address,)
        ).fetchone()
        if not user:
            if not workspace or not role:
                raise SystemExit("New accounts require a workspace ID and role.")
            user = db.execute(
                "SELECT identity.resolve_user('nexus-password',%s)", (address,)
            ).fetchone()
        assert user
        if workspace and role:
            db.execute(
                """
                INSERT INTO identity.workspace_members(workspace_id,user_id,role) VALUES(%s,%s,%s)
                ON CONFLICT(workspace_id,user_id) DO NOTHING
            """,
                (UUID(workspace), user[0], role),
            )
        store_password(db, user[0], address, value)
    print("Password saved.")


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument(
        "command",
        choices=["init-env", "bootstrap", "token", "setup-passwords", "set-password"],
    )
    args.add_argument("subject", nargs="?")
    args.add_argument("--workspace")
    args.add_argument(
        "--role", choices=["viewer", "analyst", "operator", "administrator"]
    )
    options = args.parse_args()
    if options.command == "init-env":
        init_env()
    elif options.command == "bootstrap":
        bootstrap()
    elif options.command == "setup-passwords":
        setup_passwords()
    elif options.command == "set-password":
        if not options.subject or bool(options.workspace) != bool(options.role):
            args.error(
                "set-password requires an email. Provide workspace and role together for provisioning."
            )
        set_password(options.subject, options.workspace, options.role)
    elif options.subject:
        settings = dotenv_values(ROOT / ".env.runtime")
        now = datetime.now(UTC)
        print(
            jwt.encode(
                {
                    "sub": options.subject,
                    "iss": "nexus-local",
                    "aud": "nexus-api",
                    "iat": now,
                    "exp": now + timedelta(minutes=30),
                },
                str(settings["NEXUS_LOCAL_SECRET"]),
                algorithm="HS256",
            )
        )
    else:
        args.error("token requires a subject")


if __name__ == "__main__":
    main()
