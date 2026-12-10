from alembic import op

revision = "015"
down_revision = "014"


def upgrade() -> None:
    op.execute("""
    DO $$ BEGIN
      IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='nexus_ingest') THEN
        CREATE ROLE nexus_ingest NOLOGIN;
      END IF;
    END $$;
    GRANT USAGE ON SCHEMA knowledge TO nexus_ingest;
    GRANT SELECT(id,workspace_id,name,original,state,uploaded_at), UPDATE(state,error,parser_version,embedding_model)
      ON knowledge.documents TO nexus_ingest;
    CREATE POLICY worker_documents ON knowledge.documents FOR ALL TO nexus_ingest
      USING (state='queued') WITH CHECK (state IN ('ready','failed','queued'));
    """)
    for table in ("chunks", "pages"):
        op.execute(f"""
        GRANT SELECT(workspace_id,document_id), INSERT, DELETE ON knowledge.{table} TO nexus_ingest;
        CREATE POLICY worker_index ON knowledge.{table} FOR ALL TO nexus_ingest
          USING (EXISTS(SELECT FROM knowledge.documents d
            WHERE (d.workspace_id,d.id)=({table}.workspace_id,{table}.document_id)
              AND d.state='queued'))
          WITH CHECK (EXISTS(SELECT FROM knowledge.documents d
            WHERE (d.workspace_id,d.id)=({table}.workspace_id,{table}.document_id)
              AND d.state='queued'));
        """)
    op.execute("""
    CREATE POLICY source_permissions ON memory.entries AS RESTRICTIVE FOR SELECT TO nexus_runtime
      USING (kind NOT IN ('semantic','episodic') OR
        (identity.allowed(workspace_id,'knowledge:read') AND identity.allowed(workspace_id,'tools:execute_read')));
    """)


def downgrade() -> None:
    op.execute("""
    DROP POLICY source_permissions ON memory.entries;
    DROP POLICY worker_index ON knowledge.pages;
    DROP POLICY worker_index ON knowledge.chunks;
    DROP POLICY worker_documents ON knowledge.documents;
    REVOKE SELECT(id,workspace_id,name,original,state,uploaded_at),
      UPDATE(state,error,parser_version,embedding_model) ON knowledge.documents FROM nexus_ingest;
    REVOKE SELECT(workspace_id,document_id), INSERT, DELETE ON knowledge.pages,knowledge.chunks FROM nexus_ingest;
    REVOKE USAGE ON SCHEMA knowledge FROM nexus_ingest;
    """)
