from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Connection, text

from nexus.agents.tools import Identity
from nexus.llm.ledger import transaction
from nexus.orchestration.plan import State
from nexus.workspace_service import WorkspaceError, require

TERMINAL = {"completed", "partial", "failed", "cancelled"}
RESULT = "id,state,status,revision,created_at,updated_at"


def checkpoint(db: Connection, workspace: UUID, run: UUID) -> None:
    db.execute(
        text("""
       INSERT INTO workflow.checkpoints(workspace_id,run_id,revision,state,status)
       SELECT workspace_id,id,revision,state,status FROM workflow.runs WHERE workspace_id=:w AND id=:id
    """),
        {"w": workspace, "id": run},
    )


def start(
    identity: Identity, workspace: UUID, state: State, run: UUID
) -> dict[str, Any]:
    with transaction(identity) as db:
        require(db, workspace, "llm:generate")
        created = db.scalar(
            text("""
           INSERT INTO workflow.runs(id,workspace_id,state) VALUES(:id,:w,CAST(:state AS jsonb))
           ON CONFLICT(id) DO NOTHING RETURNING id
        """),
            {"w": workspace, "id": run, "state": state.model_dump_json()},
        )
        if created:
            checkpoint(db, workspace, run)
        record = get(db, workspace, run)
        if (
            record["state"]["objective"] != state.objective
            or record["state"]["mode"] != state.mode
        ):
            raise WorkspaceError(409, "Investigation ID is already in use")
        return record


def get(db: Connection, workspace: UUID, run: UUID) -> dict[str, Any]:
    row = (
        db.execute(
            text(
                f"SELECT {RESULT} FROM workflow.runs WHERE workspace_id=:w AND id=:id"
            ),
            {"w": workspace, "id": run},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise WorkspaceError(404, "Investigation not found")
    return dict(row)


def claim(
    identity: Identity, workspace: UUID, run: UUID, revision: int
) -> tuple[UUID | None, dict[str, Any]]:
    lease = uuid4()
    with transaction(identity) as db:
        require(db, workspace, "llm:generate")
        params = {"w": workspace, "id": run, "lease": lease, "revision": revision}
        row = (
            db.execute(
                text(f"""
          UPDATE workflow.runs SET status='running',lease=:lease,lease_until=clock_timestamp()+interval '45 seconds',
             updated_at=clock_timestamp()
          WHERE workspace_id=:w AND id=:id AND revision=:revision AND (status='ready' OR (status='running' AND lease_until<clock_timestamp()))
          RETURNING {RESULT}
        """),
                params,
            )
            .mappings()
            .first()
        )
        if row is not None:
            return lease, dict(row)
        current = get(db, workspace, run)
        if current["revision"] == revision and current["status"] not in TERMINAL:
            raise WorkspaceError(409, "Another request is advancing this investigation")
        return None, current


def save(
    identity: Identity,
    workspace: UUID,
    run: UUID,
    lease: UUID,
    state: State,
    status: str,
) -> dict[str, Any]:
    with transaction(identity) as db:
        require(db, workspace, "llm:generate")
        changed = db.scalar(
            text("""
          UPDATE workflow.runs SET state=CAST(:state AS jsonb),status=:status,revision=revision+1,
             lease=NULL,lease_until=NULL,updated_at=clock_timestamp()
          WHERE workspace_id=:w AND id=:id AND lease=:lease AND status='running' RETURNING id
        """),
            {
                "w": workspace,
                "id": run,
                "lease": lease,
                "state": state.model_dump_json(),
                "status": status,
            },
        )
        if changed:
            checkpoint(db, workspace, run)
        return get(db, workspace, run)


def release(identity: Identity, workspace: UUID, run: UUID, lease: UUID) -> None:
    with transaction(identity) as db:
        db.execute(
            text("""
          UPDATE workflow.runs SET status='ready',lease=NULL,lease_until=NULL,updated_at=clock_timestamp()
          WHERE workspace_id=:w AND id=:id AND lease=:lease AND status='running'
        """),
            {"w": workspace, "id": run, "lease": lease},
        )


def cancel(db: Connection, workspace: UUID, run: UUID) -> dict[str, Any]:
    changed = db.scalar(
        text("""
      UPDATE workflow.runs SET status='cancelled',revision=revision+1,lease=NULL,lease_until=NULL,
      updated_at=clock_timestamp() WHERE workspace_id=:w AND id=:id AND status IN ('ready','running') RETURNING id
    """),
        {"w": workspace, "id": run},
    )
    if changed:
        checkpoint(db, workspace, run)
    return get(db, workspace, run)
