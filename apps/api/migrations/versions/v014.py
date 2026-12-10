from alembic import op

revision = "014"
down_revision = "013"


def upgrade() -> None:
    op.execute("""
    CREATE POLICY doc_requeue ON knowledge.documents FOR UPDATE
      USING(identity.allowed(workspace_id,'knowledge:write'))
      WITH CHECK(identity.allowed(workspace_id,'knowledge:write') AND state='queued' AND error IS NULL);
    GRANT UPDATE(state,error) ON knowledge.documents TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
    REVOKE UPDATE(state,error) ON knowledge.documents FROM nexus_runtime;
    DROP POLICY doc_requeue ON knowledge.documents;
    """)
