"""Pure scoring and aggregate comparison for versioned evaluation artifacts."""

from collections import defaultdict
from math import ceil, log2
from pathlib import Path
from statistics import mean
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, ValidationError

from nexus.local import ROOT
from nexus.workspace_service import require
from nexus.workspaces import DB

Split = Literal["development", "held-out"]


class Score(BaseModel):
    case: str
    suite: str
    split: Split
    arm: str
    trial: int = Field(default=1, ge=1)
    elapsed_ms: float = Field(ge=0)
    metrics: dict[str, float]


class Summary(BaseModel):
    suite: str
    split: Split
    arm: str
    metric: str
    value: float
    samples: int


class Evaluation(BaseModel):
    schema_version: Literal[1] = 1
    dataset: str
    fingerprint: str
    commit: str
    created_at: str
    seed: int
    trials: int
    configuration: dict[str, str]
    cases: list[Score]

    def summaries(self) -> list[Summary]:
        buckets: dict[tuple[str, Split, str, str], list[float]] = defaultdict(list)
        elapsed: dict[tuple[str, Split, str], list[float]] = defaultdict(list)
        for case in self.cases:
            prefix = (case.suite, case.split, case.arm)
            elapsed[prefix].append(case.elapsed_ms)
            for metric, value in case.metrics.items():
                buckets[(*prefix, metric)].append(value)
        rows = [
            Summary(
                suite=suite,
                split=split,
                arm=arm,
                metric=metric,
                value=round(mean(values), 4),
                samples=len(values),
            )
            for (suite, split, arm, metric), values in sorted(buckets.items())
        ]
        for (suite, split, arm), values in sorted(elapsed.items()):
            sorted_ms = sorted(values)
            for p in (50, 95):
                rows.append(
                    Summary(
                        suite=suite,
                        split=split,
                        arm=arm,
                        metric=f"p{p}_ms",
                        value=round(sorted_ms[ceil(len(values) * p / 100) - 1], 2),
                        samples=len(values),
                    )
                )
            rows.append(
                Summary(
                    suite=suite,
                    split=split,
                    arm=arm,
                    metric="cases_per_second",
                    value=round(1000 * len(values) / max(sum(values), 0.001), 2),
                    samples=len(values),
                )
            )
        return rows


def retrieval(ranked: list[str], relevant: set[str], k: int = 4) -> dict[str, float]:
    if not relevant:
        return {"insufficient_evidence": float(not ranked)}
    hits = [
        float(doc in relevant and doc not in ranked[:i])
        for i, doc in enumerate(ranked[:k])
    ]
    ideal = sum(1 / log2(i + 2) for i in range(min(len(relevant), k)))
    return {
        "recall_at_4": sum(hits) / len(relevant),
        "precision_at_4": sum(hits) / k,
        "mrr": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0),
        "ndcg_at_4": sum(hit / log2(i + 2) for i, hit in enumerate(hits)) / ideal,
    }


def generation(
    answer: str,
    citations: list[tuple[str, str]],
    relevant: set[str],
    expected: str | None,
) -> dict[str, float]:
    if expected is None:
        abstained = not citations
        return {
            "insufficient_evidence": float(abstained),
            "unsupported_claim_rate": float(not abstained),
        }
    expected = expected.casefold()
    correct = expected in answer.casefold()
    matching = [name for name, _ in citations if name in relevant]
    supported = (
        bool(citations)
        and any(
            answer.strip().casefold() in excerpt.casefold() for _, excerpt in citations
        )
        and bool(answer.strip())
    )
    return {
        "answer_correctness": float(correct),
        "faithfulness": float(supported),
        "citation_precision": len(matching) / len(citations) if citations else 0.0,
        "citation_coverage": len(set(matching)) / len(relevant),
        "unsupported_claim_rate": float(bool(answer.strip()) and not supported),
    }


def compare(
    current: Evaluation, baseline: Evaluation | None
) -> list[dict[str, object]]:
    prior = {}
    if baseline and baseline.fingerprint == current.fingerprint:
        prior = {
            (r.suite, r.split, r.arm, r.metric): r.value for r in baseline.summaries()
        }
    return [
        {
            **row.model_dump(),
            "baseline": old,
            "delta": round(row.value - old, 4) if old is not None else None,
        }
        for row in current.summaries()
        for old in [prior.get((row.suite, row.split, row.arm, row.metric))]
    ]


router = APIRouter(prefix="/api/v1/workspaces/{space}/evaluation", tags=["Evaluation"])


def read_artifact(path: Path) -> Evaluation | None:
    try:
        with path.open("rb") as handle:
            data = handle.read(2_000_001)
        return Evaluation.model_validate_json(data) if len(data) <= 2_000_000 else None
    except (OSError, ValidationError):
        return None


def metadata(run: Evaluation | None) -> dict[str, object] | None:
    if not run:
        return None
    return {
        **run.model_dump(exclude={"cases"}),
        "case_count": len({case.case for case in run.cases}),
        "measurements": len(run.cases),
    }


@router.get("")
def dashboard(space: UUID, db: DB) -> dict[str, object]:
    require(db, space, "workspace:admin")
    baseline = read_artifact(ROOT / "evaluation/baselines/laboratory-v1.json")
    latest = read_artifact(ROOT / "evaluation/runs/latest.json")
    current = latest or baseline
    return {
        "baseline": metadata(baseline),
        "current": metadata(current),
        "showing_baseline_only": latest is None,
        "comparable": bool(
            latest and baseline and latest.fingerprint == baseline.fingerprint
        ),
        "metrics": compare(current, baseline if latest else None) if current else [],
        "cases": [case.model_dump() for case in current.cases] if current else [],
    }
