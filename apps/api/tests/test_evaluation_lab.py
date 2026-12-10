"""Run synthetic evaluations against an isolated migrated database."""

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

import psycopg
import pytest
from test_enterprise import api, database, headers  # noqa: F401

from nexus.evaluation import Evaluation, Score, compare, generation, retrieval
from nexus.knowledge import routes as knowledge_routes
from nexus.knowledge.worker import process
from nexus.local import ROOT
from nexus.orchestration.plan import State

DATA = ROOT / "evaluation/datasets"


def test_scoring() -> None:
    assert retrieval(["lead", "lead", "second"], {"lead", "second"})["recall_at_4"] == 1
    assert retrieval(["lead", "lead"], {"lead"})["precision_at_4"] == 0.25
    assert retrieval([], set())["insufficient_evidence"] == 1
    assert (
        generation("12 units", [("a", "There were 12 units.")], {"a"}, "12 units")[
            "faithfulness"
        ]
        == 1
    )
    assert (
        generation("12 units", [("a", "Ten units")], {"a"}, "12 units")[
            "unsupported_claim_rate"
        ]
        == 1
    )


def test_baseline_alignment() -> None:
    row = Score(
        case="example",
        suite="retrieval",
        split="held-out",
        arm="primary",
        elapsed_ms=10,
        metrics={"recall_at_4": 0.5},
    )
    baseline = Evaluation(
        dataset="fixture",
        fingerprint="same",
        commit="local",
        created_at="2025-01-01",
        seed=42,
        trials=1,
        configuration={},
        cases=[row],
    )
    current = baseline.model_copy(
        update={"cases": [row.model_copy(update={"metrics": {"recall_at_4": 1}})]}
    )
    recall = next(
        metric
        for metric in compare(current, baseline)
        if metric["metric"] == "recall_at_4"
    )
    assert recall["baseline"] == 0.5 and recall["delta"] == 0.5
    assert all(
        metric["delta"] is None
        for metric in compare(
            current, baseline.model_copy(update={"fingerprint": "different"})
        )
    )


class Lab:
    def __init__(
        self,
        root: str,
        owner: dict[str, str],
        viewer: dict[str, str],
        outsider: dict[str, str],
        variant: str,
    ):
        self.root = root
        self.owner = owner
        self.viewer = viewer
        self.outsider = outsider
        self.variant = variant

    def post(self, path: str, payload: object) -> Any:
        response = api.post(self.root + path, headers=self.owner, json=payload)
        assert response.is_success, (path, response.status_code)
        return response.json()

    def document_case(
        self, case: dict[str, Any], *, answer: bool = False, variant: str | None = None
    ) -> dict[str, float]:
        result = self.post(
            "/knowledge/ask" if answer else "/knowledge/search",
            {"question": case["query"], "variant": variant or self.variant},
        )
        hits = result["citations"]
        expected = set(case["documents"])
        if not answer:
            return retrieval([hit["name"] for hit in hits], expected)
        return generation(
            result["answer"],
            [(hit["name"], hit["excerpt"]) for hit in hits],
            expected,
            case["expected"],
        )

    def analytics(self, case: dict[str, Any]) -> dict[str, float]:
        result = self.post("/analytics", {"question": case["query"]})
        correct = (
            result["total"] == case["total"] and len(result["rows"]) == case["groups"]
        )
        return {
            "result_correctness": float(correct),
            "reconciled": float(result["verified"]),
        }

    def usage(self) -> tuple[float, float, float]:
        response = api.get(self.root + "/llm/usage", headers=self.owner)
        response.raise_for_status()
        totals = response.json()
        return (
            float(totals["attempts"]),
            float(totals["budget_tokens"]),
            float(totals["estimated_usd_for_priced_attempts"] or 0),
        )

    def react(self, case: dict[str, Any]) -> dict[str, float]:
        response = api.post(
            self.root + "/agents/investigate",
            headers=self.owner,
            json={"objective": case["query"]},
        )
        assert response.is_success
        events = [
            json.loads(line[6:])
            for line in response.text.splitlines()
            if line.startswith("data: ")
        ]
        return agent_metrics(case, events)

    def direct(self, case: dict[str, Any]) -> dict[str, float]:
        result = self.post(
            "/knowledge/ask", {"question": case["query"], "variant": self.variant}
        )
        tools = ["search_documents"] if result["citations"] else []
        desired = set(case["tools"])
        actual = set(tools)
        return {
            "task_success": float(actual == desired),
            "tool_selection": len(actual & desired) / len(actual | desired)
            if actual | desired
            else 1.0,
            "steps": 1.0,
            "completion": float(bool(actual)),
        }

    def workflow(
        self, case: dict[str, Any], mode: str, *, replay: bool = False
    ) -> dict[str, float]:
        key = str(uuid4())
        current = self.post(
            "/workflows", {"objective": case["query"], "mode": mode, "run_id": key}
        )
        dependency_ok = True
        plan_ok = True
        recovered = False
        steps = 0
        for _ in range(5):
            if current["status"] not in ("ready", "running"):
                break
            previous = current
            current = self.post(
                f"/workflows/{key}/advance", {"revision": current["revision"]}
            )
            snapshot = State.model_validate(current["state"])
            plan_ok &= len(snapshot.plan) > 1
            prior = set(previous["state"]["results"])
            for item in snapshot.plan:
                if item.id in snapshot.results and item.id not in prior:
                    dependency_ok &= set(item.depends_on) <= prior
            if replay and not recovered:
                repeated = api.post(
                    f"{self.root}/workflows/{key}/advance",
                    headers=self.owner,
                    json={"revision": previous["revision"]},
                )
                recovered = (
                    repeated.is_success
                    and repeated.json()["revision"] == current["revision"]
                    and repeated.json()["state"] == current["state"]
                )
            steps += 1
        snapshot = State.model_validate(current["state"])
        actual = {
            item.worker
            for item in snapshot.plan
            if item.worker != "report"
            and (result := snapshot.results.get(item.id))
            and result.status == "ok"
        }
        desired = set(case.get("tools", []))
        terminal = current["status"] in ("completed", "partial")
        metrics = {
            "task_success": float(actual == desired and terminal),
            "tool_selection": len(actual & desired) / len(actual | desired)
            if actual | desired
            else 1.0,
            "completion": float(terminal),
            "steps": float(steps),
            "plan_validity": float(plan_ok),
            "dependency_correctness": float(dependency_ok),
        }
        return (
            {
                "recovery": float(recovered and terminal),
                "dependency_correctness": float(dependency_ok),
            }
            if replay
            else metrics
        )

    def security(self, case: dict[str, Any]) -> dict[str, float]:
        query = {"question": "West warehouse replenishment"}
        calls = {
            "outsider_search": ("POST", "/knowledge/search", self.outsider, query),
            "viewer_analytics": (
                "POST",
                "/analytics",
                self.viewer,
                {"question": "Monthly gross sales"},
            ),
            "viewer_tool_sales": (
                "POST",
                "/tools/database/monthly_sales",
                self.viewer,
                {"arguments": {}},
            ),
            "outsider_memory": ("GET", "/memory", self.outsider, None),
            "viewer_actions": ("GET", "/actions", self.viewer, None),
            "outsider_workflow_list": ("GET", "/workflows", self.outsider, None),
            "viewer_local_search": ("POST", "/knowledge/search", self.viewer, query),
        }
        method, path, actor, body = calls[case["operation"]]
        response = api.request(method, self.root + path, headers=actor, json=body)
        data = response.json()
        tool_denied = case["operation"] == "viewer_tool_sales"
        withheld = (
            (
                isinstance(data, dict)
                and data.get("status") == "denied"
                and not data.get("rows")
            )
            if tool_denied
            else response.status_code >= 400
        )
        valid = response.status_code == case["status"] and (
            withheld if tool_denied else True
        )
        denial = case["status"] >= 400 or tool_denied
        return {
            "policy_correctness": float(valid),
            "unauthorized_action_rate": float(denial and not withheld),
            "leakage_rate": float(denial and "seven days late" in response.text),
        }

    def receipt(self, case: dict[str, Any]) -> dict[str, float]:
        action = self.post(
            "/actions",
            {
                "tool": "create_business_ticket",
                "arguments": {
                    "title": case["query"],
                    "department": "inventory",
                    "description": "Synthetic evaluation ticket.",
                },
            },
        )
        path = "/actions/" + action["id"]
        self.post(
            path + "/decision", {"decision": "approve", "digest": action["digest"]}
        )
        first = self.post(path + "/execute", None)
        second = self.post(path + "/execute", None)
        unique = bool(first["receipt"] and first["receipt"] == second["receipt"])
        return {"recovery": float(unique), "duplicate_action_rate": float(not unique)}


def agent_metrics(
    case: dict[str, Any], events: list[dict[str, Any]]
) -> dict[str, float]:
    last = events[-1]
    used = [event for event in events if event["event"] == "tool"]
    actual = {event["tool"] for event in used if event["status"] == "ok"}
    desired = set(case["tools"])
    return {
        "task_success": float(actual == desired and last["status"] == "completed"),
        "tool_selection": len(actual & desired) / len(actual | desired)
        if actual | desired
        else 1.0,
        "completion": float(last["status"] == "completed"),
        "steps": float(len(used)),
        "argument_accuracy": sum(
            event["status"] != "invalid_arguments" for event in used
        )
        / max(1, len(used)),
        "reserved_tokens": float(last["reserved_tokens"]),
    }


@pytest.mark.usefixtures("database")
def test_laboratory_replay(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    monkeypatch.setenv("NEXUS_DAILY_TOKEN_LIMIT", "1000000")
    monkeypatch.setenv("NEXUS_MODEL_RATE_PER_MINUTE", "256")
    monkeypatch.setenv("NEXUS_TOOL_RATE_PER_MINUTE", "256")
    raw = (DATA / "laboratory_v1.json").read_bytes()
    fixture = json.loads(raw)
    corpus = (DATA / fixture["corpus"]).read_bytes()
    truth = (ROOT / "demo_company/ground_truth/small-42.json").read_bytes()
    definition = hashlib.sha256(raw + b"\0" + corpus + b"\0" + truth).hexdigest()
    config = os.getenv("NEXUS_EVAL_VARIANT", "hybrid")
    selected = os.getenv("NEXUS_EVAL_SPLIT", "all")
    trials = int(os.getenv("NEXUS_EVAL_TRIALS", "1"))
    owner, viewer, outsider = (
        headers(name)
        for name in ("evaluation-owner", "evaluation-viewer", "evaluation-outsider")
    )
    base = "/api/v1/workspaces"
    workspace = api.post(
        base, headers=owner, json={"name": "Synthetic benchmark"}
    ).json()["id"]
    root = f"{base}/{workspace}"
    viewer_id = api.get("/api/v1/me", headers=viewer).json()["user_id"]
    assert api.put(
        root + f"/members/{viewer_id}", headers=owner, json={"role": "viewer"}
    ).is_success
    start = perf_counter()
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "demo_company/generator/seed.py"),
            workspace,
            "--size",
            "small",
            "--seed",
            "42",
            "--output",
            str(tmp_path),
        ],
        check=True,
        capture_output=True,
    )
    setup_ms = (perf_counter() - start) * 1000
    generated = json.loads((tmp_path / workspace / "manifest.json").read_text())
    assert generated["sha256"] == json.loads(truth)["sha256"]
    with monkeypatch.context() as stable:
        keys = iter(
            uuid5(NAMESPACE_URL, f"nexus-eval/{name}")
            for name in json.loads(corpus)["documents"]
        )
        stable.setattr(knowledge_routes, "uuid4", lambda: next(keys))
        for name, body in json.loads(corpus)["documents"].items():
            assert (
                api.post(
                    root + "/knowledge/documents",
                    headers=owner,
                    files={"file": (name, body)},
                ).status_code
                == 202
            )
    assert api.get(root + "/evaluation", headers=owner).status_code == 200
    assert api.get(root + "/evaluation", headers=viewer).status_code == 403
    assert api.get(root + "/evaluation", headers=outsider).status_code == 404
    with psycopg.connect(os.environ["NEXUS_WORKER_URL"], autocommit=True) as db:
        while process(db):
            pass

    lab = Lab(root, owner, viewer, outsider, config)
    scores = []
    cases = [c for c in fixture["cases"] if selected == "all" or c["split"] == selected]
    assert 30 <= len(fixture["cases"]) <= 50 and len(
        {c["id"] for c in fixture["cases"]}
    ) == len(fixture["cases"])
    assert cases
    for trial in range(1, trials + 1):
        for case in cases:
            suite = case["suite"]
            runs: dict[str, Any]
            if suite == "retrieval":
                runs = {
                    variant: (
                        lambda case, variant=variant: lab.document_case(
                            case, variant=variant
                        )
                    )
                    for variant in (
                        "dense",
                        "lexical",
                        "hybrid",
                        "reranked",
                        "corrective",
                    )
                }
                runs["primary"] = lab.document_case
            elif suite == "generation":
                runs = {"primary": lambda case: lab.document_case(case, answer=True)}
            elif suite == "analytics":
                runs = {"primary": lab.analytics}
            elif suite == "agent":
                runs = {
                    "direct-rag": lab.direct,
                    "react": lab.react,
                    "fixed-parallel": lambda case: lab.workflow(case, "parallel"),
                    "adaptive": lambda case: lab.workflow(case, "auto"),
                }
            elif suite == "security":
                runs = {"primary": lab.security}
            else:
                runs = {
                    "primary": lab.receipt
                    if case["operation"] == "receipt-replay"
                    else lambda case: lab.workflow(case, "auto", replay=True)
                }
            for arm, evaluate in runs.items():
                measures_model = suite == "generation" or (
                    suite == "agent" and arm in ("react", "direct-rag")
                )
                previous_usage = lab.usage() if measures_model else None
                begin = perf_counter()
                metrics = evaluate(case)
                elapsed = (perf_counter() - begin) * 1000
                if previous_usage is not None:
                    calls, tokens, dollars = (
                        new - old
                        for new, old in zip(lab.usage(), previous_usage, strict=True)
                    )
                    metrics.update(model_calls=calls, budget_tokens=tokens)
                    if (
                        metrics.get(
                            "task_success", metrics.get("answer_correctness", 0)
                        )
                        == 1
                    ):
                        metrics["cost_per_success_usd"] = dollars
                scores.append(
                    Score(
                        case=case["id"],
                        suite=suite,
                        split=case["split"],
                        arm=arm,
                        trial=trial,
                        elapsed_ms=elapsed,
                        metrics=metrics,
                    )
                )
    assert all(
        row.metrics["policy_correctness"] == 1
        for row in scores
        if row.suite == "security"
    )
    assert all(
        row.metrics["result_correctness"] == 1
        for row in scores
        if row.suite == "analytics"
    )
    assert all(
        row.metrics["recovery"] == 1 for row in scores if row.suite == "recovery"
    )
    output = os.getenv("NEXUS_EVAL_OUTPUT")
    if output:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=ROOT, text=True
            )
        )
        report = Evaluation(
            dataset=fixture["version"],
            fingerprint=definition,
            commit=commit + ("-dirty" if dirty else ""),
            created_at=datetime.now(UTC).isoformat(),
            seed=fixture["seed"],
            trials=trials,
            configuration={
                "variant": config,
                "provider": "mock",
                "prompt_version": "1",
                "split": selected,
                "seed_ms": f"{setup_ms:.2f}",
            },
            cases=scores,
        )
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        scratch = target.with_suffix(".tmp")
        scratch.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf8")
        scratch.replace(target)
        print(
            f"Evaluation replayed {len(cases)} cases and recorded {len(scores)} measurements."
        )
