from alembic import op

revision = "003"
down_revision = "002"


def upgrade() -> None:
    op.execute("""
    CREATE EXTENSION IF NOT EXISTS vector;
    CREATE SCHEMA knowledge;
    GRANT USAGE ON SCHEMA knowledge TO nexus_runtime;
    INSERT INTO identity.permissions VALUES ('knowledge:read'),('knowledge:write');
    INSERT INTO identity.role_permissions SELECT name,'knowledge:read' FROM identity.roles;
    INSERT INTO identity.role_permissions SELECT name,'knowledge:write' FROM identity.roles WHERE name IN ('operator','administrator');

    CREATE TABLE knowledge.documents (
      id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES identity.workspaces,
      name text NOT NULL, digest text NOT NULL, original bytea NOT NULL,
      uploaded_at timestamptz NOT NULL DEFAULT now(), state text NOT NULL DEFAULT 'queued'
        CHECK(state IN ('queued','ready','failed')),
      error text, parser_version integer NOT NULL DEFAULT 1, embedding_model text,
      UNIQUE(workspace_id,id), UNIQUE(workspace_id,digest)
    );
    CREATE TABLE knowledge.chunks (
      workspace_id uuid NOT NULL, document_id uuid NOT NULL, ordinal integer NOT NULL,
      location text NOT NULL, body text NOT NULL, embedding vector(384) NOT NULL,
      PRIMARY KEY(workspace_id,document_id,ordinal),
      FOREIGN KEY(workspace_id,document_id) REFERENCES knowledge.documents(workspace_id,id) ON DELETE CASCADE
    );
    CREATE INDEX documents_jobs ON knowledge.documents(uploaded_at) WHERE state='queued';
    ALTER TABLE knowledge.documents ENABLE ROW LEVEL SECURITY;
    ALTER TABLE knowledge.chunks ENABLE ROW LEVEL SECURITY;
    CREATE POLICY doc_read ON knowledge.documents FOR SELECT USING(identity.allowed(workspace_id,'knowledge:read'));
    CREATE POLICY doc_upload ON knowledge.documents FOR INSERT WITH CHECK(identity.allowed(workspace_id,'knowledge:write'));
    CREATE POLICY doc_delete ON knowledge.documents FOR DELETE USING(identity.allowed(workspace_id,'knowledge:write'));
    CREATE POLICY chunk_read ON knowledge.chunks FOR SELECT USING(identity.allowed(workspace_id,'knowledge:read'));
    GRANT SELECT(id,workspace_id,name,digest,uploaded_at,state,error,parser_version,embedding_model),
      INSERT(id,workspace_id,name,digest,original), DELETE ON knowledge.documents TO nexus_runtime;
    GRANT SELECT ON knowledge.chunks TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
    DROP SCHEMA knowledge CASCADE;
    DELETE FROM identity.role_permissions WHERE permission IN ('knowledge:read','knowledge:write');
    DELETE FROM identity.permissions WHERE name IN ('knowledge:read','knowledge:write');
    """)
