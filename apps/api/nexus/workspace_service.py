from uuid import UUID, uuid4

from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError


class WorkspaceError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def require(db: Connection, space: UUID, capability: str) -> None:
    if not db.scalar(
        text("SELECT identity.allowed(:w,'workspace:read')"), {"w": space}
    ):
        raise WorkspaceError(404, "Workspace not found")
    if not db.scalar(
        text("SELECT identity.allowed(:w,:p)"), {"w": space, "p": capability}
    ):
        raise WorkspaceError(403, "Capability required")


def account(db: Connection) -> dict[str, str]:
    return {"user_id": str(db.scalar(text("SELECT identity.actor()")))}


def create_space(name: str, db: Connection) -> dict[str, str]:
    space = uuid4()
    db.execute(
        text(
            "INSERT INTO identity.workspaces(id,name,creator) VALUES(:id,:name,identity.actor())"
        ),
        {"id": space, "name": name},
    )
    db.execute(
        text(
            "INSERT INTO identity.workspace_members VALUES(:id,identity.actor(),'administrator')"
        ),
        {"id": space},
    )
    return {"id": str(space), "name": name}


def spaces(db: Connection) -> list[dict[str, object]]:
    return [
        dict(r)
        for r in db.execute(
            text(
                "SELECT w.id,w.name,m.role FROM identity.workspaces w JOIN identity.workspace_members m ON m.workspace_id=w.id WHERE m.user_id=identity.actor() ORDER BY w.created_at,w.id"
            )
        ).mappings()
    ]


def rename(space: UUID, name: str, db: Connection) -> dict[str, str]:
    require(db, space, "workspace:admin")
    db.execute(
        text("UPDATE identity.workspaces SET name=:name WHERE id=:w"),
        {"w": space, "name": name},
    )
    return {"id": str(space), "name": name}


def membership(space: UUID, user: UUID, role: str, db: Connection) -> dict[str, str]:
    require(db, space, "workspace:admin")
    if db.scalar(text("SELECT identity.is_creator(:w,:u)"), {"w": space, "u": user}):
        raise WorkspaceError(409, "Workspace creator retains administrator access")

    try:
        db.execute(
            text(
                "INSERT INTO identity.workspace_members VALUES(:w,:u,:r) ON CONFLICT(workspace_id,user_id) DO UPDATE SET role=excluded.role"
            ),
            {"w": space, "u": user, "r": role},
        )
    except IntegrityError as exc:
        raise WorkspaceError(422, "Unknown account") from exc
    return {"user_id": str(user), "role": role}


def revoke(space: UUID, user: UUID, db: Connection) -> None:
    require(db, space, "workspace:admin")
    if db.scalar(text("SELECT identity.is_creator(:w,:u)"), {"w": space, "u": user}):
        raise WorkspaceError(409, "Workspace creator retains administrator access")
    db.execute(
        text(
            "DELETE FROM identity.workspace_members WHERE workspace_id=:w AND user_id=:u"
        ),
        {"w": space, "u": user},
    )


def sales(space: UUID, db: Connection) -> list[dict[str, object]]:
    require(db, space, "tools:execute_read")
    return [
        dict(r)
        for r in db.execute(
            text(
                "SELECT month,orders,gross_cents FROM commerce.monthly_sales WHERE workspace_id=:w ORDER BY month"
            ),
            {"w": space},
        ).mappings()
    ]
