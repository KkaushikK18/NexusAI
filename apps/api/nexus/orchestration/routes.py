import asyncio
from typing import Any
from uuid import UUID

import anyio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from nexus.llm.routes import Identity
from nexus.orchestration import store
from nexus.orchestration.graph import advance
from nexus.orchestration.plan import Objective, State, plan
from nexus.workspace_service import require
from nexus.workspaces import DB

router = APIRouter(
    prefix="/api/v1/workspaces/{space}/workflows", tags=["Stateful investigations"]
)


class Create(Objective):
    run_id: UUID


class Advance(BaseModel):
    revision: int = Field(ge=0, strict=True)


@router.post("", status_code=201)
def start(space: UUID, body: Create, identity: Identity) -> dict[str, Any]:
    return store.start(identity, space, plan(body), body.run_id)


@router.get("")
def runs(space: UUID, db: DB) -> list[dict[str, Any]]:
    require(db, space, "llm:generate")
    return [
        dict(row)
        for row in db.execute(
            text(f"""
       SELECT {store.RESULT} FROM workflow.runs WHERE workspace_id=:w ORDER BY created_at DESC,id LIMIT 25
    """),
            {"w": space},
        ).mappings()
    ]


@router.get("/{run}")
def details(space: UUID, run: UUID, db: DB) -> dict[str, Any]:
    require(db, space, "llm:generate")
    return store.get(db, space, run)


@router.get("/{run}/checkpoints")
def history(space: UUID, run: UUID, db: DB) -> list[dict[str, Any]]:
    require(db, space, "llm:generate")
    store.get(db, space, run)
    return [
        dict(row)
        for row in db.execute(
            text("""
       SELECT revision,status,saved_at FROM workflow.checkpoints WHERE workspace_id=:w AND run_id=:id ORDER BY revision
    """),
            {"w": space, "id": run},
        ).mappings()
    ]


@router.post("/{run}/advance")
async def step(
    space: UUID, run: UUID, body: Advance, identity: Identity
) -> dict[str, Any]:
    lease, current = await asyncio.to_thread(
        store.claim, identity, space, run, body.revision
    )
    if lease is None:
        return current
    saved = current
    try:
        async with asyncio.timeout(25):
            updated = await advance(
                State.model_validate(current["state"]), identity, space
            )
        terminal = updated.results.get("report")
        status = "ready"
        if terminal:
            status = {"ok": "completed", "partial": "partial"}.get(
                terminal.status, "failed"
            )
        with anyio.CancelScope(shield=True):
            saved = await asyncio.to_thread(
                store.save, identity, space, run, lease, updated, status
            )
    except TimeoutError as exc:
        raise HTTPException(
            504, "Investigation timed out at the last saved checkpoint."
        ) from exc
    finally:
        with anyio.CancelScope(shield=True):
            await asyncio.to_thread(store.release, identity, space, run, lease)
    return saved


@router.post("/{run}/cancel")
def cancel(space: UUID, run: UUID, db: DB) -> dict[str, Any]:
    require(db, space, "llm:generate")
    return store.cancel(db, space, run)
