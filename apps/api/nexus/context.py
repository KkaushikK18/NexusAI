"""Request-scoped selection and compression for agent prompts."""

import json
from collections.abc import Iterable
from typing import Literal

from typing_extensions import TypedDict

from nexus.knowledge.retrieval import terms

Strategy = Literal["full", "recent", "summary", "retrieval", "hybrid"]


class Item(TypedDict):
    id: str
    kind: str
    text: str


def encode(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))


def units(value: object) -> int:
    """Conservative UTF-8 byte allowance consistent with the gateway estimator."""
    return len(encode(value).encode())


def digest(text: str, objective: str, limit: int = 280) -> str:
    words = text.split()
    if len(" ".join(words)) <= limit:
        return " ".join(words)
    wanted = terms(objective)
    windows = [words[i : i + 28] for i in range(0, len(words), 21)]
    best = max(windows, key=lambda window: len(wanted & terms(" ".join(window))))
    result = " ".join(best)
    if len(result) > limit:
        result = result[:limit].rsplit(" ", 1)[0] or result[:limit]
    return "[excerpt] " + result


def select(
    items: Iterable[Item], objective: str, budget: int, strategy: Strategy = "hybrid"
) -> list[Item]:
    recent = list(items)
    wanted = terms(objective)
    ranked = [(len(wanted & terms(item["text"])), item) for item in recent]
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    if strategy == "recent":
        recent = recent[:4]
    elif strategy in ("retrieval", "hybrid"):
        matching = [item for score, item in ranked if score]
        recent = (
            matching
            if strategy == "retrieval"
            else [
                *matching,
                *(item for item in recent[:2] if item["kind"] == "conversation"),
            ]
        )
    selected: list[Item] = []
    seen = set()
    for item in recent:
        value = item["text"]
        if strategy in ("summary", "hybrid"):
            value = digest(value, objective if strategy == "hybrid" else "")
        normalized = " ".join(value.casefold().split())
        if normalized in seen:
            continue
        candidate = Item(id=item["id"], kind=item["kind"], text=value)
        if units([*selected, candidate]) <= budget:
            selected.append(candidate)
            seen.add(normalized)
    return selected


def compact_observations(
    observations: list[dict[str, object]], objective: str
) -> list[dict[str, object]]:
    seen: set[str] = set()
    result = []
    for item in reversed(observations):
        rows = item["rows"]
        if not isinstance(rows, list):
            continue
        compact = []
        for row in rows:
            key = encode([item["tool"], row])
            if key in seen:
                continue
            seen.add(key)
            compact.append(
                {
                    field: digest(value, objective) if isinstance(value, str) else value
                    for field, value in row.items()
                }
            )
        result.append({**item, "rows": compact})
    return list(reversed(result))
