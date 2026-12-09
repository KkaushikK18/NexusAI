import os

import psycopg
import pytest
from test_enterprise import api, database, headers  # noqa: F401

from nexus.knowledge.worker import process


@pytest.mark.usefixtures("database")
def test_saved_research_with_conflicting_sources() -> None:
    owner = headers("research-owner")
    other = headers("research-other")
    spaces = "/api/v1/workspaces"
    space = api.post(spaces, headers=owner, json={"name": "Research"}).json()["id"]
    base = f"{spaces}/{space}"
    for i, amount in enumerate(("85.12", "95.12")):
        response = api.post(
            base + "/knowledge/documents",
            headers=owner,
            files={
                "file": (f"statement-{i}.txt", f"2025-04 gross sales were ${amount}.")
            },
        )
        assert response.status_code == 202
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        assert process(db)
        assert process(db)
    route = base + "/research"
    created = api.post(
        route, headers=owner, json={"objective": "Verify monthly gross sales"}
    )
    assert created.status_code == 201
    report = created.json()
    conflicts = [c for c in report["claims"] if c["status"] == "contradicted"]
    assert len(conflicts) == 1
    assert set(conflicts[0]["citations"]) == {e["id"] for e in report["evidence"]}
    assert len(report["questions"]) in (2, 3)
    saved = route + "/" + report["id"]
    assert api.get(saved, headers=owner).json() == report
    assert api.get(route, headers=other).status_code == 404
    assert api.get(saved, headers=other).status_code == 404
    for fmt in ("pdf", "json", "csv", "md"):
        exported = api.get(f"{saved}/export/{fmt}", headers=owner)
        assert exported.status_code == 200
        assert exported.content
        assert api.get(f"{saved}/export/{fmt}", headers=other).status_code == 404
