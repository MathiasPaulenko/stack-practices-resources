"""concurrent index"""
from alembic import op

revision = "20250613_03"
down_revision = "20250613_02"


def upgrade():
    with op.get_context().autocommit_block():
        op.execute("CREATE INDEX CONCURRENTLY idx_users_email_concurrent ON users(email)")


def downgrade():
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY idx_users_email_concurrent")
