# Phase 12 multimodal intelligence

In **Workspace knowledge → Documents**, upload a PDF, PNG or JPEG. When indexing is ready, open **View pages**. Select an OCR line to highlight its bounding box on the source preview. Use **Reindex** on an existing PDF to generate visual evidence with the new parser. Markdown, TXT and CSV remain supported.

Under **Ask**, use **Find evidence locally** to retrieve passages without a model call. Citations identify the document, page, passage and modality. Table citations also identify a row. **Inspect on page** opens the corresponding preview. The existing grounded answer path can use extracted OCR and table passages.

The document worker parses native PDF text and grid tables. PDFium renders page previews, and RapidOCR runs locally on images and eligible PDF pages. OCR retains normalized line coordinates and confidence scores. Captions and labels identify figure evidence where available. The worker indexes text, OCR, table rows, and figure captions together for hybrid retrieval. It uses the existing lexical and text-vector indexes. Pixels are available in the authenticated preview and the optional Gemini path.

Use **Send this page to Gemini** from a selected preview to ask about its visual content, including a chart or image. The request explicitly authorizes sending a single JPEG preview and question. The gateway reserves text and image capacity and records provider usage. The response cites the page and labels the result as a model interpretation. The worker and local search perform no Gemini calls. Live Gemini image compatibility was not exercised. [Gemini OpenAI compatibility documentation](https://aistudio.google.com/docs/openai#image-understanding)

Uploads retain the 2 MiB limit. PDFs have a 40-page cap, OCR runs on at most eight eligible PDF pages, and raster inputs are capped at 16 megapixels. Preview access uses workspace authorization. Deleting a document removes its previews and index entries. A failed or queued document exposes no previews. Reindexing regenerates evidence from the same source bytes. Migrations 013 and 014 add page evidence and reindexing.

Grid-free or irregular PDF tables may only appear as text. Scanned tables appear as OCR lines rather than inferred cells. Figure discovery uses embedded image metadata and text cues. Search over figure evidence uses captions and OCR, and the optional model performs visual interpretation. The small fixture set does not establish accuracy on handwriting, dense scans, or arbitrary chart designs.

## Verification

An integration fixture includes a scanned dispatch reference, a PDF grid table and a vector chart on separate pages. Hybrid search retrieved all three on the expected page within the first four results. A second fixture checks standalone image OCR and CSV row retrieval. Integration checks cover a bounding box, preview access denial, reindexing, cascading deletion, and explicit Gemini consent with a mocked provider.

The live Next.js proxy served the workspace page and a JPEG preview. A temporary Meridian image was indexed by the running worker, its OCR reference was retrieved, and the fixture was removed. Manual browser interaction was not checked.

All 29 backend tests passed. Ruff lint and format, strict mypy, web checks and the production Next.js build passed. Migrations 013 and 014 are applied locally.
