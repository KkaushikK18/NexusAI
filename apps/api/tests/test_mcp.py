import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from test_enterprise import (
    api,
    database,  # noqa: F401 - pytest discovers the imported fixture
    headers,
)

from nexus.knowledge.worker import process
from nexus.local import ROOT


@pytest.mark.usefixtures("database")
def test_mcp_workspace_policy_and_audit(tmp_path: Path) -> None:
    admin = headers("mcp-admin")
    viewer = headers("mcp-viewer")
    outsider = headers("mcp-outsider")
    space = api.post(
        "/api/v1/workspaces", headers=admin, json={"name": "Tool fixture"}
    ).json()["id"]
    root = f"/api/v1/workspaces/{space}"
    tools = root + "/tools"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "demo_company/generator/seed.py"),
            space,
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
            headers=admin,
            files={
                "file": (
                    "warehouse.txt",
                    "West warehouse replenishment arrived seven days late.",
                )
            },
        ).status_code
        == 202
    )
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        assert process(db)
    account = api.get("/api/v1/me", headers=viewer).json()["user_id"]
    member = root + f"/members/{account}"
    assert api.put(member, headers=admin, json={"role": "viewer"}).status_code == 200

    listing = api.get(tools, headers=admin)
    assert listing.status_code == 200, listing.text
    catalog = {tool["server"]: tool for tool in listing.json()}
    assert set(catalog) == {"database", "knowledge", "business"}
    assert all(
        tool["input_schema"] and tool["output_schema"] and tool["read_only"]
        for tool in catalog.values()
    )
    assert [tool["server"] for tool in api.get(tools, headers=viewer).json()] == [
        "knowledge"
    ]
    assert api.get(tools, headers=outsider).status_code == 404
    assert api.get(tools + "/audit", headers=viewer).status_code == 403

    def call(path: str, auth: dict[str, str], **arguments: object) -> dict[str, object]:
        response = api.post(tools + path, headers=auth, json={"arguments": arguments})
        assert response.status_code == 200, response.text
        result: dict[str, object] = response.json()
        return result

    calls = [
        call("/database/monthly_sales", admin, months=2),
        call(
            "/knowledge/search_documents", viewer, query="West warehouse replenishment"
        ),
        call("/business/inventory_summary", admin),
        call("/database/monthly_sales", viewer, months=2),
        call("/database/monthly_sales", admin, months="2"),
        call("/business/monthly_sales", admin, months=2),
        call("/database/unlisted", admin),
    ]
    assert [result["status"] for result in calls] == [
        "ok",
        "ok",
        "ok",
        "denied",
        "invalid_arguments",
        "denied",
        "denied",
    ]
    assert (
        api.post(
            tools + "/database/monthly_sales", headers=outsider, json={}
        ).status_code
        == 404
    )
    assert api.delete(member, headers=admin).status_code == 204
    assert (
        api.post(
            tools + "/knowledge/search_documents",
            headers=viewer,
            json={"arguments": {"query": "West"}},
        ).status_code
        == 404
    )

    audits = {row["id"]: row for row in api.get(tools + "/audit", headers=admin).json()}
    assert set(audits) == {result["call_id"] for result in calls}
    assert all(
        audits[result["call_id"]]["status"] == result["status"] for result in calls
    )
    assert all(audits[result["call_id"]]["finished_at"] for result in calls)
    assert audits[calls[-1]["call_id"]]["tool"] == "unregistered"
    assert audits[calls[1]["call_id"]]["actor_id"] == account
    assert "arguments" not in audits[calls[1]["call_id"]]
    assert (
        api.get(f"/api/v1/workspaces/{uuid4()}/tools/audit", headers=admin).status_code
        == 404
    )
