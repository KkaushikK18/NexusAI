import csv
import os
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv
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
                "UPDATE knowledge.documents SET state='failed',error='Could not extract supported evidence' WHERE id=%s",
                (doc,),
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
            "UPDATE knowledge.documents SET state='ready',parser_version=2,embedding_model=%s WHERE id=%s",
            (EMBEDDING_MODEL, doc),
        )
    return True


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[4] / ".env")
    while True:
        try:
            with psycopg.connect(
                os.environ["DATABASE_URL"], autocommit=True
            ) as connection:
                while True:
                    if not process(connection):
                        time.sleep(1)
        except psycopg.OperationalError:
            time.sleep(3)


if __name__ == "__main__":
    main()
