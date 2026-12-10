import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import Connection, text

from nexus.knowledge import rerank
from nexus.knowledge.index import EMBEDDING_MODEL, STOP, embedding

Variant = Literal["dense", "lexical", "hybrid", "reranked", "expanded", "corrective"]
VARIANTS: tuple[Variant, ...] = (
    "dense",
    "lexical",
    "hybrid",
    "reranked",
    "expanded",
    "corrective",
)
ALIASES = (
    ("refund", "return", "reimbursement"),
    ("delay", "late", "behind schedule"),
    ("warehouse", "fulfillment center"),
    ("replenishment", "restock", "resupply"),
    ("revenue", "sales", "gross receipts"),
    ("delivery", "shipment", "dispatch"),
)
SCOPE = """
 FROM knowledge.chunks c JOIN knowledge.documents d ON (d.workspace_id,d.id)=(c.workspace_id,c.document_id)
 WHERE c.workspace_id=:w AND d.state='ready'
 AND (CAST(:document AS uuid) IS NULL OR d.id=CAST(:document AS uuid))
"""
COLUMNS = "d.name,c.document_id,c.ordinal,c.location,c.body,c.page,c.modality"


@dataclass(frozen=True)
class Passage:
    name: str
    document_id: UUID
    ordinal: int
    location: str
    body: str
    page: int | None = None
    modality: str = "text"

    @property
    def key(self) -> tuple[UUID, int]:
        return self.document_id, self.ordinal


def terms(query: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", query.casefold())) - STOP


def expand(query: str) -> list[str]:
    lower = query.casefold()
    additions = [
        word
        for group in ALIASES
        if any(re.search(rf"\b{re.escape(alias)}s?\b", lower) for alias in group)
        for word in group
        if word not in lower
    ]
    focused = [
        part.strip()
        for part in re.split(r"\?|\band\b", query, flags=re.IGNORECASE)
        if len(terms(part)) >= 2
    ]
    return list(dict.fromkeys([*focused[:2], *additions[:6]]))


def search(
    db: Connection,
    workspace: UUID,
    query: str,
    variant: Variant = "hybrid",
    document: UUID | None = None,
    k: int = 4,
    candidates: int = 16,
) -> tuple[list[Passage], str, bool]:
    params = {
        "w": workspace,
        "document": document,
        "q": query,
        "vec": str(embedding(query)),
        "model": EMBEDDING_MODEL,
        "n": candidates,
    }
    distance = "c.embedding <=> CAST(:vec AS vector)"

    def run(sql: str, **values: object) -> list[Passage]:
        return [
            Passage(**row)
            for row in db.execute(text(sql), {**params, **values}).mappings()
        ]

    def lexical(q: str, broad: bool = False) -> list[Passage]:
        ts = (
            "to_tsquery('english',:q)"
            if broad
            else "websearch_to_tsquery('english',:q)"
        )
        if broad:
            q = " | ".join(sorted(terms(q)))
        if not q.strip():
            return []
        return run(
            f"SELECT {COLUMNS} {SCOPE} AND c.terms @@ {ts} ORDER BY ts_rank_cd(c.terms,{ts}) DESC,c.document_id,c.ordinal LIMIT :n",
            q=q,
        )

    dense = (
        []
        if variant == "lexical"
        else run(
            f"SELECT {COLUMNS} {SCOPE} AND d.embedding_model=:model AND ({distance})<=0.84 ORDER BY {distance},c.document_id,c.ordinal LIMIT :n"
        )
    )
    if variant == "dense":
        return dense[:k], "none", False
    exact = lexical(query)
    if variant == "lexical":
        return exact[:k], "none", False
    ranked = [dense, exact]
    alternatives = expand(query) if variant in {"expanded", "corrective"} else []
    for alternate in alternatives:
        alternatives_hits = lexical(alternate)
        if alternate.casefold() in {alias for group in ALIASES for alias in group}:
            anchors = terms(query) - terms(alternate)
            if anchors:
                alternatives_hits = [
                    hit for hit in alternatives_hits if anchors & terms(hit.body)
                ]
        if alternatives_hits not in ranked:
            ranked.append(alternatives_hits)
    repaired = variant == "corrective" and not any(ranked)
    if repaired:
        # A second pass relaxes the AND query, requiring at least two matching terms.
        query_terms = terms(query)
        ranked.append(
            [
                hit
                for hit in lexical(query, broad=True)
                if len(query_terms & terms(hit.body)) >= 2
            ]
        )
    fused: dict[tuple[UUID, int], float] = defaultdict(float)
    passages = {}
    for results in ranked:
        for rank, hit in enumerate(results, 1):
            fused[hit.key] += 1 / (60 + rank)
            passages[hit.key] = hit
    ordered = sorted(passages.values(), key=lambda hit: -fused[hit.key])[:candidates]
    method = "none"
    if ordered and variant in {"reranked", "expanded", "corrective"}:
        logits = rerank.scores(query, [hit.body for hit in ordered])
        if logits is not None:
            ordered = [
                hit
                for _, hit in sorted(
                    zip(logits, ordered, strict=True), key=lambda item: -item[0]
                )
            ]
            method = "tinybert"
        else:
            question_terms = terms(query)
            ordered.sort(key=lambda hit: -len(question_terms & terms(hit.body)))
            method = "term-overlap"
    selected = ordered[:k]
    if variant == "corrective" and selected and len(selected) < k:
        # Use an adjacent child from the same document and page as additional context.
        first = selected[0]
        siblings = run(
            f"""SELECT {COLUMNS} {SCOPE} AND c.document_id=:primary_doc
            AND c.location=:location AND c.ordinal BETWEEN :ordinal-1 AND :ordinal+1
            AND c.ordinal<>:ordinal ORDER BY c.ordinal""",
            primary_doc=first.document_id,
            location=first.location,
            ordinal=first.ordinal,
        )
        known = {item.key for item in selected}
        selected.extend(item for item in siblings if item.key not in known)
    return selected[:k], method, repaired


def excerpt(body: str, query: str) -> str:
    words = body.split()
    if len(body) <= 360:
        return body
    wanted = terms(query + " " + " ".join(expand(query)))
    start = max(
        range(0, len(words), 12),
        key=lambda i: len(wanted & terms(" ".join(words[i : i + 42]))),
    )
    return " ".join(words[start : start + 42])[:360]
