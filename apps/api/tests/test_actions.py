import os
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import psycopg
import pytest
from test_enterprise import api, database, headers  # noqa: F401

from nexus import actions


@pytest.mark.usefixtures("database")
def test_controlled_execution_reconciles_committed_ticket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, operator, outsider = (
        headers(subject)
        for subject in ("action-admin", "action-operator", "action-outsider")
    )
    member = api.get("/api/v1/me", headers=operator).json()["user_id"]
    root = "/api/v1/workspaces"
    space = api.post(root, headers=admin, json={"name": "Action testing"}).json()["id"]
    base = f"{root}/{space}"
    path = base + "/actions"
    assert (
        api.put(
            f"{base}/members/{member}", headers=admin, json={"role": "operator"}
        ).status_code
        == 200
    )
    proposal = {
        "tool": "create_business_ticket",
        "arguments": {
            "title": "Review replenishment",
            "department": "inventory",
            "description": "Check delays.",
            "priority": "high",
        },
    }
    assert (
        api.post(
            path, headers=operator, json={**proposal, "tool": "send_email"}
        ).status_code
        == 422
    )
    assert api.post(path, headers=outsider, json=proposal).status_code == 404
    created = api.post(path, headers=operator, json=proposal)
    assert created.status_code == 201
    item = created.json()
    url = f"{path}/{item['id']}"
    assert api.post(url + "/execute", headers=operator).status_code == 409
    assert api.get(url + "/events", headers=outsider).status_code == 404
    approval = {"decision": "approve", "digest": item["digest"]}
    assert (
        api.post(url + "/decision", headers=operator, json=approval).status_code == 403
    )
    assert (
        api.post(
            url + "/decision", headers=admin, json={**approval, "digest": "0" * 64}
        ).status_code
        == 409
    )
    assert (
        api.post(url + "/decision", headers=admin, json=approval).json()["status"]
        == "approved"
    )
    assert api.post(url + "/decision", headers=admin, json=approval).status_code == 409

    def interrupted(
        identity: tuple[str, str], workspace: UUID, key: UUID
    ) -> UUID | None:
        assert deliver(identity, workspace, key)
        raise TimeoutError

    deliver = actions.deliver
    with monkeypatch.context() as scoped:
        scoped.setattr(actions, "deliver", interrupted)
        assert api.post(url + "/execute", headers=operator).status_code == 503
    current = api.get(url, headers=operator).json()
    assert current["status"] == "unknown_outcome"
    assert current["receipt"] is None

    # Reconciliation remains possible after approval expires, because the destination
    # already committed the bound operation while approval was valid.
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute(
            "UPDATE execution.approvals SET expires_at=now()-interval '1 second' WHERE action_id=%s",
            (UUID(item["id"]),),
        )
    with ThreadPoolExecutor(max_workers=2) as pool:
        calls = [
            pool.submit(api.post, url + "/execute", headers=operator) for _ in range(2)
        ]
        outcomes = [call.result().json() for call in calls]
    assert all(outcome["status"] == "succeeded" for outcome in outcomes)
    receipt = outcomes[0]["receipt"]
    assert outcomes[1]["receipt"] == receipt
    assert api.post(url + "/execute", headers=operator).json()["receipt"] == receipt
    events = api.get(url + "/events", headers=operator)
    assert events.status_code == 200
    assert events.text.count('"status": "succeeded"') == 1
    assert '"status": "unknown_outcome"' in events.text
    after = int(
        [line[4:] for line in events.text.splitlines() if line.startswith("id: ")][-1]
    )
    assert not api.get(url + "/events", headers=operator, params={"after": after}).text

    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        params = (UUID(space), UUID(item["id"]))
        assert db.execute(
            "SELECT id FROM business.tickets WHERE workspace_id=%s AND operation_id=%s",
            params,
        ).fetchall() == [(UUID(receipt["ticket_id"]),)]
        assert db.execute(
            "SELECT ticket_id FROM execution.receipts WHERE workspace_id=%s AND action_id=%s",
            params,
        ).fetchall() == [(UUID(receipt["ticket_id"]),)]

    second = api.post(path, headers=operator, json=proposal).json()
    other = path + "/" + second["id"]
    assert (
        api.post(
            other + "/decision",
            headers=admin,
            json={"decision": "reject", "digest": second["digest"]},
        ).json()["status"]
        == "rejected"
    )
    assert api.post(other + "/execute", headers=operator).json()["receipt"] is None

    third = api.post(path, headers=operator, json=proposal).json()
    last = path + "/" + third["id"]
    assert (
        api.post(
            last + "/decision",
            headers=admin,
            json={"decision": "approve", "digest": third["digest"]},
        ).status_code
        == 200
    )
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute(
            "UPDATE execution.approvals SET expires_at=now()-interval '1 second' WHERE action_id=%s",
            (UUID(third["id"]),),
        )
    result = api.post(last + "/execute", headers=operator).json()
    assert result["status"] == "expired"
    assert result["receipt"] is None
