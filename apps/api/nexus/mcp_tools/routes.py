import asyncio
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from nexus.llm.ledger import transaction
from nexus.llm.routes import Identity
from nexus.mcp_tools.client import discover, invoke
from nexus.mcp_tools.contracts import Outcome, ServerName
from nexus.workspace_service import require
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces/{space}/tools", tags=["Workspace MCP"])


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arguments: dict[str, object] = Field(default_factory=dict, max_length=8)


def authorize(
    identity: Identity, space: UUID, capability: str = "workspace:read"
) -> None:
    with transaction(identity) as db:
        require(db, space, capability)


@router.get("")
async def tools(space: UUID, identity: Identity) -> list[dict[str, object]]:
    await asyncio.to_thread(authorize, identity, space)
    return await discover(identity, space)


@router.post("/{server}/{name}")
async def call(
    space: UUID, server: ServerName, name: str, body: Call, identity: Identity
) -> Outcome:
    await asyncio.to_thread(authorize, identity, space)
    result = await invoke(identity, space, server, name, body.arguments)
    if result is None:
        raise HTTPException(503, "Tool unavailable or rate limit reached")
    return result


@router.get("/audit")
def audit(space: UUID, db: DB) -> list[dict[str, object]]:
    require(db, space, "tools:audit_read")
    return [
        dict(row)
        for row in db.execute(
            text("""
      SELECT id,actor_id,server,tool,started_at,finished_at,status,row_count
      FROM identity.mcp_calls WHERE workspace_id=:w ORDER BY started_at DESC,id LIMIT 100
    """),
            {"w": space},
        ).mappings()
    ]
