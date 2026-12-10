import hashlib
import math
import re
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

FORMATS = {".txt", ".md", ".csv", ".pdf", ".jpg", ".jpeg", ".png"}
MAX_BYTES = 2 * 1024 * 1024
DIMENSIONS = 384
EMBEDDING_MODEL = "signed-word-hash-v1"
STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "in",
        "on",
        "is",
        "of",
        "to",
        "for",
        "and",
        "or",
        "by",
        "with",
        "what",
        "when",
        "who",
        "did",
        "how",
        "does",
        "do",
        "was",
        "were",
        "are",
        "be",
        "it",
        "its",
        "this",
        "that",
        "tell",
        "me",
        "about",
    ]
)


def embedding(value: str) -> list[float]:
    vector = [0.0] * DIMENSIONS
    for word in re.findall(r"[^\W_]+", value.casefold()):
        if word in STOP:
            continue
        digest = hashlib.blake2b(word.encode(), digest_size=4).digest()
        index = int.from_bytes(digest, "big") % DIMENSIONS
        vector[index] += 1 if digest[0] & 1 else -1
    norm = math.sqrt(sum(v * v for v in vector))
    return [v / norm for v in vector] if norm else vector


def parse(name: str, original: bytes) -> Iterator[tuple[str, str]]:
    if Path(name).suffix.lower() == ".pdf":
        try:
            pdf = PdfReader(BytesIO(original), strict=False)
            if pdf.is_encrypted or len(pdf.pages) > 40:
                raise ValueError("unsupported_pdf")
            for index, page in enumerate(pdf.pages, 1):
                yield f"Page {index}", page.extract_text() or ""
        except PyPdfError as exc:
            raise ValueError("invalid_pdf") from exc
    else:
        yield "Text", original.decode("utf-8-sig")


def chunks(name: str, original: bytes) -> Iterator[tuple[str, str]]:
    yield from split_passages(parse(name, original))


def split_passages(parts: Iterator[tuple[str, str]]) -> Iterator[tuple[str, str]]:
    count = 0
    for location, value in parts:
        if "\0" in value or len(value) > 250_000:
            raise ValueError("unsupported_text")
        words = re.findall(r"\S{1,120}", value)
        for start in range(0, len(words), 90):
            body = " ".join(words[start : start + 110])
            count += 1
            if count > 250:
                raise ValueError("too_many_passages")
            yield location, body
            if start + 110 >= len(words):
                break
    if not count:
        raise ValueError("no_text")
