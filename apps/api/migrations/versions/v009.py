from alembic import op

revision = "009"
down_revision = "008"


def upgrade() -> None:
    op.execute("""
    CREATE SCHEMA research;
    GRANT USAGE ON SCHEMA research TO nexus_runtime;
    CREATE TABLE research.evidence (
      workspace_id uuid REFERENCES identity.workspaces, id text, record jsonb NOT NULL,
      PRIMARY KEY(workspace_id,id)
    );
    CREATE TABLE research.reports (
      workspace_id uuid REFERENCES identity.workspaces, id uuid, report jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(workspace_id,id)
    );
    CREATE INDEX research_recent ON research.reports(workspace_id,created_at DESC);
    """)
    for table in ("evidence", "reports"):
        op.execute(f"""
        ALTER TABLE research.{table} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY workspace_access ON research.{table} USING
          (identity.allowed(workspace_id,'knowledge:read') AND identity.allowed(workspace_id,'tools:execute_read'));
        GRANT INSERT,SELECT ON research.{table} TO nexus_runtime;
        """)


def downgrade() -> None:
    op.execute("DROP SCHEMA research CASCADE")
