import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from nexus.auth import principal
from nexus.llm import ledger
from nexus.llm.contracts import GatewayError, Generation
from nexus.llm.gateway import Run
from nexus.llm.providers import Provider, configured
from nexus.workspace_service import WorkspaceError
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces/{space}/llm", tags=["Model gateway"])
Identity = Annotated[tuple[str, str], Depends(principal)]
Adapter = Annotated[Provider, Depends(configured)]


@router.post("/generate")
async def generate(
    space: UUID, body: Generation, identity: Identity, provider: Adapter
) -> dict[str, object]:
    if body.prompt in {"grounded", "agent"}:
        raise GatewayError(422, "use_workspace_feature_endpoint")
    return await complete(space, body, identity, provider)


async def complete(
    space: UUID, body: Generation, identity: Identity, provider: Adapter
) -> dict[str, object]:
    if body.prompt == "vision":
        raise HTTPException(422, "Select a document page for vision.")
    run = await Run.start(identity, space, body, provider)
    async with aclosing(run.events()) as events:
        async for event in events:
            if event["event"] == "done":
                return event
    raise GatewayError(502, "incomplete_output")


@router.post("/stream")
async def stream(
    space: UUID, body: Generation, identity: Identity, provider: Adapter
) -> StreamingResponse:
    if body.prompt in {"grounded", "agent"}:
        raise GatewayError(422, "use_workspace_feature_endpoint")
    if body.prompt == "vision":
        raise HTTPException(422, "Select a document page for vision.")
    run = await Run.start(identity, space, body, provider)

    async def frames() -> AsyncIterator[str]:
        try:
            async with aclosing(run.events()) as events:
                async for event in events:
                    yield f"event: {event['event']}\ndata: {json.dumps(event)}\n\n"
        except (GatewayError, WorkspaceError) as exc:
            code = exc.code if isinstance(exc, GatewayError) else "access_changed"
            yield f"event: error\ndata: {json.dumps({'event': 'error', 'code': code})}\n\n"

    return StreamingResponse(
        frames(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@router.get("/usage")
def usage(space: UUID, db: DB) -> dict[str, object]:
    return ledger.totals(db, space)
