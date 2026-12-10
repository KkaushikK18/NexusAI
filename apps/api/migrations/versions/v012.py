from alembic import op

revision = "012"
down_revision = "011"


def upgrade() -> None:
    op.execute("""
    DROP POLICY insert_scope ON business.tickets;
    CREATE POLICY insert_scope ON business.tickets FOR INSERT WITH CHECK (
      identity.allowed(workspace_id,'actions:operate') AND EXISTS (
        SELECT FROM execution.actions a JOIN execution.approvals p
          ON (a.workspace_id,a.id)=(p.workspace_id,p.action_id)
        WHERE (a.workspace_id,a.id)=(tickets.workspace_id,tickets.operation_id)
          AND a.status IN ('executing','unknown_outcome')
          AND p.tool=a.tool AND p.digest=a.digest AND p.digest=tickets.digest
          AND p.expires_at>clock_timestamp()
          AND a.arguments=jsonb_build_object('title',tickets.title,'description',tickets.description,
            'department',tickets.department,'priority',tickets.priority)
      )
    );
    ALTER TABLE business.tickets ADD UNIQUE(workspace_id,operation_id,id);
    ALTER TABLE execution.receipts ADD FOREIGN KEY (workspace_id,action_id,ticket_id)
      REFERENCES business.tickets(workspace_id,operation_id,id);
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE execution.receipts DROP CONSTRAINT receipts_workspace_id_action_id_ticket_id_fkey;
    ALTER TABLE business.tickets DROP CONSTRAINT tickets_workspace_id_operation_id_id_key;
    DROP POLICY insert_scope ON business.tickets;
    CREATE POLICY insert_scope ON business.tickets FOR INSERT WITH CHECK (
      identity.allowed(workspace_id,'actions:operate')
    );
    """)
