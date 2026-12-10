"""Explicit, permission-scoped memory with source-controlled verification."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from nexus.context import Item, Strategy, select, units
from nexus.research import saved
from nexus.workspace_service import require
from nexus.workspaces import DB

Kind = Literal["conversation", "episodic", "semantic", "procedural"]
TEMPLATES = {
    "compare-sales": "Compare gross sales across periods. Check date coverage and reconcile totals with the approved receipts source.",
    "verify-sources": "Compare source dates and definitions. Cite available records and flag unresolved discrepancies.",
    "review-inventory": "Review warehouse inventory and stockouts. Compare affected locations and distinguish observations from causes.",
}
router = APIRouter(prefix="/api/v1/workspaces/{space}/memory", tags=["Memory"])


class Save(BaseModel):
    kind: Kind
    note: str = Field(default="", max_length=1800)
    report_id: UUID | None = None
    claim_index: int = Field(default=0, ge=0)
    template: str = ""
    days: int = Field(default=30, ge=1, le=365)
    shared: bool = False


class ContextSelection(BaseModel):
    items: list[Item]
    estimated_tokens: int
    budget: int
    strategy: Strategy


class Recall(BaseModel):
    objective: str = Field(min_length=3, max_length=700, pattern=r"\S")
    budget: int = Field(default=768, ge=2, le=2400)
    strategy: Strategy = "hybrid"


@router.get("/templates")
def templates(space: UUID, db: DB) -> dict[str, str]:
    require(db, space, "llm:generate")
    return TEMPLATES


def remember(
    space: UUID, body: Save, db: Connection, prior: UUID | None = None
) -> dict[str, str]:
    require(db, space, "llm:generate")
    if body.shared:
        require(db, space, "workspace:admin")
        if body.kind != "procedural":
            raise HTTPException(422, "Only approved procedures can be shared.")
    if body.kind == "conversation":
        content, provenance = body.note.strip(), "user note"
    elif body.kind == "procedural":
        content, provenance = (
            TEMPLATES.get(body.template, ""),
            f"approved template/{body.template}",
        )
    elif body.report_id:
        report = saved(space, body.report_id, db)
        if body.kind == "episodic":
            supported = [c.finding for c in report.claims if c.status == "supported"]
            content = f"Prior investigation outcome: {report.summary} " + " ".join(
                supported[:3]
            )
            provenance = f"research/{report.id}"
        else:
            claim = (
                report.claims[body.claim_index]
                if body.claim_index < len(report.claims)
                else None
            )
            if not claim or claim.status != "supported" or not claim.citations:
                raise HTTPException(422, "Choose a supported claim with citations.")
            content, provenance = (
                claim.finding,
                f"research/{report.id}/claim/{body.claim_index}",
            )
    else:
        raise HTTPException(422, "Select a source research report.")
    if not content:
        raise HTTPException(422, "Provide a note or approved template.")
    if prior is not None:
        invalidate(space, prior, db)
    key = uuid4()
    db.execute(
        text("""
        INSERT INTO memory.entries (workspace_id,id,kind,shared,content,provenance,expires_at)
        VALUES (:space,:id,:kind,:shared,:content,:provenance,:expiration)
    """),
        {
            "space": space,
            "id": key,
            "kind": body.kind,
            "shared": body.shared,
            "content": content[:1800],
            "provenance": provenance,
            "expiration": datetime.now(UTC) + timedelta(days=body.days),
        },
    )
    return {"id": str(key)}


@router.post("", status_code=201)
def create(space: UUID, body: Save, db: DB) -> dict[str, str]:
    return remember(space, body, db)


@router.get("")
def history(space: UUID, db: DB) -> list[dict[str, object]]:
    require(db, space, "llm:generate")
    return [
        dict(row)
        for row in db.execute(
            text("""
        SELECT id,kind,shared,content,provenance,created_at,expires_at,invalidated_at,
          CASE WHEN kind='conversation' THEN 'user supplied' WHEN kind='episodic' THEN 'recorded outcome'
               WHEN kind='semantic' THEN 'supported at capture' ELSE 'approved template' END AS verification
        FROM memory.entries WHERE workspace_id=:space ORDER BY created_at DESC,id LIMIT 100
    """),
            {"space": space},
        ).mappings()
    ]


@router.post("/recall")
def recall(space: UUID, body: Recall, db: DB) -> ContextSelection:
    require(db, space, "llm:generate")
    current = db.execute(
        text("""
        SELECT id,kind,content FROM memory.entries WHERE workspace_id=:space
          AND invalidated_at IS NULL AND expires_at>statement_timestamp()
          AND (kind NOT IN ('semantic','episodic') OR
               (identity.allowed(workspace_id,'knowledge:read') AND identity.allowed(workspace_id,'tools:execute_read')))
        ORDER BY created_at DESC,id LIMIT 100
    """),
        {"space": space},
    ).mappings()
    items = select(
        (Item(id=str(r["id"]), kind=r["kind"], text=r["content"]) for r in current),
        body.objective,
        body.budget,
        body.strategy,
    )
    return ContextSelection(
        items=items,
        estimated_tokens=units(items),
        budget=body.budget,
        strategy=body.strategy,
    )


@router.post("/{entry}/invalidate", status_code=204)
def invalidate(space: UUID, entry: UUID, db: DB) -> None:
    require(db, space, "llm:generate")
    if not db.execute(
        text("""
        UPDATE memory.entries SET invalidated_at=clock_timestamp()
        WHERE workspace_id=:space AND id=:id AND invalidated_at IS NULL RETURNING id
    """),
        {"space": space, "id": entry},
    ).scalar():
        raise HTTPException(404, "Active memory not found.")


@router.put("/{entry}")
def replace(space: UUID, entry: UUID, body: Save, db: DB) -> dict[str, str]:
    return remember(space, body, db, prior=entry)


@router.delete("/{entry}", status_code=204)
def delete(space: UUID, entry: UUID, db: DB) -> None:
    require(db, space, "llm:generate")
    if not db.execute(
        text(
            "DELETE FROM memory.entries WHERE workspace_id=:space AND id=:id RETURNING id"
        ),
        {"space": space, "id": entry},
    ).scalar():
        raise HTTPException(404, "Memory not found.")
