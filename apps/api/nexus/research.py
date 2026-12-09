"""Bounded, evidence-first research over authorized workspace sources."""

import csv
import hashlib
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from reportlab.lib.utils import simpleSplit  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]
from sqlalchemy import Connection, text

from nexus.analytics import candidate, execute_report, validate
from nexus.knowledge.retrieval import expand, search, terms
from nexus.workspace_service import account, require
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces/{space}/research")
MONTH = r"(?:19|20)\d{2}-(?:0[1-9]|1[0-2])"
AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?"
SALES = re.compile(
    rf"\b({MONTH})\s+gross sales\s*(?:were|was|=|:)?\s*\$({AMOUNT})(?![\d.,]\d)",
    re.IGNORECASE,
)
SALES_REVERSE = re.compile(
    rf"\bgross sales\s+(?:in|for)\s+({MONTH})\s*(?:were|was|=|:)\s*\$({AMOUNT})(?![\d.,]\d)",
    re.IGNORECASE,
)


class Objective(BaseModel):
    objective: str = Field(min_length=3, max_length=300, pattern=r"\S")


class Evidence(BaseModel):
    id: str
    kind: Literal["document", "database", "calculation"]
    source: str
    location: str
    content: str
    hash: str
    retrieved_at: str
    published_at: str | None = None
    quality: str = ""


class Claim(BaseModel):
    finding: str
    status: Literal[
        "supported", "partially supported", "contradicted", "unverified", "hypothesis"
    ]
    citations: list[str]


class Report(BaseModel):
    id: UUID
    objective: str
    created_at: str
    summary: str
    questions: list[str]
    claims: list[Claim]
    evidence: list[Evidence]
    limitations: list[str]
    monthly_gross_cents: dict[str, int] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)


def authorize(db: Connection, space: UUID) -> None:
    require(db, space, "knowledge:read")
    require(db, space, "tools:execute_read")


def evidence(
    kind: Literal["document", "database", "calculation"],
    source: str,
    location: str,
    content: str,
    stamp: str,
) -> Evidence:
    digest = hashlib.sha256(content.encode()).hexdigest()
    key = json.dumps([kind, source, location, digest]).encode()
    return Evidence(
        id=hashlib.sha256(key).hexdigest(),
        kind=kind,
        source=source,
        location=location,
        content=content,
        hash=digest,
        retrieved_at=stamp,
        quality={
            "document": "Exact passage; publication date unknown.",
            "database": "Aggregate reconciled against source total.",
            "calculation": "Arithmetic over cited source values.",
        }[kind],
    )


def monthly(actor: str, space: UUID) -> tuple[list[tuple[str, int]], str]:
    sql = candidate("gross sales", "month", "receipts")
    validate(sql)
    rows, total = execute_report(actor, space, "gross sales", "receipts", sql)
    if sum(value for _, value in rows) != total:
        raise HTTPException(409, "Sales totals did not reconcile.")
    return rows, sql


def verify(sources: list[Evidence], numbers: dict[str, tuple[int, str]]) -> list[Claim]:
    claims = []
    observations: dict[str, dict[int, set[str]]] = {}
    policies: dict[str, dict[str, set[str]]] = {}
    for month, (amount, ref) in numbers.items():
        observations[month] = {amount: {ref}}
    for source in sources:
        if source.kind != "document":
            continue
        matches = [
            m
            for pattern in (SALES, SALES_REVERSE)
            for m in pattern.finditer(source.content)
        ]
        for match in matches:
            month, raw = match.groups()
            cents = int(Decimal(raw.replace(",", "")) * 100)
            observations.setdefault(month, {}).setdefault(cents, set()).add(source.id)
        for sentence in re.split(r"[.!?\n]", source.content):
            policy = re.fullmatch(
                r"\s*([\w -]{3,100}?)\s+(?:is|are)\s+(allowed|prohibited|required|optional)\s*",
                sentence,
                re.IGNORECASE,
            )
            if policy:
                subject, position = policy.groups()
                policies.setdefault(subject.casefold().strip(), {}).setdefault(
                    position.casefold(), set()
                ).add(source.id)
        if not matches:
            claims.append(
                Claim(
                    finding=f"{source.location} records “{source.content[:240]}”",
                    status="partially supported",
                    citations=[source.id],
                )
            )
    for month, values in sorted(observations.items()):
        refs = sorted({ref for ids in values.values() for ref in ids})
        amounts = " and ".join(f"${v / 100:,.2f}" for v in sorted(values))
        conflict = len(values) > 1
        finding = f"{month} gross sales " + (
            f"has conflicting figures of {amounts}." if conflict else f"were {amounts}."
        )
        claims.append(
            Claim(
                finding=finding,
                status="contradicted"
                if conflict
                else "supported"
                if month in numbers
                else "partially supported",
                citations=refs,
            )
        )
    for subject, positions in policies.items():
        for left, right in (("allowed", "prohibited"), ("required", "optional")):
            if left in positions and right in positions:
                claims.append(
                    Claim(
                        finding=f"Sources describe {subject} as both {left} and {right}.",
                        status="contradicted",
                        citations=sorted(positions[left] | positions[right]),
                    )
                )
    return claims


@router.post("", status_code=201)
def investigate(space: UUID, body: Objective, db: DB) -> Report:
    authorize(db, space)
    actor = account(db)["user_id"]
    stamp = datetime.now(UTC).isoformat()
    questions = [body.objective]
    sources: dict[str, Evidence] = {}
    limits = [
        "Workspace sources only. Document publication dates are unknown. Document excerpts establish what a source says. Causal explanations require independent evidence."
    ]
    sales = bool(terms(body.objective) & {"sales", "revenue", "receipts"})
    numbers: dict[str, tuple[int, str]] = {}

    def collect(query: str) -> None:
        hits, _, _ = search(db, space, query, "hybrid", k=4)
        for hit in hits:
            if not terms(query) & terms(hit.body):
                continue
            item = evidence(
                "document",
                str(hit.document_id),
                f"{hit.name} · {hit.location} · passage {hit.ordinal}",
                hit.body,
                stamp,
            )
            sources[item.id] = item

    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(monthly, actor, space) if sales else None
        collect(body.objective)
        if job:
            try:
                rows, sql = job.result()
                for day, cents in rows:
                    month = day[:7]
                    item = evidence(
                        "database",
                        sql,
                        month,
                        f"{month} gross sales were ${cents / 100:,.2f}.",
                        stamp,
                    )
                    sources[item.id] = item
                    numbers[month] = (cents, item.id)
            except HTTPException as exc:
                limits.append(
                    f"Monthly sales verification unavailable ({exc.status_code})."
                )
    followups = expand(body.objective)
    initial_conflicts = [
        c for c in verify(list(sources.values()), numbers) if c.status == "contradicted"
    ]
    if initial_conflicts:
        followups.insert(0, initial_conflicts[0].finding[:180])
    elif sales and numbers:
        latest = max(numbers)
        followups.insert(0, f"{latest} gross sales")
    if not any(item.kind == "document" for item in sources.values()):
        focus = " ".join(sorted(terms(body.objective), key=lambda t: (-len(t), t))[:3])
        if focus:
            followups.append(focus)
    for query in dict.fromkeys(followups):
        if query.casefold() != body.objective.casefold() and len(questions) < 3:
            questions.append(query)
            collect(query)
    if not any(item.kind == "document" for item in sources.values()):
        limits.append(
            "No relevant indexed document passage was retrieved. Documentary corroboration is unavailable."
        )
    if sales and not numbers:
        limits.append(
            "No reconciled monthly sales rows were available for this objective."
        )
    claims = verify(list(sources.values()), numbers)
    if len(numbers) >= 2:
        a, b = sorted(numbers)[-2:]
        x, r = numbers[a]
        y, s = numbers[b]
        calc = evidence(
            "calculation",
            "Monthly gross sales difference",
            f"{a} to {b}",
            f"{y} - {x} = {y - x} cents",
            stamp,
        )
        sources[calc.id] = calc
        claims.append(
            Claim(
                finding=f"Recorded gross sales changed by ${(y - x) / 100:,.2f} from {a} to {b}.",
                status="supported",
                citations=[r, s, calc.id],
            )
        )
    if re.search(r"\b(why|cause|caused)\b", body.objective, re.IGNORECASE):
        claims.append(
            Claim(
                finding="The available sources do not establish a causal explanation.",
                status="unverified",
                citations=[],
            )
        )
    if not claims:
        claims.append(
            Claim(
                finding="The workspace sources did not establish an answer.",
                status="unverified",
                citations=[],
            )
        )
    conflicts = sum(c.status == "contradicted" for c in claims)
    report = Report(
        id=uuid4(),
        objective=body.objective,
        created_at=stamp,
        questions=questions,
        claims=claims,
        evidence=list(sources.values()),
        limitations=limits,
        monthly_gross_cents={month: amount for month, (amount, _) in numbers.items()},
        recommendations=(
            [
                "Compare source dates and metric definitions before using disputed figures."
            ]
            if conflicts
            else ["Collect dated primary evidence for unresolved claims."]
            if any(c.status != "supported" for c in claims)
            else []
        ),
        summary=f"{len(sources)} evidence records. {conflicts} conflicting claims require review."
        if conflicts
        else f"{len(sources)} evidence records. No conflicting figures detected within the checked scope.",
    )
    if any(ref not in sources for claim in claims for ref in claim.citations):
        raise RuntimeError("Report contains a missing citation")
    for item in sources.values():
        db.execute(
            text(
                "INSERT INTO research.evidence VALUES (:w,:id,CAST(:data AS jsonb)) ON CONFLICT DO NOTHING"
            ),
            {"w": space, "id": item.id, "data": item.model_dump_json()},
        )
    db.execute(
        text(
            "INSERT INTO research.reports(workspace_id,id,report) VALUES (:w,:id,CAST(:data AS jsonb))"
        ),
        {"w": space, "id": report.id, "data": report.model_dump_json()},
    )
    return report


@router.get("")
def history(space: UUID, db: DB) -> list[dict[str, object]]:
    authorize(db, space)
    return [
        dict(row)
        for row in db.execute(
            text(
                "SELECT id,report->>'objective' AS objective,created_at FROM research.reports WHERE workspace_id=:w ORDER BY created_at DESC,id LIMIT 30"
            ),
            {"w": space},
        ).mappings()
    ]


@router.get("/evidence/{evidence_id}")
def registered(space: UUID, evidence_id: str, db: DB) -> Evidence:
    authorize(db, space)
    record = db.scalar(
        text("SELECT record FROM research.evidence WHERE workspace_id=:w AND id=:id"),
        {"w": space, "id": evidence_id},
    )
    if not record:
        raise HTTPException(404, "Evidence not found.")
    return Evidence.model_validate(record)


@router.get("/{report_id}")
def saved(space: UUID, report_id: UUID, db: DB) -> Report:
    authorize(db, space)
    data = db.scalar(
        text("SELECT report FROM research.reports WHERE workspace_id=:w AND id=:id"),
        {"w": space, "id": report_id},
    )
    if not data:
        raise HTTPException(404, "Report not found.")
    return Report.model_validate(data)


@router.get("/{report_id}/export/{fmt}")
def export(
    space: UUID, report_id: UUID, fmt: Literal["md", "csv", "pdf", "json"], db: DB
) -> Response:
    report = saved(space, report_id, db)
    references = {item.id: i for i, item in enumerate(report.evidence, 1)}
    findings = [
        f"{claim.status.upper()} · {claim.finding} "
        + " ".join(f"[{references[key]}]" for key in claim.citations)
        for claim in report.claims
    ]
    lines = [
        "# " + report.objective,
        report.summary,
        "## Method",
        *report.questions,
        "## Findings",
        *findings,
        "## Evidence",
        *[
            f"[{references[item.id]}] {item.kind} · {item.location} · {item.source}\n{item.content}"
            for item in report.evidence
        ],
        "## Recommendations",
        *report.recommendations,
        "## Limitations",
        *report.limitations,
        report.created_at,
    ]
    payload: str | bytes
    if fmt == "pdf":
        buf = io.BytesIO()
        pdf = Canvas(buf)
        y = 790
        for line in lines:
            for paragraph in line.splitlines():
                for wrapped in simpleSplit(paragraph, "Helvetica", 10, 505):
                    if y < 48:
                        pdf.showPage()
                        y = 790
                    pdf.setFont("Helvetica", 10)
                    pdf.drawString(42, y, wrapped)
                    y -= 14
        pdf.save()
        payload = buf.getvalue()
    elif fmt == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["Status", "Finding", "Evidence IDs"])
        for claim in report.claims:
            finding = claim.finding
            if finding.lstrip().startswith(("=", "+", "-", "@")) or finding.startswith(
                ("\t", "\r", "\n")
            ):
                finding = "'" + finding
            writer.writerow([claim.status, finding, " ".join(claim.citations)])
        payload = stream.getvalue()
    elif fmt == "json":
        payload = report.model_dump_json(indent=2)
    else:
        payload = "\n\n".join(lines)
    return Response(
        payload,
        media_type={
            "csv": "text/csv",
            "md": "text/markdown",
            "json": "application/json",
            "pdf": "application/pdf",
        }[fmt],
        headers={
            "Content-Disposition": f'attachment; filename="research-{report_id}.{fmt}"'
        },
    )
