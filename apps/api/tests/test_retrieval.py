import json
import math
import os
from statistics import median
from time import perf_counter
from uuid import UUID

import psycopg
import pytest
from test_enterprise import (
    api,
    database,  # noqa: F401 - pytest discovers the imported fixture
    headers,
)

from nexus.knowledge.retrieval import VARIANTS, search
from nexus.knowledge.worker import process
from nexus.llm.ledger import transaction
from nexus.local import ROOT


@pytest.mark.usefixtures("database")
def test_retrieval_experiment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    fixture = json.loads((ROOT / "evaluation/datasets/retrieval_v1.json").read_text())
    auth = headers("retrieval-benchmark")
    space = UUID(
        api.post(
            "/api/v1/workspaces", headers=auth, json={"name": "Retrieval benchmark"}
        ).json()["id"]
    )
    base = f"/api/v1/workspaces/{space}/knowledge"
    ids = {}
    for name, body in fixture["documents"].items():
        created = api.post(
            base + "/documents", headers=auth, files={"file": (name, body)}
        )
        assert created.status_code == 202
        ids[name] = UUID(created.json()["id"])
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        for _ in ids:
            assert process(connection)
    with transaction(("nexus-local", "retrieval-benchmark")) as db:
        for variant in VARIANTS:
            # Warm the optional local model before the timed queries.
            search(db, space, fixture["cases"][0][0], variant)
            recall = []
            precision = []
            rr = []
            ndcg = []
            ms = []
            negative = 0
            methods = set()
            for question, expected in fixture["cases"]:
                before = perf_counter()
                hits, method, _ = search(db, space, question, variant)
                if method != "none":
                    methods.add(method)
                ms.append((perf_counter() - before) * 1000)
                seen = set()
                matches = []
                for hit in hits:
                    matches.append(int(hit.name in expected and hit.name not in seen))
                    seen.add(hit.name)
                if not expected:
                    negative += int(not hits)
                    continue
                recall.append(sum(matches) / len(expected))
                precision.append(sum(matches) / 4)
                rr.append(next((1 / i for i, v in enumerate(matches, 1) if v), 0.0))
                ndcg.append(
                    sum(v / math.log2(i + 1) for i, v in enumerate(matches, 1))
                    / sum(1 / math.log2(i + 1) for i in range(1, len(expected) + 1))
                )
            print(
                variant,
                ",".join(sorted(methods)) or "none",
                *(
                    round(sum(values) / len(values), 3)
                    for values in (recall, precision, rr, ndcg)
                ),
                negative,
                round(median(ms), 2),
            )
        filtered, _, _ = search(
            db, space, "refund policy after delivery", "hybrid", ids["refund-eu.md"]
        )
        assert filtered and all(
            hit.document_id == ids["refund-eu.md"] for hit in filtered
        )
        repaired, _, ran = search(
            db,
            space,
            "inventory replenishment warehouse extraneous foobar",
            "corrective",
        )
        assert repaired and repaired[0].name == "inventory.md"
        long_query = "administrators access quartz basalt comet cometary granite sycamore violin chess poetry pasture tundra broccoli marble"
        corrected, _, ran = search(db, space, long_query, "corrective")
        assert ran and corrected[0].name == "security.md"
        _, _, ran = search(db, space, "photosynthesis in algae", "corrective")
        assert ran
        assert not search(db, UUID(int=0), "refund", "hybrid")[0]
