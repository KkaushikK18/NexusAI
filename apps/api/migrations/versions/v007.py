from alembic import op

revision = "007"
down_revision = "006"


def upgrade() -> None:
    op.execute("""
    DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='nexus_analysis_reader') THEN
      CREATE ROLE nexus_analysis_reader NOLOGIN;
    END IF;
    END $$;
    CREATE SCHEMA analytics;
    GRANT USAGE ON SCHEMA analytics TO nexus_analysis_reader;
    CREATE VIEW analytics.receipts WITH (security_barrier=true) AS
    SELECT o.ordered_on AS day, o.id AS order_id, p.amount_cents AS gross_cents
    FROM commerce.orders o JOIN commerce.payments p
      ON (p.workspace_id,p.order_id)=(o.workspace_id,o.id)
    WHERE o.workspace_id=current_setting('nexus.workspace',true)::uuid
      AND identity.allowed(o.workspace_id,'tools:execute_read');
    CREATE VIEW analytics.items WITH (security_barrier=true) AS
    SELECT o.ordered_on AS day,c.name AS category,p.name AS product,i.units,
           i.units::bigint*i.unit_cents AS gross_cents
    FROM commerce.order_items i JOIN commerce.orders o
      ON (o.workspace_id,o.id)=(i.workspace_id,i.order_id)
    JOIN commerce.products p ON (p.workspace_id,p.id)=(i.workspace_id,i.product_id)
    JOIN commerce.categories c ON (c.workspace_id,c.id)=(p.workspace_id,p.category_id)
    WHERE i.workspace_id=current_setting('nexus.workspace',true)::uuid
      AND identity.allowed(i.workspace_id,'tools:execute_read');
    GRANT SELECT ON analytics.receipts,analytics.items TO nexus_analysis_reader;
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA analytics CASCADE")
