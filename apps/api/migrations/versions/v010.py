from alembic import op

revision = "010"
down_revision = "009"


def upgrade() -> None:
    op.execute("""
    CREATE SCHEMA memory;
    GRANT USAGE ON SCHEMA memory TO nexus_runtime;
    CREATE TABLE memory.entries (
      workspace_id uuid REFERENCES identity.workspaces, id uuid,
      owner_id uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      kind text NOT NULL CHECK(kind IN ('conversation','episodic','semantic','procedural')),
      shared boolean NOT NULL CHECK(NOT shared OR kind='procedural'),
      content text NOT NULL CHECK(length(content) BETWEEN 1 AND 1800),
      provenance text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      expires_at timestamptz NOT NULL,
      invalidated_at timestamptz,
      PRIMARY KEY(workspace_id,id)
    );
    CREATE INDEX memory_recent ON memory.entries(workspace_id,created_at DESC,id);
    ALTER TABLE memory.entries ENABLE ROW LEVEL SECURITY;
    CREATE POLICY memory_read ON memory.entries FOR SELECT USING
      (identity.allowed(workspace_id,'llm:generate') AND (shared OR owner_id=identity.actor()));
    CREATE POLICY memory_write ON memory.entries FOR ALL USING
      (identity.allowed(workspace_id,'llm:generate') AND
       ((NOT shared AND owner_id=identity.actor()) OR (shared AND identity.allowed(workspace_id,'workspace:admin'))))
      WITH CHECK(identity.allowed(workspace_id,'llm:generate') AND owner_id=identity.actor()
        AND (NOT shared OR identity.allowed(workspace_id,'workspace:admin')));
    GRANT SELECT, DELETE ON memory.entries TO nexus_runtime;
    GRANT INSERT(workspace_id,id,kind,shared,content,provenance,expires_at),
      UPDATE(invalidated_at) ON memory.entries TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA memory CASCADE")
