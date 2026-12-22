"""create users table"""

from alembic import op
import sqlalchemy as sa

revision = "20250613_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.execute(
        sa.text(
            "INSERT INTO users (email) VALUES "
            "('ada@example.com'), ('grace@example.com')"
        )
    )


def downgrade() -> None:
    op.drop_table("users")
