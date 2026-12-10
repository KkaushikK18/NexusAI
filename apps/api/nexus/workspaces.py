import os
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import make_url

from nexus import workspace_service as service
from nexus.auth import principal

router = APIRouter(prefix="/api/v1")
Role = Literal["viewer", "analyst", "operator", "administrator"]


class SpaceName(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]


class MemberRole(BaseModel):
    role: Role


@lru_cache(maxsize=1)
def engine() -> Engine:
    url = make_url(os.environ["NEXUS_RUNTIME_URL"]).set(drivername="postgresql+psycopg")
    return create_engine(
        url,
        pool_size=3,
        max_overflow=1,
        pool_pre_ping=True,
        pool_timeout=5,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 3,
            "options": "-c statement_timeout=5000 -c lock_timeout=3000",
        },
    )


def session(
    identity: Annotated[tuple[str, str], Depends(principal)],
) -> Iterator[Connection]:
    with engine().begin() as db:
        actor = db.scalar(
            text("SELECT identity.resolve_user(:i,:s)"),
            {"i": identity[0], "s": identity[1]},
        )
        db.execute(
            text("SELECT set_config('nexus.actor',:id,true)"), {"id": str(actor)}
        )
        yield db


DB = Annotated[Connection, Depends(session, scope="function")]


@router.get("/me")
def account(db: DB) -> dict[str, str]:
    return service.account(db)


@router.post("/workspaces", status_code=201)
def create_space(body: SpaceName, db: DB) -> dict[str, str]:
    return service.create_space(body.name, db)


@router.get("/workspaces")
def spaces(db: DB) -> list[dict[str, object]]:
    return service.spaces(db)


@router.patch("/workspaces/{space}")
def rename(space: UUID, body: SpaceName, db: DB) -> dict[str, str]:
    return service.rename(space, body.name, db)


@router.put("/workspaces/{space}/members/{user}")
def membership(space: UUID, user: UUID, body: MemberRole, db: DB) -> dict[str, str]:
    return service.membership(space, user, body.role, db)


@router.delete("/workspaces/{space}/members/{user}", status_code=204)
def revoke(space: UUID, user: UUID, db: DB) -> None:
    service.revoke(space, user, db)


@router.get("/workspaces/{space}/sales")
def sales(space: UUID, db: DB) -> list[dict[str, object]]:
    return service.sales(space, db)
