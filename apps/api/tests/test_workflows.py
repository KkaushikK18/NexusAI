import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from pydantic import ValidationError
from test_enterprise import (
    api,
    database,  # noqa: F401 - pytest discovers the imported fixture
    headers,
)

from nexus.local import ROOT
from nexus.mcp_tools.contracts import Outcome
from nexus.orchestration import graph, store
from nexus.orchestration.plan import Objective, State, Step, plan


def test_plan_and_parallel_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = plan(Objective(objective="Compare sales and warehouse reports"))
    assert snapshot.mode == "parallel"
    cyclic = [
        Step(
            id="monthly_sales",
            worker="monthly_sales",
            objective="sales",
            depends_on=["report"],
        ),
        snapshot.plan[-1],
    ]
    with pytest.raises(ValidationError, match="cycle or missing"):
        State(objective="cycle", mode="parallel", plan=cyclic)
    arrived: set[str] = set()
    parallel = asyncio.Event()

    async def tool(
        identity: tuple[str, str], workspace: UUID, name: str, params: dict[str, object]
    ) -> Outcome:
        arrived.add(name)
        if len(arrived) == 2:
            parallel.set()
        await asyncio.wait_for(parallel.wait(), timeout=3)
        return Outcome(call_id=uuid4(), status="no_evidence", rows=[])

    monkeypatch.setattr(graph, "agent_call", tool)
    saved = asyncio.run(graph.advance(snapshot, ("fixture", "parallel"), uuid4()))
    assert arrived == {"monthly_sales", "search_documents"}
    assert set(saved.results) == arrived
    assert saved.replanned and "knowledge_retry" in saved.plan[-1].depends_on


@pytest.mark.usefixtures("database")
def test_resume_lease_and_checkpoint_history(tmp_path: Path) -> None:
    subject = "workflow-owner"
    owner = headers(subject)
    ws = api.post(
        "/api/v1/workspaces", headers=owner, json={"name": "Workflow fixture"}
    ).json()["id"]
    root = f"/api/v1/workspaces/{ws}"
    workspace = UUID(ws)
    base = root + "/workflows"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "demo_company/generator/seed.py"),
            ws,
            "--size",
            "tiny",
            "--output",
            str(tmp_path),
        ],
        check=True,
    )
    run = uuid4()
    body = {
        "run_id": str(run),
        "objective": "Compare sales and explain the photosynthesis of algae",
        "mode": "parallel",
    }
    created = api.post(base, headers=owner, json=body)
    assert created.status_code == 201, created.text
    path = f"{base}/{run}"
    assert api.post(base, headers=owner, json=body).json()["revision"] == 0
    assert (
        api.post(
            base, headers=owner, json={**body, "objective": "Other objective"}
        ).status_code
        == 409
    )

    other = headers("workflow-other-admin")
    member = api.get("/api/v1/me", headers=other).json()["user_id"]
    assert (
        api.put(
            f"{root}/members/{member}", headers=owner, json={"role": "administrator"}
        ).status_code
        == 200
    )
    assert api.get(path, headers=other).status_code == 404

    lease, current = store.claim(("nexus-local", subject), workspace, run, 0)
    assert lease and current["status"] == "running"
    assert (
        api.post(path + "/advance", headers=owner, json={"revision": 0}).status_code
        == 409
    )
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute(
            "UPDATE workflow.runs SET lease_until=clock_timestamp()-interval '1 second' WHERE id=%s",
            (run,),
        )
    first = api.post(path + "/advance", headers=owner, json={"revision": 0})
    assert first.status_code == 200, first.text
    checkpoint = first.json()
    assert checkpoint["revision"] == 1
    assert set(checkpoint["state"]["results"]) == {"monthly_sales", "search_documents"}
    sales = checkpoint["state"]["results"]["monthly_sales"]
    assert sales["status"] == "ok" and sales["audit_id"]
    late = store.save(
        ("nexus-local", subject),
        workspace,
        run,
        lease,
        State.model_validate(current["state"]),
        "failed",
    )
    assert late["revision"] == 1 and late["status"] == "ready"
    assert (
        api.post(path + "/advance", headers=owner, json={"revision": 0}).json()
        == checkpoint
    )

    assert api.get(path, headers=owner).json()["revision"] == 1
    second = api.post(path + "/advance", headers=owner, json={"revision": 1}).json()
    assert second["state"]["results"]["monthly_sales"] == sales
    assert second["state"]["results"]["knowledge_retry"]["status"] == "no_evidence"
    final = api.post(path + "/advance", headers=owner, json={"revision": 2}).json()
    assert final["status"] == "partial" and final["revision"] == 3
    report = final["state"]["results"]["report"]["rows"][0]
    assert report["source_steps"] == ["monthly_sales"]
    metrics = report["sales_comparison"]
    assert (
        metrics["change_cents"]
        == metrics["latest_gross_cents"] - metrics["previous_gross_cents"]
    )
    assert [
        item["revision"]
        for item in api.get(path + "/checkpoints", headers=owner).json()
    ] == [0, 1, 2, 3]
    audit = api.get(root + "/tools/audit", headers=owner).json()
    assert sum(row["tool"] == "monthly_sales" for row in audit) == 1

    other_run = uuid4()
    assert (
        api.post(
            base, headers=owner, json={**body, "run_id": str(other_run)}
        ).status_code
        == 201
    )
    cancel_path = f"{base}/{other_run}"
    assert (
        api.post(cancel_path + "/cancel", headers=owner).json()["status"] == "cancelled"
    )
    assert (
        api.post(cancel_path + "/advance", headers=owner, json={"revision": 1}).json()[
            "status"
        ]
        == "cancelled"
    )
