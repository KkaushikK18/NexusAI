from alembic import op

revision = "017"
down_revision = "016"


def upgrade() -> None:
    op.execute("""
    ALTER POLICY worker_documents ON knowledge.documents WITH CHECK (state='queued');
    REVOKE UPDATE(error,parser_version,embedding_model) ON knowledge.documents FROM nexus_ingest;
    CREATE FUNCTION knowledge.finish_ingest(w uuid,d uuid,ready boolean,model text)
    RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
      UPDATE knowledge.documents SET
        state=CASE WHEN ready THEN 'ready' ELSE 'failed' END,
        error=CASE WHEN ready THEN NULL ELSE 'Could not extract supported evidence' END,
        embedding_model=CASE WHEN ready THEN model ELSE NULL END,
        parser_version=2
      WHERE workspace_id=w AND id=d AND state='queued'
    $$;
    REVOKE ALL ON FUNCTION knowledge.finish_ingest(uuid,uuid,boolean,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION knowledge.finish_ingest(uuid,uuid,boolean,text) TO nexus_ingest;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION knowledge.finish_ingest(uuid,uuid,boolean,text);
    GRANT UPDATE(error,parser_version,embedding_model) ON knowledge.documents TO nexus_ingest;
    ALTER POLICY worker_documents ON knowledge.documents
      WITH CHECK (state IN ('ready','failed','queued'));
    """)
