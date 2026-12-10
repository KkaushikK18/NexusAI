"""Local visual extraction with bounded, inspectable page previews."""

import csv
import re
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass, field
from functools import lru_cache
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any, Literal

import pdfplumber
import pypdfium2 as pdfium  # type: ignore[import-untyped]
from pdfminer.pdfexceptions import PDFException
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR  # type: ignore[import-untyped]

Modality = Literal["text", "table", "ocr", "figure"]
IMAGES = {".jpg", ".jpeg", ".png"}


@dataclass
class Page:
    number: int
    preview: bytes
    width: int
    height: int
    regions: list[dict[str, object]] = field(default_factory=list)
    passages: list[tuple[str, Modality, str]] = field(default_factory=list)


@lru_cache(maxsize=1)
def reader() -> Any:
    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def recognize(image: Image.Image, page: Page) -> None:
    encoded = BytesIO()
    image.save(encoded, format="PNG")
    lines, _ = reader()(encoded.getvalue(), use_cls=False)
    corpus = []
    for box, value, score in (lines or [])[:160]:
        if score < 0.55 or not value.strip():
            continue
        bounds = [
            round(min(p[0] for p in box) / image.width, 4),
            round(min(p[1] for p in box) / image.height, 4),
            round(max(p[0] for p in box) / image.width, 4),
            round(max(p[1] for p in box) / image.height, 4),
        ]
        page.regions.append(
            {"text": value[:300], "confidence": round(float(score), 3), "box": bounds}
        )
        corpus.append(value)
    if corpus:
        page.passages.append((f"Page {page.number} · OCR", "ocr", "\n".join(corpus)))


def preview(image: Image.Image, number: int) -> Page:
    image = image.convert("RGB")
    image.thumbnail((1440, 1440))
    storage = BytesIO()
    image.save(storage, format="JPEG", quality=76, optimize=True)
    if storage.tell() > 262144:
        storage = BytesIO()
        image.thumbnail((960, 960))
        image.save(storage, format="JPEG", quality=62, optimize=True)
    if storage.tell() > 262144:
        raise ValueError("preview_limit")
    return Page(number, storage.getvalue(), image.width, image.height)


def pages(name: str, original: bytes) -> Iterator[Page]:
    suffix = Path(name).suffix.lower()
    if suffix in IMAGES:
        with Image.open(BytesIO(original), formats=("JPEG", "PNG")) as source:
            if source.width * source.height > 16_000_000:
                raise ValueError("image_pixel_limit")
            image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((1800, 1800))
        page = preview(image, 1)
        recognize(image, page)
        page.passages.append(("Page 1 · image", "figure", f"Image attachment {name}"))
        yield page
        return
    try:
        with (
            pdfium.PdfDocument(original) as pdf,
            pdfplumber.open(BytesIO(original)) as layout,
        ):
            if len(pdf) > 40:
                raise ValueError("page_limit")
            ocr_budget = 8
            for i, layout_page in enumerate(layout.pages):
                with (
                    closing(pdf[i]) as frame,
                    closing(
                        frame.render(scale=min(2.4, 1800 / max(frame.get_size())))
                    ) as bitmap,
                ):
                    image = bitmap.to_pil().convert("RGB")
                page = preview(image, i + 1)
                body = layout_page.extract_text() or ""
                if body.strip():
                    page.passages.append((f"Page {page.number}", "text", body))
                for number, table in enumerate(layout_page.extract_tables()[:8], 1):
                    heading, *rows = table
                    columns = [
                        cell or f"Column {col}" for col, cell in enumerate(heading, 1)
                    ]
                    for j, row in enumerate(rows[:40], 1):
                        value = " | ".join(
                            f"{column}: {cell}"
                            for column, cell in zip(columns, row, strict=True)
                            if cell
                        )
                        if value:
                            page.passages.append(
                                (
                                    f"Page {page.number} · table {number}, row {j}",
                                    "table",
                                    value,
                                )
                            )
                if layout_page.images or re.search(
                    r"\b(chart|figure|graph|axis|legend)\b", body, re.IGNORECASE
                ):
                    captions = [
                        line
                        for line in body.splitlines()
                        if re.search(
                            r"\b(chart|figure|graph|axis|legend)\b", line, re.IGNORECASE
                        )
                    ]
                    page.passages.append(
                        (
                            f"Page {page.number} · figure",
                            "figure",
                            " ".join(captions)[:1200]
                            or f"Figure or image on page {page.number} of {name}",
                        )
                    )
                if ocr_budget and (len(body.strip()) < 40 or layout_page.images):
                    recognize(image, page)
                    ocr_budget -= 1
                yield page
                layout_page.close()
    except (pdfium.PdfiumError, PDFException) as exc:
        raise ValueError("invalid_pdf") from exc


def csv_rows(original: bytes) -> Iterator[tuple[str, str]]:
    rows = csv.reader(StringIO(original.decode("utf-8-sig")))
    headers = next(rows, [])
    if any(headers):
        yield "CSV header", " | ".join(headers)
    for i, row in enumerate(rows, 2):
        if not row:
            continue
        text = " | ".join(
            f"{headers[j] if j < len(headers) else f'Column {j + 1}'}: {value}"
            for j, value in enumerate(row)
            if value
        )
        if text:
            yield f"CSV row {i}", text
