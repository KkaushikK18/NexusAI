import asyncio

import pytest
from fastapi.testclient import TestClient

from nexus.main import app
from nexus.probes import available, dependencies

client = TestClient(app)


def test_health() -> None:
    first = client.get("/health")
    assert first.json() == {"status": "alive"}
    assert (
        first.headers["x-request-id"] != client.get("/health").headers["x-request-id"]
    )


@pytest.mark.parametrize(
    "db,cache,code",
    [(True, True, 200), (False, True, 503), (True, False, 503), (False, False, 503)],
)
def test_readiness(db: bool, cache: bool, code: int) -> None:
    checks = {"postgres": db, "redis": cache}
    app.dependency_overrides[dependencies] = lambda: checks
    try:
        result = client.get("/ready")
        assert result.status_code == code
        assert result.json()["checks"] == checks
    finally:
        app.dependency_overrides.clear()


def test_failed_probe() -> None:
    async def broken() -> None:
        raise ConnectionError("private connection details")

    assert asyncio.run(available(broken)) is False
