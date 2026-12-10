from alembic import op

revision = "011"
down_revision = "010"


def upgrade() -> None:
    op.execute("""
    INSERT INTO identity.permissions VALUES ('actions:operate'),('actions:approve');
    INSERT INTO identity.role_permissions VALUES
      ('operator','actions:operate'),('administrator','actions:operate'),('administrator','actions:approve');
    CREATE SCHEMA execution;
    GRANT USAGE ON SCHEMA execution TO nexus_runtime;
    CREATE TABLE execution.actions (
      workspace_id uuid REFERENCES identity.workspaces, id uuid,
      proposer uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      tool text NOT NULL CHECK(tool='create_business_ticket'),
      arguments jsonb NOT NULL, digest text NOT NULL, evidence_ids jsonb NOT NULL,
      expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
      status text NOT NULL DEFAULT 'pending_approval' CHECK(status IN
        ('pending_approval','approved','rejected','expired','executing','succeeded','failed','unknown_outcome')),
      PRIMARY KEY(workspace_id,id)
    );
    CREATE INDEX action_recent ON execution.actions(workspace_id,created_at DESC,id);
    CREATE TABLE execution.approvals (
      workspace_id uuid, action_id uuid, approver uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      tool text NOT NULL, digest text NOT NULL, expires_at timestamptz NOT NULL,
      capability text NOT NULL CHECK(capability='actions:approve'),
      PRIMARY KEY(workspace_id,action_id),
      FOREIGN KEY(workspace_id,action_id) REFERENCES execution.actions(workspace_id,id)
    );
    CREATE TABLE execution.receipts (
      workspace_id uuid, action_id uuid, ticket_id uuid NOT NULL,
      recorded_at timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(workspace_id,action_id),
      FOREIGN KEY(workspace_id,action_id) REFERENCES execution.actions(workspace_id,id)
    );
    CREATE TABLE execution.events (
      seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      workspace_id uuid, action_id uuid,
      actor uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      status text NOT NULL, happened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      FOREIGN KEY(workspace_id,action_id) REFERENCES execution.actions(workspace_id,id)
    );
    CREATE INDEX action_events ON execution.events(workspace_id,action_id,seq);
    CREATE SCHEMA business;
    GRANT USAGE ON SCHEMA business TO nexus_runtime;
    CREATE TABLE business.tickets (
      workspace_id uuid, operation_id uuid, id uuid NOT NULL UNIQUE,
      title text NOT NULL, department text NOT NULL, description text NOT NULL,
      priority text NOT NULL, digest text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(workspace_id,operation_id),
      FOREIGN KEY(workspace_id,operation_id) REFERENCES execution.actions(workspace_id,id)
    );
    """)
    for table in (
        "execution.actions",
        "execution.approvals",
        "execution.receipts",
        "execution.events",
        "business.tickets",
    ):
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY action_scope ON {table} USING (identity.allowed(workspace_id,'actions:operate'));
        GRANT SELECT ON {table} TO nexus_runtime;
        """)
    for table, columns, capability in (
        (
            "execution.actions",
            "workspace_id,id,tool,arguments,digest,evidence_ids,expires_at",
            "operate",
        ),
        (
            "execution.approvals",
            "workspace_id,action_id,tool,digest,expires_at,capability",
            "approve",
        ),
        ("execution.receipts", "workspace_id,action_id,ticket_id", "operate"),
        ("execution.events", "workspace_id,action_id,status", "operate"),
        (
            "business.tickets",
            "workspace_id,operation_id,id,title,department,description,priority,digest",
            "operate",
        ),
    ):
        op.execute(f"""
        CREATE POLICY insert_scope ON {table} FOR INSERT WITH CHECK (identity.allowed(workspace_id,'actions:{capability}'));
        GRANT INSERT({columns}) ON {table} TO nexus_runtime;
        """)
    op.execute("""
    GRANT UPDATE(status) ON execution.actions TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
    DROP SCHEMA business CASCADE;
    DROP SCHEMA execution CASCADE;
    DELETE FROM identity.role_permissions WHERE permission IN ('actions:approve','actions:operate');
    DELETE FROM identity.permissions WHERE name IN ('actions:approve','actions:operate');
    """)
