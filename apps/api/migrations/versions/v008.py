from alembic import op

revision = "008"
down_revision = "007"


def upgrade() -> None:
    op.execute(
        "GRANT EXECUTE ON FUNCTION identity.allowed(uuid,text) TO nexus_analysis_reader"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION identity.allowed(uuid,text) FROM nexus_analysis_reader"
    )
