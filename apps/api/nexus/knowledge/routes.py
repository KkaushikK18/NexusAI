import asyncio
import hashlib
import json
from pathlib import PurePosixPath
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text

from nexus.knowledge.index import EMBEDDING_MODEL, FORMATS, MAX_BYTES, embedding
from nexus.llm import ledger
from nexus.llm.contracts import Generation
from nexus.llm.routes import Adapter, Identity, complete
from nexus.workspace_service import require
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces/{space}/knowledge", tags=["Knowledge"])
SUMMARY = "id,name,state,error,uploaded_at,embedding_model"


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ]


@router.get("/documents")
def list_docs(space: UUID, db: DB) -> list[dict[str, object]]:
    require(db, space, "knowledge:read")
    return [
        dict(r)
        for r in db.execute(
            text(
                f"SELECT {SUMMARY} FROM knowledge.documents WHERE workspace_id=:w ORDER BY uploaded_at DESC,id LIMIT 100"
            ),
            {"w": space},
        ).mappings()
    ]


@router.post("/documents", status_code=202)
def upload(space: UUID, file: UploadFile, db: DB) -> dict[str, object]:
    require(db, space, "knowledge:write")
    name = PurePosixPath((file.filename or "").replace("\\", "/")).name
    if (
        not name
        or len(name) > 200
        or any(ord(c) < 32 for c in name)
        or PurePosixPath(name).suffix.lower() not in FORMATS
    ):
        raise HTTPException(415, "Upload PDF, Markdown, TXT or CSV")
    original = file.file.read(MAX_BYTES + 1)
    if not original or len(original) > MAX_BYTES:
        raise HTTPException(413, "Upload a nonempty file of up to 2 MiB")
    if PurePosixPath(name).suffix.lower() == ".pdf" and not original.startswith(
        b"%PDF-"
    ):
        raise HTTPException(415, "Invalid PDF signature")
    digest = hashlib.sha256(original).hexdigest()
    row = (
        db.execute(
            text(f"""
      INSERT INTO knowledge.documents(id,workspace_id,name,digest,original) VALUES(:id,:w,:name,:hash,:body)
      ON CONFLICT(workspace_id,digest) DO NOTHING RETURNING {SUMMARY}
    """),
            {"id": uuid4(), "w": space, "name": name, "hash": digest, "body": original},
        )
        .mappings()
        .first()
    )
    if row is None:
        row = (
            db.execute(
                text(
                    f"SELECT {SUMMARY} FROM knowledge.documents WHERE workspace_id=:w AND digest=:hash"
                ),
                {"w": space, "hash": digest},
            )
            .mappings()
            .one()
        )
    return dict(row)


@router.delete("/documents/{doc}", status_code=204)
def remove(space: UUID, doc: UUID, db: DB) -> None:
    require(db, space, "knowledge:write")
    if (
        db.scalar(
            text(
                "DELETE FROM knowledge.documents WHERE workspace_id=:w AND id=:d RETURNING id"
            ),
            {"w": space, "d": doc},
        )
        is None
    ):
        raise HTTPException(404, "Document not found")


def retrieve(
    identity: tuple[str, str], space: UUID, question: str
) -> list[dict[str, object]]:
    with ledger.transaction(identity) as db:
        require(db, space, "knowledge:read")
        require(db, space, "llm:generate")
        rows = db.execute(
            text("""
          SELECT d.name,c.document_id,c.ordinal,c.location,left(c.body,360) AS excerpt
          FROM knowledge.chunks c JOIN knowledge.documents d ON (d.workspace_id,d.id)=(c.workspace_id,c.document_id)
          WHERE c.workspace_id=:w AND d.state='ready' AND d.embedding_model=:model
          AND (c.embedding <=> CAST(:query AS vector)) <= 0.84
          ORDER BY c.embedding <=> CAST(:query AS vector),c.document_id,c.ordinal LIMIT 4
        """),
            {"w": space, "model": EMBEDDING_MODEL, "query": str(embedding(question))},
        ).mappings()
        return [{"source": i, **dict(row)} for i, row in enumerate(rows, 1)]


@router.post("/ask")
async def ask(
    space: UUID, body: Question, identity: Identity, provider: Adapter
) -> dict[str, object]:
    hits = await asyncio.to_thread(retrieve, identity, space, body.question)
    empty: dict[str, object] = {
        "answer": "I couldn’t find enough evidence in the ready workspace documents.",
        "citations": [],
    }
    if not hits:
        return empty
    context = json.dumps(
        {
            "question": body.question,
            "passages": [
                {"source": row["source"], "excerpt": row["excerpt"]} for row in hits
            ],
        },
        ensure_ascii=False,
    )
    response = await complete(
        space,
        Generation(prompt="grounded", objective=context, max_output_tokens=512),
        identity,
        provider,
    )
    result = response["result"]
    assert isinstance(result, dict)
    cited = result["sources"]
    if not cited or not set(cited).issubset({row["source"] for row in hits}):
        return empty
    return {
        "answer": result["answer"],
        "citations": [row for row in hits if row["source"] in cited],
        "provider": response["provider"],
    }
