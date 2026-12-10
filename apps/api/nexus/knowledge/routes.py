import asyncio
import hashlib
import json
from contextlib import aclosing
from pathlib import PurePosixPath
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, StringConstraints
from sqlalchemy import RowMapping, text

from nexus.knowledge.index import FORMATS, MAX_BYTES
from nexus.knowledge.retrieval import Passage, Variant, excerpt, search
from nexus.llm import ledger
from nexus.llm.contracts import Generation, GroundedAnswer
from nexus.llm.gateway import Run
from nexus.llm.providers import GeminiProvider
from nexus.llm.routes import Adapter, Identity, complete
from nexus.workspace_service import require
from nexus.workspaces import DB

router = APIRouter(prefix="/api/v1/workspaces/{space}/knowledge", tags=["Knowledge"])
SUMMARY = "id,name,state,error,uploaded_at,embedding_model"


class Question(BaseModel):
    variant: Variant = "hybrid"
    document_id: UUID | None = None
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


def require_queue_capacity(db: DB, space: UUID, digest: str | None = None) -> None:
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:queue, 0))"),
        {"queue": f"knowledge:{space}"},
    )
    active = db.scalar(
        text("""
        SELECT count(*) FROM knowledge.documents
        WHERE workspace_id=:w AND state='queued'
          AND (CAST(:digest AS text) IS NULL OR digest<>:digest)
    """),
        {"w": space, "digest": digest},
    )
    if active >= 20:
        # Retrying the same upload keeps its original accepted job.
        if digest and db.scalar(
            text(
                "SELECT 1 FROM knowledge.documents WHERE workspace_id=:w AND digest=:digest"
            ),
            {"w": space, "digest": digest},
        ):
            return
        raise HTTPException(
            429,
            "Document queue is full. Try again after indexing finishes.",
            headers={"Retry-After": "5"},
        )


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
        raise HTTPException(415, "Upload PDF, PNG, JPEG, Markdown, TXT or CSV")
    original = file.file.read(MAX_BYTES + 1)
    if not original or len(original) > MAX_BYTES:
        raise HTTPException(413, "Upload a nonempty file of up to 2 MiB")
    if PurePosixPath(name).suffix.lower() == ".pdf" and not original.startswith(
        b"%PDF-"
    ):
        raise HTTPException(415, "Invalid PDF signature")
    digest = hashlib.sha256(original).hexdigest()
    require_queue_capacity(db, space, digest)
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
    identity: tuple[str, str], space: UUID, body: Question
) -> tuple[list[dict[str, object]], dict[str, object]]:
    with ledger.transaction(identity) as db:
        require(db, space, "knowledge:read")
        require(db, space, "llm:generate")
        hits, method, repaired = search(
            db, space, body.question, body.variant, body.document_id
        )
    return citations(hits, body), {
        "variant": body.variant,
        "reranker": method,
        "corrective_pass": repaired,
    }


def citations(hits: list[Passage], body: Question) -> list[dict[str, object]]:
    return [
        {
            "source": i,
            "name": hit.name,
            "document_id": hit.document_id,
            "ordinal": hit.ordinal,
            "location": hit.location,
            "page": hit.page,
            "modality": hit.modality,
            "excerpt": hit.body[:360]
            if body.variant == "dense"
            else excerpt(hit.body, body.question),
        }
        for i, hit in enumerate(hits, 1)
    ]


@router.post("/ask")
async def ask(
    space: UUID, body: Question, identity: Identity, provider: Adapter
) -> dict[str, object]:
    hits, diagnostics = await asyncio.to_thread(retrieve, identity, space, body)
    empty: dict[str, object] = {
        "answer": "I couldn’t find enough evidence in the ready workspace documents.",
        "citations": [],
        "retrieval": diagnostics,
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
        "retrieval": diagnostics,
    }


@router.post("/search")
def evidence_search(space: UUID, body: Question, db: DB) -> dict[str, object]:
    require(db, space, "knowledge:read")
    hits, method, repaired = search(
        db, space, body.question, body.variant, body.document_id
    )
    return {
        "citations": citations(hits, body),
        "retrieval": {
            "variant": body.variant,
            "reranker": method,
            "corrective_pass": repaired,
        },
    }


def page_data(space: UUID, doc: UUID, page: int, db: DB) -> RowMapping:
    require(db, space, "knowledge:read")
    row = (
        db.execute(
            text("""
        SELECT d.name,p.preview,p.regions,p.width,p.height
        FROM knowledge.pages p JOIN knowledge.documents d ON (p.workspace_id,p.document_id)=(d.workspace_id,d.id)
        WHERE p.workspace_id=:w AND p.document_id=:doc AND p.page=:page AND d.state='ready'
    """),
            {"w": space, "doc": doc, "page": page},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Page preview not found.")
    return row


@router.get("/documents/{doc}/pages")
def page_list(space: UUID, doc: UUID, db: DB) -> list[int]:
    require(db, space, "knowledge:read")
    return list(
        db.execute(
            text("""
        SELECT p.page FROM knowledge.pages p JOIN knowledge.documents d ON (p.workspace_id,p.document_id)=(d.workspace_id,d.id)
        WHERE p.workspace_id=:w AND p.document_id=:doc AND d.state='ready' ORDER BY p.page
    """),
            {"w": space, "doc": doc},
        ).scalars()
    )


@router.get("/documents/{doc}/pages/{page}")
def page_metadata(space: UUID, doc: UUID, page: int, db: DB) -> dict[str, object]:
    row = page_data(space, doc, page, db)
    return {key: row[key] for key in ("name", "regions", "width", "height")}


@router.get("/documents/{doc}/pages/{page}/preview")
def page_preview(space: UUID, doc: UUID, page: int, db: DB) -> Response:
    row = page_data(space, doc, page, db)
    return Response(
        row["preview"],
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


class VisionQuestion(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ]
    send_to_gemini: Literal[True]


def vision_image(
    identity: tuple[str, str], space: UUID, doc: UUID, page: int
) -> tuple[str, bytes]:
    with ledger.transaction(identity) as db:
        require(db, space, "llm:generate")
        row = page_data(space, doc, page, db)
        return str(row["name"]), bytes(row["preview"])


@router.post("/documents/{doc}/pages/{page}/interpret")
async def interpret(
    space: UUID,
    doc: UUID,
    page: int,
    body: VisionQuestion,
    identity: Identity,
    provider: Adapter,
) -> dict[str, object]:
    name, image = await asyncio.to_thread(vision_image, identity, space, doc, page)
    if not isinstance(provider, GeminiProvider):
        raise HTTPException(503, "Gemini vision is unavailable.")
    run = await Run.start(
        identity,
        space,
        Generation(prompt="vision", objective=body.question, max_output_tokens=512),
        provider.with_image(image),
        max_attempts=1,
        input_overhead=4096,
    )
    async with aclosing(run.events()) as events:
        result = await anext(events)
    answer = GroundedAnswer.model_validate(result["result"])
    if set(answer.sources) != {1}:
        return {
            "answer": "The selected page did not establish an answer.",
            "citations": [],
        }
    return {
        "answer": answer.answer,
        "citations": [
            {
                "source": 1,
                "name": name,
                "document_id": doc,
                "page": page,
                "modality": "vision",
            }
        ],
        "provider": result["provider"],
        "usage": result["usage"],
        "verification": "Model interpretation. Check the cited page.",
    }


@router.post("/documents/{doc}/reindex", status_code=202)
def reindex(space: UUID, doc: UUID, db: DB) -> dict[str, str]:
    require(db, space, "knowledge:write")
    status = db.scalar(
        text("SELECT state FROM knowledge.documents WHERE workspace_id=:w AND id=:doc"),
        {"w": space, "doc": doc},
    )
    if status == "queued":
        return {"state": "queued"}
    if status is None:
        raise HTTPException(404, "Document not found.")
    require_queue_capacity(db, space)
    if (
        db.scalar(
            text("""
        UPDATE knowledge.documents SET state='queued',error=NULL
        WHERE workspace_id=:w AND id=:doc RETURNING id
    """),
            {"w": space, "doc": doc},
        )
        is None
    ):
        raise HTTPException(404, "Document not found.")
    return {"state": "queued"}
