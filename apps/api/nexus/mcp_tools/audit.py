import os
from uuid import UUID, uuid4

from sqlalchemy import text

from nexus.llm.contracts import GatewayError
from nexus.llm.ledger import transaction
from nexus.workspace_service import require


def begin(identity: tuple[str, str], workspace: UUID, server: str, name: str) -> UUID:
    call_id = uuid4()
    with transaction(identity) as db:
        require(db, workspace, "workspace:read")
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,1))"),
            {"key": str(workspace)},
        )
        count = db.scalar(
            text("""SELECT count(*) FROM identity.mcp_calls
           WHERE workspace_id=:w AND actor_id=identity.actor()
           AND started_at>now()-interval '1 minute'"""),
            {"w": workspace},
        )
        if count is not None and count >= int(
            os.getenv("NEXUS_TOOL_RATE_PER_MINUTE", "30")
        ):
            raise GatewayError(429, "tool_rate_limit")
        db.execute(
            text(
                "INSERT INTO identity.mcp_calls(id,workspace_id,server,tool) VALUES (:id,:w,:server,:tool)"
            ),
            {"id": call_id, "w": workspace, "server": server, "tool": name},
        )
    return call_id


def finish(identity: tuple[str, str], call_id: UUID, status: str, count: int) -> None:
    with transaction(identity) as db:
        db.execute(
            text("""UPDATE identity.mcp_calls SET status=:status,row_count=:count,finished_at=clock_timestamp()
          WHERE id=:id AND status='pending'"""),
            {"id": call_id, "status": status, "count": count},
        )
