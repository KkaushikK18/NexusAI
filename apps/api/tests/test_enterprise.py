import json
import os
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
import psycopg
import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy.engine import make_url

from nexus.local import ROOT
from nexus.main import app
from nexus.workspaces import engine

api = TestClient(app)
SECRET = "integration-only-ephemeral-test-secret-123456"


def headers(
    subject: str, minutes: int = 10, audience: str = "nexus-api"
) -> dict[str, str]:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "iss": "nexus-local",
            "sub": subject,
            "aud": audience,
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        },
        SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    owner = os.getenv("DATABASE_URL") or dotenv_values(ROOT / ".env").get(
        "DATABASE_URL"
    )
    runtime = dotenv_values(ROOT / ".env.runtime").get("NEXUS_RUNTIME_URL")
    if not owner or not runtime:
        pytest.fail(
            "Start PostgreSQL, migrate and bootstrap local credentials before integration tests."
        )
    name = "nexus_test_" + uuid4().hex

    def url(base: str) -> str:
        return make_url(base).set(database=name).render_as_string(hide_password=False)

    with psycopg.connect(owner, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            monkeypatch.setenv("DATABASE_URL", url(owner))
            monkeypatch.setenv("NEXUS_RUNTIME_URL", url(runtime))
            monkeypatch.setenv("NEXUS_AUTH_MODE", "local")
            monkeypatch.setenv("NEXUS_LOCAL_SECRET", SECRET)
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=ROOT / "apps/api",
                check=True,
            )
            engine.cache_clear()
            yield url(runtime)
        finally:
            engine().dispose()
            engine.cache_clear()
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def test_invalid_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_AUTH_MODE", "local")
    monkeypatch.setenv("NEXUS_LOCAL_SECRET", SECRET)
    for invalid in (
        {},
        headers("guest", -1),
        headers("guest", audience="other"),
        {"Authorization": "Bearer bad"},
    ):
        assert api.get("/api/v1/me", headers=invalid).status_code == 401


def test_enterprise(database: str, tmp_path: Path) -> None:
    base = "/api/v1/workspaces"
    owner, other = headers("founder"), headers("member")
    account = api.get("/api/v1/me", headers=other).json()["user_id"]
    created = api.post(base, headers=owner, json={"name": "Meridian"})
    assert created.status_code == 201, created.text
    space = created.json()["id"]
    route = f"{base}/{space}"
    member = f"{route}/members/{account}"
    assert api.get(base, headers=other).json() == []
    assert api.get(route + "/sales", headers=other).status_code == 404
    assert api.patch(route, headers=other, json={"name": "other"}).status_code == 404
    assert api.put(member, headers=owner, json={"role": "viewer"}).status_code == 200
    assert api.get(base, headers=other).json()[0]["role"] == "viewer"
    assert api.get(route + "/sales", headers=other).status_code == 403
    assert (
        api.put(member, headers=other, json={"role": "administrator"}).status_code
        == 403
    )
    assert api.put(member, headers=owner, json={"role": "analyst"}).status_code == 200
    command = [
        sys.executable,
        str(ROOT / "demo_company/generator/seed.py"),
        space,
        "--size",
        "tiny",
        "--output",
        str(tmp_path),
    ]
    subprocess.run(command, check=True)
    first = (tmp_path / space / "manifest.json").read_bytes()
    subprocess.run(command, check=True)
    assert first == (tmp_path / space / "manifest.json").read_bytes()
    manifest = json.loads(first)
    second = api.post(base, headers=other, json={"name": "Independent tenant"}).json()[
        "id"
    ]
    replica = [second if part == space else part for part in command]
    subprocess.run(replica, check=True)
    assert (tmp_path / second / "manifest.json").read_bytes() == first
    assert api.get(f"{base}/{second}/sales", headers=owner).status_code == 404
    report = api.get(route + "/sales", headers=other).json()
    assert [r["gross_cents"] for r in report] == list(
        manifest["scenarios"][0]["expected_values"].values()
    )
    assert len(manifest["scenarios"]) == 9
    assert (
        subprocess.run(
            [*command, "--seed", "12"], capture_output=True, check=False
        ).returncode
        != 0
    )
    assert api.delete(member, headers=owner).status_code == 204
    assert api.get(route + "/sales", headers=other).status_code == 404
    with psycopg.connect(database) as db:
        db.execute("SELECT set_config('nexus.actor',%s,true)", (account,))
        assert [
            str(r[0]) for r in db.execute("SELECT id FROM identity.workspaces")
        ] == [second]
        assert {
            str(r[0])
            for r in db.execute("SELECT workspace_id FROM commerce.monthly_sales")
        } == {second}
        assert not db.execute(
            "UPDATE identity.workspaces SET name='Changed' WHERE id=%s RETURNING id",
            (space,),
        ).fetchall()
        assert not db.execute(
            "SELECT has_table_privilege(current_user,'commerce.orders','SELECT')"
        ).fetchone()[0]  # type: ignore[index]
