from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from nexus.knowledge.retrieval import excerpt, search
from nexus.llm.ledger import transaction
from nexus.workspace_service import WorkspaceError, require, sales


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SearchArgs(Arguments):
    query: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)
    ]


class SalesArgs(Arguments):
    months: int = Field(default=6, ge=1, le=12)


@dataclass(frozen=True)
class Tool:
    description: str
    permission: str
    arguments: type[Arguments]
    read: Callable[[Connection, UUID, Arguments], list[dict[str, object]]]


def read_sales(
    db: Connection, workspace: UUID, args: Arguments
) -> list[dict[str, object]]:
    assert isinstance(args, SalesArgs)
    return sales(workspace, db)[-args.months :]


def read_documents(
    db: Connection, workspace: UUID, args: Arguments
) -> list[dict[str, object]]:
    assert isinstance(args, SearchArgs)
    hits, _, _ = search(db, workspace, args.query, k=2)
    return [
        {
            "document": h.name,
            "document_id": h.document_id,
            "passage": h.ordinal,
            "location": h.location,
            "excerpt": excerpt(h.body, args.query)[:250],
        }
        for h in hits
    ]


REGISTRY = {
    "monthly_sales": Tool(
        "Read recent approved months of gross sales in USD cents and order counts. months is an integer from 1 to 12.",
        "tools:execute_read",
        SalesArgs,
        read_sales,
    ),
    "search_documents": Tool(
        "Find up to two workspace passages. query is a string of 3 to 300 characters.",
        "knowledge:read",
        SearchArgs,
        read_documents,
    ),
}
Identity = tuple[str, str]


def available(identity: Identity, workspace: UUID) -> dict[str, str]:
    with transaction(identity) as db:
        require(db, workspace, "llm:generate")
        return {
            name: tool.description
            for name, tool in REGISTRY.items()
            if db.scalar(
                text("SELECT identity.allowed(:w,:p)"),
                {"w": workspace, "p": tool.permission},
            )
        }


def execute(
    identity: Identity, workspace: UUID, name: str, arguments: str
) -> tuple[str, list[dict[str, object]]]:
    tool = REGISTRY.get(name)
    if tool is None:
        return "denied", []
    try:
        parsed = tool.arguments.model_validate_json(arguments)
    except ValidationError:
        return "invalid_arguments", []
    try:
        with transaction(identity) as db:
            db.execute(text("SET LOCAL statement_timeout = '2500ms'"))
            require(db, workspace, "llm:generate")
            require(db, workspace, tool.permission)
            rows = tool.read(db, workspace, parsed)
            return ("ok" if rows else "no_evidence"), rows
    except WorkspaceError:
        return "denied", []
    except SQLAlchemyError:
        return "tool_failed", []
