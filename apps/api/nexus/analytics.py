"""Workspace-scoped analytical reports compiled from a bounded question grammar."""

import hashlib
import os
import re
from datetime import UTC, date, datetime
from difflib import get_close_matches
from statistics import correlation, mean, median, pstdev, quantiles
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlglot import exp, parse

from nexus.workspace_service import account, require
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces")
GROUPS = {
    "day": "day",
    "week": "date_trunc('week', day)::date",
    "month": "date_trunc('month', day)::date",
    "category": "category",
    "product": "product",
}
MEASURES = {
    "gross sales": "SUM(gross_cents)",
    "orders": "COUNT(DISTINCT order_id)",
    "units": "SUM(units)",
}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=240)


def retrieve(question: str) -> tuple[str, str, str]:
    phrase = question.strip().lower().rstrip("?.")
    phrase = re.sub(r"^(?:show(?: me)?|compare|chart|list) (?:the )?", "", phrase)
    for adjective, group in (
        ("daily", "day"),
        ("weekly", "week"),
        ("monthly", "month"),
    ):
        if phrase.startswith(adjective + " "):
            phrase = f"{phrase[len(adjective) + 1 :]} by {group}"
    # Correct one misspelled catalog term only when the match is unambiguous.
    words = phrase.split()
    vocabulary = {
        "gross",
        "sales",
        "revenue",
        "orders",
        "units",
        "sold",
        "by",
        "per",
        "day",
        "week",
        "month",
        "category",
        "product",
    }
    unknown = [i for i, word in enumerate(words) if word not in vocabulary]
    if len(unknown) == 1:
        index = unknown[0]
        matches = get_close_matches(words[index], sorted(vocabulary), n=2, cutoff=0.8)
        if len(matches) == 1:
            words[index] = matches[0]
            phrase = " ".join(words)
    match = re.fullmatch(
        r"(gross sales|sales|revenue|orders|units sold|units) (?:by|per) (day|week|month|category|product)",
        phrase,
    )
    if not match:
        raise HTTPException(
            422,
            "Try gross sales, orders or units by day, week, month, category or product.",
        )
    metric, dimension = match.groups()
    metric = {
        "sales": "gross sales",
        "revenue": "gross sales",
        "units sold": "units",
    }.get(metric, metric)
    items = dimension in ("category", "product") or metric == "units"
    if items and metric == "orders":
        raise HTTPException(422, "Order counts support day, week or month.")
    return metric, dimension, "items" if items else "receipts"


def candidate(metric: str, dimension: str, view: str) -> str:
    return f"SELECT {GROUPS[dimension]} AS label, {MEASURES[metric]} AS value FROM analytics.{view} GROUP BY 1 ORDER BY 1 LIMIT 501"


def validate(sql: str) -> None:
    trees = parse(sql, read="postgres")
    # Exact AST membership bounds tables, expressions, functions and complexity together.
    if len(trees) == 1 and isinstance(trees[0], exp.Select):
        for metric in MEASURES:
            for dimension in GROUPS:
                if metric == "orders" and dimension in ("category", "product"):
                    continue
                _, _, view = retrieve(f"{metric} by {dimension}")
                if (
                    trees[0]
                    == parse(candidate(metric, dimension, view), read="postgres")[0]
                ):
                    return
    raise ValueError("Query outside the analytical catalog")


def execute_report(
    actor: str, space: UUID, metric: str, dimension: str, *, retry: bool = True
) -> tuple[list[tuple[str, int]], int]:
    _, _, view = retrieve(f"{metric} by {dimension}")
    sql = candidate(metric, dimension, view)
    validate(sql)
    try:
        with psycopg.connect(
            os.environ["NEXUS_ANALYTICS_URL"], connect_timeout=3
        ) as reader:
            reader.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            reader.execute("SET LOCAL statement_timeout='3s'")
            reader.execute("SET LOCAL search_path=pg_catalog")
            reader.execute(
                "SELECT set_config('nexus.actor',%s,true),set_config('nexus.workspace',%s,true)",
                (actor, str(space)),
            )
            records = reader.execute(sql).fetchall()
            if len(records) > 500:
                raise HTTPException(
                    422, "More than 500 groups. Choose a coarser grouping."
                )
            aggregate = reader.execute(
                f"SELECT {MEASURES[metric]} FROM analytics.{view}"
            ).fetchone()
            assert aggregate is not None
            total = int(aggregate[0] or 0)
    except (psycopg.OperationalError, psycopg.errors.SerializationFailure):
        if retry:
            return execute_report(actor, space, metric, dimension, retry=False)
        raise HTTPException(503, "Analytics reader unavailable.") from None
    except (psycopg.Error, KeyError):
        raise HTTPException(503, "Analytics reader unavailable.") from None
    return [(str(label), int(value)) for label, value in records], total


@router.post("/{space}/analytics")
def analyze(space: UUID, body: Question, db: DB) -> dict[str, object]:
    require(db, space, "tools:execute_read")
    metric, dimension, view = retrieve(body.question)
    sql = candidate(metric, dimension, view)
    actor = account(db)["user_id"]
    records, total = execute_report(actor, space, metric, dimension)
    rows = [{"label": str(label), "value": int(value)} for label, value in records]
    values = [int(value) for _, value in records]
    if sum(values) != total:
        raise HTTPException(
            409, "Grouped values did not reconcile with the source total."
        )
    change = None
    if dimension in ("month", "week", "day") and len(values) > 1 and values[-2]:
        change = round((values[-1] - values[-2]) * 100 / values[-2], 2)
    outliers: list[str] = []
    if len(values) >= 4:
        lower, _, upper = quantiles(values, method="inclusive")
        spread = 1.5 * (upper - lower)
        outliers = [
            label
            for label, value in records
            if value < lower - spread or value > upper + spread
        ]
    trend = None
    if (
        dimension in ("month", "week", "day")
        and len(set(values)) > 1
        and len(values) >= 3
    ):
        trend = round(
            correlation(
                [date.fromisoformat(label).toordinal() for label, _ in records], values
            ),
            4,
        )
    return {
        "metric": metric,
        "dimension": dimension,
        "unit": "USD cents" if metric == "gross sales" else metric,
        "rows": rows,
        "total": total,
        "median": median(values) if values else None,
        "latest_change_percent": change,
        "statistics": {
            "mean": mean(values) if values else None,
            "min": min(values, default=None),
            "max": max(values, default=None),
            "population_sd": pstdev(values) if values else None,
            "outlier_labels": outliers,
            "time_correlation": trend,
        },
        "verified": True,
        "source": f"analytics.{view}",
        "sql": sql,
        "query_id": hashlib.sha256(sql.encode()).hexdigest()[:16],
        "as_of": datetime.now(UTC),
        "chart": {"type": "bar", "x": "label", "y": "value"},
    }
