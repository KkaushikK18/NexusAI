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


class TestDatabaseURL(str):
    __test__ = False

    def __repr__(self) -> str:
        return "<temporary database>"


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
            reader = dotenv_values(ROOT / ".env.runtime").get("NEXUS_ANALYTICS_URL")
            assert reader
            monkeypatch.setenv("NEXUS_ANALYTICS_URL", url(reader))
            worker = dotenv_values(ROOT / ".env.runtime").get("NEXUS_WORKER_URL")
            assert worker
            monkeypatch.setenv("NEXUS_WORKER_URL", url(worker))
            monkeypatch.setenv("NEXUS_AUTH_MODE", "local")
            monkeypatch.setenv("NEXUS_LOCAL_SECRET", SECRET)
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=ROOT / "apps/api",
                check=True,
            )
            engine.cache_clear()
            yield TestDatabaseURL(url(runtime))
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
    question = {"question": "Monthly gross sales"}
    analysis = api.post(route + "/analytics", headers=other, json=question)
    assert analysis.status_code == 200, analysis.text
    assert [r["value"] for r in analysis.json()["rows"]] == [
        r["gross_cents"] for r in report
    ]
    assert analysis.json()["verified"]
    assert (
        api.post(f"{base}/{second}/analytics", headers=owner, json=question).status_code
        == 404
    )
    research = api.post(
        route + "/research",
        headers=other,
        json={"objective": "Verify monthly gross sales"},
    )
    assert research.status_code == 201
    report_data = research.json()
    assert list(report_data["monthly_gross_cents"].values()) == list(
        manifest["scenarios"][0]["expected_values"].values()
    )
    calculation = next(e for e in report_data["evidence"] if e["kind"] == "calculation")
    first_value, last_value = report_data["monthly_gross_cents"].values()
    assert (
        calculation["content"]
        == f"{last_value} - {first_value} = {last_value - first_value} cents"
    )
    assert (
        api.get(route + "/research/evidence/" + calculation["id"], headers=owner).json()
        == calculation
    )
    memory = route + "/memory"
    source = {"report_id": report_data["id"]}
    for kind in ("episodic", "semantic"):
        assert (
            api.post(memory, headers=other, json={**source, "kind": kind}).status_code
            == 201
        )
    context = api.post(
        memory + "/recall",
        headers=other,
        json={"objective": "gross sales", "budget": 1000},
    ).json()
    assert {item["kind"] for item in context["items"]} == {"episodic", "semantic"}
    assert all(
        entry["provenance"].startswith("research/")
        for entry in api.get(memory, headers=other).json()
    )
    assert (
        api.post(
            memory,
            headers=other,
            json={**source, "kind": "semantic", "claim_index": 999},
        ).status_code
        == 422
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


def test_llm_workspace(database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from collections.abc import AsyncGenerator

    from nexus.llm.contracts import Generation, Prompt, Usage
    from nexus.llm.providers import MockProvider, configured

    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    owner = headers("llm-owner")
    outsider = headers("llm-other")
    space = api.post("/api/v1/workspaces", headers=owner, json={"name": "LLM"}).json()[
        "id"
    ]
    base = f"/api/v1/workspaces/{space}/llm"
    body = {"prompt": "classify", "objective": "Compare sales"}
    assert api.post(base + "/generate", json=body, headers=outsider).status_code == 404
    assert api.post(base + "/generate", json=body).status_code == 401
    assert (
        api.post(
            base + "/generate", json={**body, "max_output_tokens": 1025}, headers=owner
        ).status_code
        == 422
    )
    result = api.post(base + "/generate", json=body, headers=owner)
    assert result.status_code == 200, result.text
    assert result.json()["result"] == {"intent": "analysis"}
    assert result.json()["usage"]["source"] == "mock_bytes"
    streamed = api.post(
        base + "/stream", json={**body, "prompt": "brief"}, headers=owner
    )
    assert "event: delta" in streamed.text and "event: done" in streamed.text

    class Malformed(MockProvider):
        async def stream(
            self, request: Generation, prompt: Prompt
        ) -> AsyncGenerator[str | Usage]:
            yield '{"intent":"unsupported"}'
            yield Usage(5, 5, "mock_bytes")

    app.dependency_overrides[configured] = Malformed
    try:
        bad = api.post(base + "/generate", json=body, headers=owner)
        assert bad.status_code == 502 and bad.json()["detail"] == "invalid_output"
    finally:
        app.dependency_overrides.pop(configured)
    summary = api.get(base + "/usage", headers=owner).json()
    assert summary["attempts"] == 4 and summary["provider_tokens"] == 0
    monkeypatch.setenv("NEXUS_DAILY_TOKEN_LIMIT", "1")
    assert api.post(base + "/generate", json=body, headers=owner).status_code == 429
    assert api.get(base + "/usage", headers=owner).json() == summary
    assert api.get(base + "/usage", headers=outsider).status_code == 404


def test_parallel_reservations(database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from uuid import UUID

    from nexus.llm import ledger
    from nexus.llm.contracts import PROMPTS, GatewayError, Generation, Usage
    from nexus.llm.providers import MockProvider

    subject = "quota-owner"
    space = UUID(
        api.post(
            "/api/v1/workspaces", headers=headers(subject), json={"name": "Quota test"}
        ).json()["id"]
    )
    request = Generation(prompt="brief", objective="Compare orders")
    prompt = PROMPTS["brief", 1]
    model = MockProvider.model
    limit = (
        len((request.objective + prompt.system).encode())
        + 256
        + request.max_output_tokens
    )
    monkeypatch.setenv("NEXUS_DAILY_TOKEN_LIMIT", str(limit))
    barrier = Barrier(2)
    identity = ("nexus-local", subject)

    def claim() -> UUID | str:
        barrier.wait(timeout=5)
        try:
            return ledger.reserve(identity, space, uuid4(), request, prompt, model)
        except GatewayError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(claim) for _ in range(2)]
        results = [f.result() for f in futures]
    assert results.count("workspace_token_budget") == 1
    accepted = next(r for r in results if isinstance(r, UUID))
    ledger.settle(identity, accepted, "completed", model, Usage(3, 4, "mock_bytes"))
    usage = api.get(
        f"/api/v1/workspaces/{space}/llm/usage", headers=headers(subject)
    ).json()
    assert usage["attempts"] == 1 and usage["budget_tokens"] == 7


def test_knowledge_baseline(database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from nexus.knowledge.worker import process

    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    owner = headers("knowledge-owner")
    outsider = headers("knowledge-other")
    created = api.post(
        "/api/v1/workspaces", headers=owner, json={"name": "Knowledge baseline"}
    )
    workspace = created.json()["id"]
    base = f"/api/v1/workspaces/{workspace}/knowledge"
    labels = [
        (
            "warehouse.md",
            "West warehouse replenishment arrived seven days late.",
            "How late was West warehouse replenishment?",
        ),
        (
            "refunds.md",
            "Refund policy permits returns within thirty days.",
            "What does the refund policy say?",
        ),
        (
            "marketing.csv",
            "campaign,conversions\nSpring campaign,110 conversions",
            "How many spring campaign conversions?",
        ),
    ]
    ids = []
    for name, paragraph, _ in labels:
        response = api.post(
            base + "/documents", headers=owner, files={"file": (name, paragraph)}
        )
        assert response.status_code == 202, response.text
        assert response.json()["state"] == "queued"
        ids.append(response.json()["id"])
    duplicate = api.post(
        base + "/documents", headers=owner, files={"file": labels[0][:2]}
    )
    assert duplicate.json()["id"] == ids[0]
    assert api.get(base + "/documents", headers=outsider).status_code == 404
    user = api.get("/api/v1/me", headers=outsider).json()["user_id"]
    assert (
        api.put(
            f"/api/v1/workspaces/{workspace}/members/{user}",
            headers=owner,
            json={"role": "viewer"},
        ).status_code
        == 200
    )
    assert api.get(base + "/documents", headers=outsider).status_code == 200
    assert (
        api.post(
            base + "/documents",
            headers=outsider,
            files={"file": ("secret.md", "denied")},
        ).status_code
        == 403
    )
    assert (
        api.post(
            base + "/ask", headers=outsider, json={"question": labels[0][2]}
        ).status_code
        == 403
    )
    assert (
        api.post(base + "/ask", headers=owner, json={"question": labels[0][2]}).json()[
            "citations"
        ]
        == []
    )
    assert (
        api.post(
            base + "/documents", headers=owner, files={"file": ("blank.txt", "   ")}
        ).status_code
        == 202
    )
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        for _ in range(4):
            assert process(db)
        assert not process(db)
    assert [
        doc["state"] for doc in api.get(base + "/documents", headers=owner).json()
    ].count("failed") == 1
    for name, _, question in labels:
        answer = api.post(base + "/ask", headers=owner, json={"question": question})
        assert answer.status_code == 200, answer.text
        assert answer.json()["citations"][0]["name"] == name
    assert (
        api.post(
            base + "/ask", headers=owner, json={"question": "What is photosynthesis?"}
        ).json()["citations"]
        == []
    )
    assert api.delete(base + "/documents/" + ids[0], headers=owner).status_code == 204
    assert (
        api.post(base + "/ask", headers=owner, json={"question": labels[0][2]}).json()[
            "citations"
        ]
        == []
    )
