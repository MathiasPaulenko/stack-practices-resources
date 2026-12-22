"""add user status"""

from alembic import op
import sqlalchemy as sa

revision = "20250613_02"
down_revision = "20250613_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("status", sa.String(length=20), nullable=True))
    op.execute(sa.text("UPDATE users SET status = 'active' WHERE status IS NULL"))
    op.alter_column("users", "status", nullable=False)
    op.create_check_constraint(
        "users_status_check",
        "users",
        "status IN ('active', 'disabled')",
    )


def downgrade() -> None:
    op.drop_constraint("users_status_check", "users", type_="check")
    op.drop_column("users", "status")
