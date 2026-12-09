from pathlib import Path

from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    connection = op.get_bind()
    for name in ("identity.sql", "commerce.sql"):
        connection.exec_driver_sql(
            Path(__file__).with_name(name).read_text(encoding="utf-8")
        )


def downgrade() -> None:
    op.execute("DROP SCHEMA commerce CASCADE")
    op.execute("DROP SCHEMA identity CASCADE")
