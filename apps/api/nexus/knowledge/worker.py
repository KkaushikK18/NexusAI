import os
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from nexus.knowledge.index import EMBEDDING_MODEL, chunks, embedding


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
            records = [
                (space, doc, i, location, body, str(embedding(body)))
                for i, (location, body) in enumerate(chunks(name, original), 1)
            ]
        except (ValueError, TypeError, KeyError, OSError, RecursionError):
            connection.execute(
                "UPDATE knowledge.documents SET state='failed',error='Could not extract supported text' WHERE id=%s",
                (doc,),
            )
            return True
        with connection.cursor() as cursor:
            cursor.executemany(
                """
              INSERT INTO knowledge.chunks(workspace_id,document_id,ordinal,location,body,embedding)
              VALUES (%s,%s,%s,%s,%s,%s::vector)
            """,
                records,
            )
        connection.execute(
            "UPDATE knowledge.documents SET state='ready',embedding_model=%s WHERE id=%s",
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
