from alembic import op

revision = "006"
down_revision = "005"


def upgrade() -> None:
    op.execute("""
    CREATE SCHEMA workflow;
    GRANT USAGE ON SCHEMA workflow TO nexus_runtime;
    CREATE TABLE workflow.runs (
      id uuid PRIMARY KEY,
      workspace_id uuid NOT NULL REFERENCES identity.workspaces,
      owner_id uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      state jsonb NOT NULL,
      status text NOT NULL DEFAULT 'ready' CHECK(status IN ('ready','running','completed','partial','failed','cancelled')),
      revision integer NOT NULL DEFAULT 0,
      lease uuid, lease_until timestamptz,
      created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      UNIQUE(workspace_id,id)
    );
    CREATE INDEX workflow_runs_owner ON workflow.runs(workspace_id,owner_id,created_at DESC);
    ALTER TABLE workflow.runs ENABLE ROW LEVEL SECURITY;
    CREATE POLICY runs_scope ON workflow.runs USING
      (owner_id=identity.actor() AND identity.allowed(workspace_id,'llm:generate'))
      WITH CHECK(owner_id=identity.actor() AND identity.allowed(workspace_id,'llm:generate'));
    GRANT SELECT ON workflow.runs TO nexus_runtime;
    GRANT INSERT(id,workspace_id,state) ON workflow.runs TO nexus_runtime;
    GRANT UPDATE(state,status,revision,lease,lease_until,updated_at) ON workflow.runs TO nexus_runtime;

    CREATE TABLE workflow.checkpoints (
      workspace_id uuid NOT NULL, run_id uuid NOT NULL, revision integer NOT NULL,
      state jsonb NOT NULL, status text NOT NULL, saved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      PRIMARY KEY(workspace_id,run_id,revision),
      FOREIGN KEY(workspace_id,run_id) REFERENCES workflow.runs(workspace_id,id)
    );
    ALTER TABLE workflow.checkpoints ENABLE ROW LEVEL SECURITY;
    CREATE POLICY checkpoints_scope ON workflow.checkpoints USING
      (EXISTS (SELECT FROM workflow.runs r WHERE r.id=run_id AND r.workspace_id=checkpoints.workspace_id))
      WITH CHECK(EXISTS (SELECT FROM workflow.runs r WHERE r.id=run_id AND r.workspace_id=checkpoints.workspace_id));
    GRANT SELECT,INSERT ON workflow.checkpoints TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA workflow CASCADE")
