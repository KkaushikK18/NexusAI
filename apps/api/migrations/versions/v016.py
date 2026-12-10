from alembic import op

revision = "016"
down_revision = "015"


def upgrade() -> None:
    op.execute("""
    ALTER POLICY doc_read ON knowledge.documents TO nexus_runtime;
    ALTER POLICY doc_upload ON knowledge.documents TO nexus_runtime;
    ALTER POLICY doc_delete ON knowledge.documents TO nexus_runtime;
    ALTER POLICY doc_requeue ON knowledge.documents TO nexus_runtime;
    ALTER POLICY chunk_read ON knowledge.chunks TO nexus_runtime;
    ALTER POLICY page_read ON knowledge.pages TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
    ALTER POLICY doc_read ON knowledge.documents TO PUBLIC;
    ALTER POLICY doc_upload ON knowledge.documents TO PUBLIC;
    ALTER POLICY doc_delete ON knowledge.documents TO PUBLIC;
    ALTER POLICY doc_requeue ON knowledge.documents TO PUBLIC;
    ALTER POLICY chunk_read ON knowledge.chunks TO PUBLIC;
    ALTER POLICY page_read ON knowledge.pages TO PUBLIC;
    """)
