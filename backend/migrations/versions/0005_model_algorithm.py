from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute(
        "ALTER TABLE model_versions ADD COLUMN IF NOT EXISTS algorithm text NOT NULL DEFAULT 'classical'"
    )


def downgrade():
    op.execute("ALTER TABLE model_versions DROP COLUMN algorithm")
