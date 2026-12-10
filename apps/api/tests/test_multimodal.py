import os
from collections.abc import AsyncGenerator
from io import BytesIO

import psycopg
import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]
from test_enterprise import api, database, headers  # noqa: F401

from nexus.knowledge.worker import process
from nexus.llm.contracts import Generation, Prompt, Usage
from nexus.llm.providers import GeminiProvider, MockProvider, configured
from nexus.main import app


def fixture_pdf() -> bytes:
    buffer = BytesIO()
    pdf = Canvas(buffer, pagesize=(600, 700), invariant=True)
    image = Image.new("RGB", (1100, 600), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (45, 100),
        "West replenishment inspection",
        font=ImageFont.load_default(size=46),
        fill="black",
    )
    draw.text(
        (45, 190),
        "Dispatch reference CEDAR 7812",
        font=ImageFont.load_default(size=49),
        fill="black",
    )
    pdf.drawImage(ImageReader(image), 28, 300, width=544, height=300)
    pdf.showPage()
    for x in (45, 210, 420):
        pdf.line(x, 510, x, 600)
    for y in (510, 550, 600):
        pdf.line(45, y, 420, y)
    pdf.drawString(60, 578, "Warehouse")
    pdf.drawString(220, 578, "Delayed shipments")
    pdf.drawString(60, 528, "Sequoia terminal")
    pdf.drawString(220, 528, "47")
    pdf.showPage()
    pdf.drawString(50, 615, "Figure 3: Juniper fill rate chart")
    pdf.line(50, 330, 50, 580)
    pdf.line(50, 330, 500, 330)
    pdf.rect(110, 330, 50, 130, fill=1)
    pdf.rect(220, 330, 50, 190, fill=1)
    pdf.drawString(110, 305, "March")
    pdf.drawString(220, 305, "April")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


@pytest.mark.usefixtures("database")
def test_multimodal_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    owner, other = headers("visual-owner"), headers("visual-outsider")
    root = "/api/v1/workspaces"
    space = api.post(root, headers=owner, json={"name": "Visual evidence"}).json()["id"]
    base = f"{root}/{space}/knowledge"
    upload = api.post(
        base + "/documents",
        headers=owner,
        files={"file": ("operations.pdf", fixture_pdf())},
    )
    assert upload.status_code == 202
    doc = upload.json()["id"]
    page = f"{base}/documents/{doc}/pages"
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        assert process(conn)
    assert api.get(page, headers=owner).json() == [1, 2, 3]
    for query, number, mode in (
        ("CEDAR 7812", 1, "ocr"),
        ("Sequoia terminal 47", 2, "table"),
        ("Juniper fill rate chart", 3, "figure"),
    ):
        response = api.post(base + "/search", headers=owner, json={"question": query})
        assert response.status_code == 200
        assert any(
            c["page"] == number and c["modality"] == mode
            for c in response.json()["citations"]
        )
    meta = api.get(page + "/1", headers=owner).json()
    assert any("7812" in region["text"] for region in meta["regions"])
    assert all(
        0 <= coordinate <= 1
        for region in meta["regions"]
        for coordinate in region["box"]
    )
    preview = api.get(page + "/3/preview", headers=owner)
    assert preview.headers["content-type"] == "image/jpeg"
    assert preview.content.startswith(b"\xff\xd8")
    assert api.get(page + "/3/preview", headers=other).status_code == 404

    class VisionProbe(GeminiProvider):
        def with_image(self, image: bytes) -> GeminiProvider:
            assert image == preview.content
            return self

        async def stream(
            self, request: Generation, prompt: Prompt
        ) -> AsyncGenerator[str | Usage]:
            assert request.prompt == "vision"
            yield '{"answer":"April is higher.","sources":[1]}'
            yield Usage(145, 25, "provider")

    endpoint = page + "/3/interpret"
    monkeypatch.setitem(
        app.dependency_overrides,
        configured,
        lambda: VisionProbe(MockProvider.model, "test"),
    )
    question = {"question": "Which bar is higher?"}
    assert api.post(endpoint, headers=owner, json=question).status_code == 422
    response = api.post(
        endpoint, headers=owner, json={**question, "send_to_gemini": True}
    )
    assert response.status_code == 200
    assert response.json()["citations"][0]["page"] == 3
    assert (
        api.post(
            endpoint, headers=other, json={**question, "send_to_gemini": True}
        ).status_code
        == 404
    )

    assert api.post(f"{base}/documents/{doc}/reindex", headers=owner).status_code == 202
    assert api.get(page + "/3/preview", headers=owner).status_code == 404
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        assert process(conn)
    assert api.get(page, headers=owner).json() == [1, 2, 3]
    assert api.delete(f"{base}/documents/{doc}", headers=owner).status_code == 204
    assert api.get(page + "/3/preview", headers=owner).status_code == 404


@pytest.mark.usefixtures("database")
def test_image_and_csv_artifacts() -> None:
    owner = headers("image-owner")
    root = "/api/v1/workspaces"
    space = api.post(root, headers=owner, json={"name": "Photo and table"}).json()["id"]
    base = f"{root}/{space}/knowledge"
    photo = Image.new("RGB", (900, 400), "white")
    ImageDraw.Draw(photo).text(
        (40, 100),
        "Quartz crate label 4082",
        font=ImageFont.load_default(size=54),
        fill="black",
    )
    image = BytesIO()
    photo.save(image, format="PNG")
    image_id = api.post(
        base + "/documents",
        headers=owner,
        files={"file": ("quartz.png", image.getvalue())},
    ).json()["id"]
    csv_id = api.post(
        base + "/documents",
        headers=owner,
        files={"file": ("counts.csv", b"Item,Count\nMarmot,42\n")},
    ).json()["id"]
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        assert process(conn)
        assert process(conn)
    for doc, query, mode, location in (
        (image_id, "Quartz 4082", "ocr", "Page 1"),
        (csv_id, "Marmot 42", "table", "CSV row 2"),
    ):
        response = api.post(
            base + "/search",
            headers=owner,
            json={"question": query, "document_id": doc},
        )
        assert response.status_code == 200
        assert any(
            c["modality"] == mode and c["location"].startswith(location)
            for c in response.json()["citations"]
        )
