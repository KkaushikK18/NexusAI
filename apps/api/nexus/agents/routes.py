import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from nexus.agents.loop import Objective, investigate
from nexus.agents.tools import available
from nexus.llm.routes import Adapter, Identity

router = APIRouter(prefix="/api/v1/workspaces/{space}/agents", tags=["Agents"])


@router.post("/investigate")
async def investigation(
    space: UUID, body: Objective, identity: Identity, provider: Adapter
) -> StreamingResponse:
    tools = await asyncio.to_thread(available, identity, space)

    async def frames() -> AsyncIterator[str]:
        async with aclosing(
            investigate(identity, space, body, provider, tools)
        ) as events:
            async for event in events:
                yield f"event: {event['event']}\ndata: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        frames(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )
