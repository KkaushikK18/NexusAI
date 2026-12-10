"""Local-only credential setup and short-lived demo identities."""

import argparse
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import jwt
import psycopg
from dotenv import dotenv_values, load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[3]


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
                f"NEXUS_RUNTIME_URL={runtime}\nDATABASE_URL={runtime}\nREDIS_URL={os.environ['REDIS_URL']}\nNEXUS_AUTH_MODE=local\nNEXUS_LOCAL_WEB_LOGIN=1\nNEXUS_LOCAL_SECRET={secrets.token_urlsafe(48)}\n"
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


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("command", choices=["bootstrap", "token"])
    args.add_argument("subject", nargs="?")
    options = args.parse_args()
    if options.command == "bootstrap":
        bootstrap()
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
