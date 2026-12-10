import asyncio
import json
import os
import subprocess
import sys
from collections.abc import AsyncGenerator
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from test_enterprise import (
    api,
    database,  # noqa: F401 - pytest discovers the imported fixture
    headers,
)

from nexus.agents.loop import Objective, investigate
from nexus.agents.tools import available, execute
from nexus.knowledge.worker import process
from nexus.llm.contracts import Generation, Model, Prompt, Usage
from nexus.llm.providers import MockProvider, configured
from nexus.local import ROOT


def frames(response: str) -> list[dict[str, object]]:
    return [
        json.loads(line[6:])
        for line in response.splitlines()
        if line.startswith("data: ")
    ]


@pytest.mark.usefixtures("database")
def test_agent_evaluation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    subject = "agent-evaluation"
    user = headers(subject)
    space = UUID(
        api.post(
            "/api/v1/workspaces", headers=user, json={"name": "Agent fixture"}
        ).json()["id"]
    )
    root = f"/api/v1/workspaces/{space}"
    url = root + "/agents/investigate"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "demo_company/generator/seed.py"),
            str(space),
            "--size",
            "tiny",
            "--output",
            str(tmp_path),
        ],
        check=True,
    )
    assert (
        api.post(
            root + "/knowledge/documents",
            headers=user,
            files={
                "file": (
                    "warehouse.txt",
                    "The West warehouse received replenishment seven days late. Sales declined in April.",
                )
            },
        ).status_code
        == 202
    )
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        assert process(db)
    body = {"objective": "Compare sales and West warehouse replenishment"}
    assert api.post(url, headers=headers("outsider"), json=body).status_code == 404
    report = frames(api.post(url, headers=user, json=body).text)
    assert [e["tool"] for e in report[:-1]] == ["monthly_sales", "search_documents"]
    assert report[-1]["status"] == "completed"
    assert len(report[-1]["sources"]) == 2  # type: ignore[arg-type]
    assert (
        frames(api.post(url, headers=user, json={**body, "token_budget": 500}).text)[
            -1
        ]["reason"]
        == "token_budget"
    )
    assert (
        frames(api.post(url, headers=user, json={**body, "max_turns": 1}).text)[-1][
            "reason"
        ]
        != "finished"
    )

    account = api.get("/api/v1/me", headers=headers("reader")).json()["user_id"]
    assert (
        api.put(
            root + f"/members/{account}", headers=user, json={"role": "viewer"}
        ).status_code
        == 200
    )
    assert api.post(url, headers=headers("reader"), json=body).status_code == 403
    identity = ("nexus-local", subject)
    assert (
        execute(("nexus-local", "reader"), space, "monthly_sales", '{"months":2}')[0]
        == "denied"
    )
    assert (
        execute(identity, space, "monthly_sales", '{"months":13}')[0]
        == "invalid_arguments"
    )

    assert (
        api.post(
            root + "/memory",
            headers=user,
            json={"kind": "conversation", "note": "sales background marker"},
        ).status_code
        == 201
    )
    sent_memory: list[bool] = []

    class RecallProbe(MockProvider):
        async def stream(
            self, request: Generation, prompt: Prompt
        ) -> AsyncGenerator[str | Usage]:
            sent_memory.append("sales background marker" in request.objective)
            async for chunk in super().stream(request, prompt):
                yield chunk

    from nexus.main import app as nexus

    nexus.dependency_overrides[configured] = RecallProbe
    try:
        assert (
            frames(api.post(url, headers=user, json={**body, "use_memory": True}).text)[
                -1
            ]["status"]
            == "completed"
        )
        assert sent_memory and all(sent_memory)
        sent_memory.clear()
        assert (
            frames(api.post(url, headers=user, json=body).text)[-1]["status"]
            == "completed"
        )
        assert sent_memory and not any(sent_memory)
    finally:
        nexus.dependency_overrides.pop(configured)

    class Scripted(MockProvider):
        async def stream(
            self, request: Generation, prompt: Prompt
        ) -> AsyncGenerator[str | Usage]:
            observations = json.loads(request.objective)["observations"]
            event: dict[str, object] = {
                "action": "call",
                "tool": "unlisted",
                "query": "",
                "months": 0,
                "answer": "",
                "sources": [],
            }
            if observations:
                event.update(action="finish", answer="Unsupported claim", sources=[1])
            yield json.dumps(event)
            yield Usage(10, 10, "mock_bytes")

    nexus.dependency_overrides[configured] = Scripted
    try:
        denied = frames(api.post(url, headers=user, json=body).text)
        assert denied[0]["status"] == "denied"
        assert denied[-1]["reason"] == "insufficient_evidence"
    finally:
        nexus.dependency_overrides.pop(configured)

    class Priced(MockProvider):
        model = Model("mock", "priced-fixture", Decimal(1), Decimal(1))

    nexus.dependency_overrides[configured] = Priced
    try:
        assert (
            frames(api.post(url, headers=user, json={**body, "usd_budget": "0"}).text)[
                -1
            ]["reason"]
            == "cost_budget"
        )
    finally:
        nexus.dependency_overrides.pop(configured)

    async def cancel() -> None:
        tools = available(identity, space)
        events = investigate(
            identity, space, Objective.model_validate(body), MockProvider(), tools
        )
        assert (await anext(events))["tool"] == "monthly_sales"
        await events.aclose()

    before = api.get(root + "/llm/usage", headers=user).json()["attempts"]
    asyncio.run(cancel())
    assert api.get(root + "/llm/usage", headers=user).json()["attempts"] == before + 1
