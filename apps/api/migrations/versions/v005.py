from alembic import op

revision = "005"
down_revision = "004"


def upgrade() -> None:
    op.execute("""
    INSERT INTO identity.permissions VALUES ('tools:audit_read');
    INSERT INTO identity.role_permissions VALUES ('administrator','tools:audit_read');

    CREATE TABLE identity.mcp_calls (
      id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES identity.workspaces,
      actor_id uuid NOT NULL DEFAULT identity.actor() REFERENCES identity.users,
      server varchar(24) NOT NULL, tool varchar(40) NOT NULL,
      started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
      finished_at timestamptz,
      status text NOT NULL DEFAULT 'pending' CHECK(status IN
        ('pending','ok','no_evidence','denied','invalid_arguments','tool_failed','invalid_result','timeout','unavailable')),
      row_count integer NOT NULL DEFAULT 0 CHECK(row_count>=0)
    );
    CREATE INDEX mcp_calls_recent ON identity.mcp_calls(workspace_id,started_at DESC);
    ALTER TABLE identity.mcp_calls ENABLE ROW LEVEL SECURITY;
    CREATE POLICY mcp_call_read ON identity.mcp_calls FOR SELECT
      USING(actor_id=identity.actor() OR identity.allowed(workspace_id,'tools:audit_read'));
    CREATE POLICY mcp_call_create ON identity.mcp_calls FOR INSERT
      WITH CHECK(actor_id=identity.actor() AND identity.allowed(workspace_id,'workspace:read'));
    CREATE POLICY mcp_call_finish ON identity.mcp_calls FOR UPDATE
      USING(actor_id=identity.actor() AND status='pending') WITH CHECK(actor_id=identity.actor() AND status<>'pending');
    GRANT SELECT ON identity.mcp_calls TO nexus_runtime;
    GRANT INSERT(id,workspace_id,server,tool) ON identity.mcp_calls TO nexus_runtime;
    GRANT UPDATE(status,row_count,finished_at) ON identity.mcp_calls TO nexus_runtime;

    CREATE VIEW commerce.inventory_summary WITH (security_barrier=true) AS
      SELECT i.workspace_id,w.name AS warehouse,count(*) AS tracked_products,
        count(*) FILTER(WHERE i.units=0) AS out_of_stock_products,sum(i.units)::bigint AS on_hand_units
      FROM commerce.inventory i JOIN commerce.warehouses w ON (w.workspace_id,w.id)=(i.workspace_id,i.warehouse_id)
      WHERE identity.allowed(i.workspace_id,'tools:execute_read')
      GROUP BY i.workspace_id,w.id,w.name;
    GRANT SELECT ON commerce.inventory_summary TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
    DROP VIEW commerce.inventory_summary;
    DROP TABLE identity.mcp_calls;
    DELETE FROM identity.role_permissions WHERE permission='tools:audit_read';
    DELETE FROM identity.permissions WHERE name='tools:audit_read';
    """)
