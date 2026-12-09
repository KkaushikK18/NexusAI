from alembic import op

revision = "002"
down_revision = "001"


def upgrade() -> None:
    op.execute("""
    INSERT INTO identity.permissions VALUES ('llm:generate'),('usage:read');
    INSERT INTO identity.role_permissions
      SELECT name,'llm:generate' FROM identity.roles WHERE name <> 'viewer';
    INSERT INTO identity.role_permissions VALUES ('administrator','usage:read');
    CREATE TABLE identity.model_attempts (
      id uuid PRIMARY KEY, run_id uuid NOT NULL, workspace_id uuid NOT NULL REFERENCES identity.workspaces,
      actor_id uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      started_at timestamptz NOT NULL DEFAULT clock_timestamp(), provider text NOT NULL, model text NOT NULL,
      prompt text NOT NULL, version integer NOT NULL, reserved integer NOT NULL CHECK(reserved>0),
      charged integer NOT NULL CHECK(charged>=0), state text NOT NULL DEFAULT 'pending',
      input_tokens integer, output_tokens integer, estimated_usd numeric(18,9),
      source text NOT NULL DEFAULT 'reservation'
    );
    CREATE INDEX model_attempts_window ON identity.model_attempts(workspace_id,started_at);
    ALTER TABLE identity.model_attempts ENABLE ROW LEVEL SECURITY;
    CREATE POLICY attempt_read ON identity.model_attempts FOR SELECT USING(
      actor_id=identity.actor() OR identity.allowed(workspace_id,'llm:generate') OR identity.allowed(workspace_id,'usage:read'));
    CREATE POLICY attempt_create ON identity.model_attempts FOR INSERT WITH CHECK(
      actor_id=identity.actor() AND identity.allowed(workspace_id,'llm:generate'));
    CREATE POLICY attempt_finish ON identity.model_attempts FOR UPDATE USING(actor_id=identity.actor()) WITH CHECK(actor_id=identity.actor());
    GRANT SELECT,INSERT ON identity.model_attempts TO nexus_runtime;
    GRANT UPDATE(charged,state,input_tokens,output_tokens,estimated_usd,source) ON identity.model_attempts TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE identity.model_attempts")
    op.execute(
        "DELETE FROM identity.role_permissions WHERE permission IN ('llm:generate','usage:read')"
    )
    op.execute(
        "DELETE FROM identity.permissions WHERE name IN ('llm:generate','usage:read')"
    )
