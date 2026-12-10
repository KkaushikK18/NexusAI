import os
from uuid import UUID

import psycopg
import pytest
from test_enterprise import api, database, headers  # noqa: F401

from nexus.context import Item, Strategy, select, units


def test_context_strategies() -> None:
    items = [
        Item(id=str(i), kind="episodic", text="Warehouse inventory " + "stock " * 40)
        for i in range(5)
    ]
    items.append(
        Item(id="fact", kind="semantic", text="April gross sales were 4116486 cents.")
    )
    strategies: tuple[Strategy, ...] = (
        "full",
        "recent",
        "summary",
        "retrieval",
        "hybrid",
    )
    results = {s: select(items, "April gross sales", 360, s) for s in strategies}
    assert all(units(r) <= 360 for r in results.values())
    assert all(
        r[0]["id"] == "fact" for s, r in results.items() if s in ("retrieval", "hybrid")
    )
    assert "4116486" in results["hybrid"][0]["text"]
    assert all(i["id"] != "fact" for i in results["recent"])
    assert len(select([items[-1], items[-1]], "April gross sales", 360)) == 1


@pytest.mark.usefixtures("database")
def test_memory_permissions_and_lifecycle() -> None:
    admin, analyst, outsider = (
        headers(subject)
        for subject in ("memory-admin", "memory-analyst", "memory-outside")
    )
    spaces = "/api/v1/workspaces"
    member = api.get("/api/v1/me", headers=analyst).json()["user_id"]
    workspace = api.post(spaces, headers=admin, json={"name": "Memory test"}).json()[
        "id"
    ]
    other = api.post(spaces, headers=admin, json={"name": "Other workspace"}).json()[
        "id"
    ]
    root = f"{spaces}/{workspace}"
    path = root + "/memory"
    assert (
        api.put(
            f"{root}/members/{member}", headers=admin, json={"role": "analyst"}
        ).status_code
        == 200
    )
    note = {"kind": "conversation", "note": "April sales context " + "sales " * 80}
    saved = api.post(path, headers=admin, json=note)
    assert saved.status_code == 201
    entry = saved.json()["id"]
    template = {"kind": "procedural", "template": "compare-sales", "shared": True}
    assert api.post(path, headers=analyst, json=template).status_code == 403
    shared = api.post(path, headers=admin, json=template).json()["id"]
    selection = {"objective": "April sales", "budget": 650}
    for actor, expected in ((admin, {entry, shared}), (analyst, {shared})):
        result = api.post(path + "/recall", headers=actor, json=selection).json()
        assert {i["id"] for i in result["items"]} == expected
        assert result["estimated_tokens"] == units(result["items"]) <= 650
    assert api.get(path, headers=outsider).status_code == 404
    assert api.get(f"{spaces}/{other}/memory", headers=admin).json() == []
    assert api.delete(f"{path}/{shared}", headers=analyst).status_code == 404
    assert api.put(f"{path}/{entry}", headers=analyst, json=note).status_code == 404
    replacement = api.put(f"{path}/{entry}", headers=admin, json=note)
    assert replacement.status_code == 200
    changed = replacement.json()["id"]
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute(
            "UPDATE memory.entries SET expires_at=now()-interval '1 day' WHERE id=%s",
            (UUID(changed),),
        )
    result = api.post(path + "/recall", headers=admin, json=selection).json()
    assert {i["id"] for i in result["items"]} == {shared}
    assert api.post(f"{path}/{shared}/invalidate", headers=admin).status_code == 204
    assert (
        api.post(path + "/recall", headers=admin, json=selection).json()["items"] == []
    )
    assert api.delete(f"{path}/{entry}", headers=admin).status_code == 204
