import os
from uuid import UUID

import psycopg
import pytest
from test_enterprise import api, database, headers  # noqa: F401

from nexus.agents.tools import execute
from nexus.knowledge.worker import process
from nexus.security import JSON_BYTES, check_deployment


def test_request_limits_and_redacted_errors() -> None:
    path = "/api/v1/workspaces"
    response = api.post(path, content=b" " * (JSON_BYTES + 1))
    assert response.status_code == 413
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-request-id" in response.headers
    # A streamed request can have no declared length.
    streamed = api.post(path, content=(b" " * (JSON_BYTES // 2) for _ in range(3)))
    assert streamed.status_code == 413
    assert (
        api.post(path, content=b"{}", headers={"Content-Encoding": "gzip"}).status_code
        == 415
    )
    marker = "SYNTHETIC_VALIDATION_MARKER"
    response = api.post(
        path,
        content='{"name":' + marker + "}",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert marker not in response.text


def test_production_requires_oidc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_DEPLOYMENT", "production")
    monkeypatch.setenv("NEXUS_AUTH_MODE", "local")
    with pytest.raises(RuntimeError, match="Production requires explicit OIDC"):
        check_deployment()
    monkeypatch.setenv("NEXUS_AUTH_MODE", "oidc")
    monkeypatch.setenv("OIDC_ISSUER", "https://login.example.test")
    monkeypatch.setenv("OIDC_JWKS_URL", "https://login.example.test/keys")
    monkeypatch.setenv("OIDC_AUDIENCE", "nexus")
    for key in ("NEXUS_RUNTIME_URL", "NEXUS_ANALYTICS_URL", "REDIS_URL"):
        monkeypatch.setenv(key, "supplied-by-deployment")
    check_deployment()


@pytest.mark.usefixtures("database")
def test_worker_and_index_isolation() -> None:
    root = "/api/v1/workspaces"
    owner, other, viewer = (
        headers(s) for s in ("security-owner", "security-other", "security-viewer")
    )
    first = api.post(root, headers=owner, json={"name": "First"}).json()["id"]
    second = api.post(root, headers=other, json={"name": "Second"}).json()["id"]
    viewer_id = api.get("/api/v1/me", headers=viewer).json()["user_id"]
    assert (
        api.put(
            f"{root}/{first}/members/{viewer_id}",
            headers=owner,
            json={"role": "viewer"},
        ).status_code
        == 200
    )
    base = f"{root}/{first}/knowledge"
    second_base = f"{root}/{second}/knowledge"
    document = api.post(
        base + "/documents",
        headers=owner,
        files={"file": ("notes.txt", "Cobalt billing handbook reference 2754.")},
    )
    assert document.status_code == 202
    doc = document.json()["id"]
    assert (
        api.post(
            second_base + "/documents",
            headers=other,
            files={"file": ("notes.txt", "Cobalt vendor handbook reference 7318.")},
        ).status_code
        == 202
    )
    with psycopg.connect(os.environ["NEXUS_WORKER_URL"], autocommit=True) as conn:
        assert process(conn)
        assert process(conn)
        assert not process(conn)
        assert conn.execute("SELECT id FROM knowledge.documents").fetchall() == []
        grants = conn.execute("""
            SELECT has_schema_privilege(current_user,'identity','USAGE'),
                   has_schema_privilege(current_user,'commerce','USAGE'),
                   has_schema_privilege(current_user,'execution','USAGE')
        """).fetchone()
        assert grants == (False, False, False)
    body = {"question": "Cobalt handbook", "variant": "hybrid"}
    for token, url, expected in (
        (owner, base, "2754"),
        (other, second_base, "7318"),
        (viewer, base, "2754"),
    ):
        result = api.post(url + "/search", headers=token, json=body)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "private, no-store"
        assert expected in result.text
        assert ("7318" if expected == "2754" else "2754") not in result.text
    assert api.post(base + "/search", headers=other, json=body).status_code == 404
    assert api.delete(f"{base}/documents/{doc}", headers=viewer).status_code == 403
    assert api.get(f"{root}/{first}/memory", headers=viewer).status_code == 403

    assert execute(
        ("nexus-local", "security-viewer"),
        UUID(first),
        "search_documents",
        '{"query":"Cobalt handbook"}',
        agent=True,
    ) == ("denied", [])
    assert (
        execute(
            ("nexus-local", "security-viewer"),
            UUID(first),
            "search_documents",
            '{"query":"Cobalt handbook"}',
        )[0]
        == "ok"
    )


@pytest.mark.usefixtures("database")
def test_workspace_queue_bound() -> None:
    owner = headers("queue-owner")
    root = "/api/v1/workspaces"
    workspace = api.post(root, headers=owner, json={"name": "Bounded queue"}).json()[
        "id"
    ]
    path = f"{root}/{workspace}/knowledge/documents"
    for number in range(20):
        assert (
            api.post(
                path,
                headers=owner,
                files={"file": ("note.txt", f"Queued document {number}")},
            ).status_code
            == 202
        )
    retry = api.post(
        path, headers=owner, files={"file": ("note.txt", "Queued document 0")}
    )
    assert retry.status_code == 202
    rejected = api.post(
        path, headers=owner, files={"file": ("note.txt", "One more document")}
    )
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "5"
    assert len(api.get(path, headers=owner).json()) == 20
