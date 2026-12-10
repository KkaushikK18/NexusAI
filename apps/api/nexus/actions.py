"""Approval-bound execution with a durable, idempotent business destination."""

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import Connection, RowMapping, text
from sqlalchemy.exc import OperationalError

from nexus.llm.ledger import transaction
from nexus.llm.routes import Identity
from nexus.research import registered
from nexus.workspace_service import WorkspaceError, require
from nexus.workspaces import DB

router = APIRouter(
    prefix="/api/v1/workspaces/{space}/actions", tags=["Controlled execution"]
)
TOOL = "create_business_ticket"
TERMINAL = {"rejected", "expired", "succeeded", "failed"}
CAPABILITY = "actions:approve"


class DeliveryConflict(Exception):
    """The approved binding no longer matches the destination state."""


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]
    department: Literal["inventory", "sales", "support", "operations"]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1500)
    ]
    priority: Literal["low", "normal", "high"] = "normal"


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["create_business_ticket"]
    arguments: Ticket
    evidence_ids: list[Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]] = (
        Field(default_factory=list, max_length=8)
    )


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    digest: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    decision: Literal["approve", "reject"]


def binding(tool: str, args: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(
            [tool, args], sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def action(db: Connection, space: UUID, key: UUID, *, lock: bool = False) -> RowMapping:
    sql = "SELECT * FROM execution.actions WHERE workspace_id=:space AND id=:key"
    row = (
        db.execute(
            text(sql + (" FOR UPDATE" if lock else "")), {"space": space, "key": key}
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(404, "Action not found.")
    return row


def event(db: Connection, space: UUID, key: UUID, status: str) -> None:
    db.execute(
        text(
            "INSERT INTO execution.events(workspace_id,action_id,status) VALUES (:space,:key,:status)"
        ),
        {"space": space, "key": key, "status": status},
    )


def transition(db: Connection, space: UUID, key: UUID, status: str) -> None:
    db.execute(
        text(
            "UPDATE execution.actions SET status=:status WHERE workspace_id=:space AND id=:key"
        ),
        {"space": space, "key": key, "status": status},
    )
    event(db, space, key, status)


def public(row: RowMapping) -> dict[str, object]:
    result = dict(row)
    result["risk_level"] = "write"
    result["requires_approval"] = True
    if row["status"] in ("pending_approval", "approved") and row[
        "expires_at"
    ] <= datetime.now(UTC):
        result["status"] = "expired"
    return result


@router.get("")
def listing(space: UUID, db: DB) -> dict[str, object]:
    require(db, space, "actions:operate")
    rows = db.execute(
        text(
            "SELECT * FROM execution.actions WHERE workspace_id=:space ORDER BY created_at DESC,id LIMIT 40"
        ),
        {"space": space},
    ).mappings()
    return {
        "actions": [public(row) for row in rows],
        "can_approve": bool(
            db.scalar(
                text("SELECT identity.allowed(:space,'actions:approve')"),
                {"space": space},
            )
        ),
    }


@router.post("", status_code=201)
def propose(space: UUID, body: Proposal, db: DB) -> dict[str, object]:
    require(db, space, "actions:operate")
    key = uuid4()
    refs = list(dict.fromkeys(body.evidence_ids))
    for ref in refs:
        registered(space, ref, db)
    args = body.arguments.model_dump()
    db.execute(
        text("""
        INSERT INTO execution.actions(workspace_id,id,tool,arguments,digest,evidence_ids,expires_at)
        VALUES (:space,:key,:tool,CAST(:args AS jsonb),:digest,CAST(:refs AS jsonb),:expires)
    """),
        {
            "space": space,
            "key": key,
            "tool": body.tool,
            "args": json.dumps(args),
            "digest": binding(body.tool, args),
            "refs": json.dumps(refs),
            "expires": datetime.now(UTC) + timedelta(hours=24),
        },
    )
    event(db, space, key, "proposed")
    event(db, space, key, "pending_approval")
    return public(action(db, space, key))


@router.get("/{key}")
def detail(space: UUID, key: UUID, db: DB) -> dict[str, object]:
    require(db, space, "actions:operate")
    row = action(db, space, key)
    receipt = (
        db.execute(
            text(
                "SELECT ticket_id,recorded_at FROM execution.receipts WHERE workspace_id=:space AND action_id=:key"
            ),
            {"space": space, "key": key},
        )
        .mappings()
        .first()
    )
    approval = (
        db.execute(
            text(
                "SELECT approver,capability,expires_at FROM execution.approvals WHERE workspace_id=:space AND action_id=:key"
            ),
            {"space": space, "key": key},
        )
        .mappings()
        .first()
    )
    return {
        **public(row),
        "receipt": dict(receipt) if receipt else None,
        "approval": dict(approval) if approval else None,
    }


@router.post("/{key}/decision")
def decide(space: UUID, key: UUID, body: Decision, db: DB) -> dict[str, object]:
    require(db, space, CAPABILITY)
    row = action(db, space, key, lock=True)
    if public(row)["status"] != "pending_approval" or row["digest"] != body.digest:
        raise HTTPException(409, "Proposal is no longer pending with this digest.")
    if body.decision == "approve":
        db.execute(
            text("""
            INSERT INTO execution.approvals (workspace_id,action_id,tool,digest,expires_at,capability)
            VALUES (:space,:key,:tool,:digest,:expiry,:capability)
        """),
            {
                "space": space,
                "key": key,
                "tool": row["tool"],
                "digest": row["digest"],
                "expiry": row["expires_at"],
                "capability": CAPABILITY,
            },
        )
    transition(db, space, key, "approved" if body.decision == "approve" else "rejected")
    return detail(space, key, db)


def destination(db: Connection, space: UUID, key: UUID, row: RowMapping) -> UUID | None:
    """Look up the operation before issuing a write. Caller holds the action row lock."""
    params = {"space": space, "key": key}
    existing = (
        db.execute(
            text(
                "SELECT id,digest FROM business.tickets WHERE workspace_id=:space AND operation_id=:key"
            ),
            params,
        )
        .mappings()
        .first()
    )
    if existing:
        if existing["digest"] != row["digest"]:
            raise DeliveryConflict(
                "Destination receipt has a different argument digest."
            )
        return UUID(str(existing["id"]))
    valid = db.scalar(
        text("""
        SELECT EXISTS(SELECT FROM execution.approvals
          WHERE workspace_id=:space AND action_id=:key AND tool=:tool AND digest=:digest
            AND capability='actions:approve' AND expires_at>clock_timestamp())
    """),
        {**params, "tool": row["tool"], "digest": row["digest"]},
    )
    if not valid:
        return None
    ticket = Ticket.model_validate(row["arguments"])
    if row["tool"] != TOOL or binding(TOOL, ticket.model_dump()) != row["digest"]:
        raise DeliveryConflict("Action binding changed.")
    ticket_id = uuid4()
    db.execute(
        text("""
        INSERT INTO business.tickets(workspace_id,operation_id,id,title,department,description,priority,digest)
        VALUES (:space,:key,:id,:title,:department,:description,:priority,:digest)
    """),
        {**params, **ticket.model_dump(), "id": ticket_id, "digest": row["digest"]},
    )
    return ticket_id


def deliver(identity: tuple[str, str], space: UUID, key: UUID) -> UUID | None:
    with transaction(identity) as db:
        require(db, space, "actions:operate")
        row = action(db, space, key, lock=True)
        if row["status"] in ("expired", "failed"):
            return None
        ticket = destination(db, space, key, row)
        if ticket is None:
            transition(db, space, key, "expired")
        return ticket


@router.post("/{key}/execute")
def execute(space: UUID, key: UUID, identity: Identity) -> dict[str, object]:
    with transaction(identity) as db:
        require(db, space, "actions:operate")
        row = action(db, space, key, lock=True)
        status = row["status"]
        if status in TERMINAL:
            return detail(space, key, db)
        if status == "pending_approval" and public(row)["status"] == "expired":
            transition(db, space, key, "expired")
            return detail(space, key, db)
        if status not in ("approved", "executing", "unknown_outcome"):
            raise HTTPException(409, "Explicit approval is required.")
        if status != "executing":
            transition(db, space, key, "executing")
    try:
        ticket = deliver(identity, space, key)
    except DeliveryConflict:
        with transaction(identity) as db:
            require(db, space, "actions:operate")
            if action(db, space, key, lock=True)["status"] not in TERMINAL:
                transition(db, space, key, "failed")
            return detail(space, key, db)
    except (OperationalError, TimeoutError):
        # A committed write may outlive a lost response. Leave it recoverable.
        try:
            with transaction(identity) as db:
                require(db, space, "actions:operate")
                if action(db, space, key, lock=True)["status"] == "executing":
                    transition(db, space, key, "unknown_outcome")
        except OperationalError:
            pass
        raise HTTPException(503, "Outcome uncertain. Resume to reconcile.") from None
    with transaction(identity) as db:
        require(db, space, "actions:operate")
        current = action(db, space, key, lock=True)
        if ticket is not None and current["status"] != "succeeded":
            db.execute(
                text("""
                INSERT INTO execution.receipts(workspace_id,action_id,ticket_id)
                VALUES (:space,:key,:ticket) ON CONFLICT DO NOTHING
            """),
                {"space": space, "key": key, "ticket": ticket},
            )
            transition(db, space, key, "succeeded")
        return detail(space, key, db)


def events(
    identity: tuple[str, str], space: UUID, key: UUID, after: int
) -> tuple[list[dict[str, object]], str]:
    with transaction(identity) as db:
        require(db, space, "actions:operate")
        row = action(db, space, key)
        data = db.execute(
            text("""
            SELECT seq,status,happened_at FROM execution.events
            WHERE workspace_id=:space AND action_id=:key AND seq>:after ORDER BY seq LIMIT 100
        """),
            {"space": space, "key": key, "after": after},
        ).mappings()
        return [dict(item) for item in data], str(public(row)["status"])


@router.get("/{key}/events")
async def stream(
    space: UUID,
    key: UUID,
    request: Request,
    identity: Identity,
    after: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> StreamingResponse:
    initial = await asyncio.to_thread(events, identity, space, key, after)

    async def frames() -> AsyncIterator[str]:
        cursor = after
        page, status = initial
        for _ in range(25):
            for item in page:
                cursor = int(str(item["seq"]))
                yield f"id: {cursor}\nevent: action\ndata: {json.dumps(item, default=str)}\n\n"
            if (
                status in TERMINAL
                and len(page) < 100
                or await request.is_disconnected()
            ):
                return
            if not page:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)
            try:
                page, status = await asyncio.to_thread(
                    events, identity, space, key, cursor
                )
            except WorkspaceError:
                return

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
