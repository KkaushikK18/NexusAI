from alembic import op

revision = "013"
down_revision = "012"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE knowledge.pages (
        workspace_id uuid, document_id uuid, page integer CHECK(page>0),
        preview bytea NOT NULL CHECK(octet_length(preview)<=262144),
        width integer NOT NULL, height integer NOT NULL,
        regions jsonb NOT NULL,
        PRIMARY KEY(workspace_id,document_id,page),
        FOREIGN KEY(workspace_id,document_id)
          REFERENCES knowledge.documents(workspace_id,id) ON DELETE CASCADE
    );
    ALTER TABLE knowledge.pages ENABLE ROW LEVEL SECURITY;
    CREATE POLICY page_read ON knowledge.pages FOR SELECT
        USING(identity.allowed(workspace_id,'knowledge:read'));
    GRANT SELECT ON knowledge.pages TO nexus_runtime;
    ALTER TABLE knowledge.chunks ADD COLUMN page integer;
    ALTER TABLE knowledge.chunks ADD COLUMN modality text NOT NULL DEFAULT 'text'
        CHECK(modality IN ('text','table','ocr','figure'));
    """)


def downgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge.chunks DROP COLUMN modality,DROP COLUMN page; DROP TABLE knowledge.pages;"
    )
