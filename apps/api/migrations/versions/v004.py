from alembic import op

revision = "004"
down_revision = "003"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE knowledge.chunks ADD COLUMN terms tsvector GENERATED ALWAYS AS
      (to_tsvector('english'::regconfig,body)) STORED;
    CREATE INDEX chunks_terms ON knowledge.chunks USING gin(terms);
    GRANT SELECT(terms) ON knowledge.chunks TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge.chunks DROP COLUMN terms")
