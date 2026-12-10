import csv
import os
import time
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from PIL import Image
from psycopg.types.json import Jsonb

from nexus.knowledge.index import EMBEDDING_MODEL, chunks, embedding, split_passages
from nexus.knowledge.visual import IMAGES, csv_rows, pages


def process(connection: psycopg.Connection[tuple[object, ...]]) -> bool:
    with connection.transaction():
        row = connection.execute("""
          SELECT id,workspace_id,name,original FROM knowledge.documents
          WHERE state='queued' ORDER BY uploaded_at,id FOR UPDATE SKIP LOCKED LIMIT 1
        """).fetchone()
        if row is None:
            return False
        doc, space, name, original = row
        assert isinstance(name, str) and isinstance(original, bytes)
        try:
            records: list[tuple[str, str, int | None, str]] = []
            previews = []
            suffix = Path(name).suffix.lower()
            if suffix == ".pdf" or suffix in IMAGES:
                for page in pages(name, original):
                    previews.append(
                        (
                            space,
                            doc,
                            page.number,
                            page.preview,
                            page.width,
                            page.height,
                            Jsonb(page.regions),
                        )
                    )
                    for location, mode, value in page.passages:
                        if value.strip():
                            records.extend(
                                (loc, body, page.number, mode)
                                for loc, body in split_passages(
                                    iter([(location, value)])
                                )
                            )
                    if len(records) > 250:
                        raise ValueError("too_many_passages")
            elif suffix == ".csv":
                records.extend(
                    (loc, body, None, "table")
                    for loc, body in split_passages(csv_rows(original))
                )
            else:
                records.extend(
                    (loc, body, None, "text") for loc, body in chunks(name, original)
                )
            if not records and not previews:
                raise ValueError("no_evidence")
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            RecursionError,
            csv.Error,
            Image.DecompressionBombError,
        ):
            connection.execute(
                "SELECT knowledge.finish_ingest(%s,%s,false,NULL)",
                (space, doc),
            )
            return True
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM knowledge.pages WHERE workspace_id=%s AND document_id=%s",
                (space, doc),
            )
            cursor.execute(
                "DELETE FROM knowledge.chunks WHERE workspace_id=%s AND document_id=%s",
                (space, doc),
            )
            cursor.executemany(
                """
              INSERT INTO knowledge.chunks(workspace_id,document_id,ordinal,location,body,embedding,page,modality)
              VALUES (%s,%s,%s,%s,%s,%s::vector,%s,%s)
            """,
                [
                    (space, doc, i, loc, body, str(embedding(body)), page, mode)
                    for i, (loc, body, page, mode) in enumerate(records, 1)
                ],
            )
            cursor.executemany(
                """INSERT INTO knowledge.pages
                   (workspace_id,document_id,page,preview,width,height,regions)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                previews,
            )
        connection.execute(
            "SELECT knowledge.finish_ingest(%s,%s,true,%s)",
            (space, doc, EMBEDDING_MODEL),
        )
    return True


def main() -> None:
    settings = dotenv_values(Path(__file__).resolve().parents[4] / ".env.runtime")
    url = os.getenv("NEXUS_WORKER_URL") or settings.get("NEXUS_WORKER_URL")
    if not url:
        raise SystemExit("Set NEXUS_WORKER_URL or run the local credential bootstrap.")
    while True:
        try:
            with psycopg.connect(
                url,
                autocommit=True,
                connect_timeout=3,
                options="-c statement_timeout=5000 -c lock_timeout=3000",
            ) as connection:
                while True:
                    if not process(connection):
                        time.sleep(1)
        except psycopg.OperationalError:
            time.sleep(3)


if __name__ == "__main__":
    main()
