from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.execute("""
        CREATE TABLE conversations (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            user_id uuid NOT NULL REFERENCES users(id), dataset text NOT NULL,
            product text NOT NULL, store text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ON conversations (workspace_id,user_id,created_at DESC)")
    op.execute("""
        CREATE TABLE conversation_turns (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            question text NOT NULL, response jsonb NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON conversation_turns (conversation_id,id DESC)")
    op.execute("""
        CREATE TABLE model_versions (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            dataset text NOT NULL, product text NOT NULL, store text NOT NULL,
            artifact text NOT NULL, status text NOT NULL DEFAULT 'queued',
            evaluation jsonb, created_at timestamptz NOT NULL DEFAULT now(),
            promoted_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ON model_versions (workspace_id, created_at DESC)")
    op.execute(
        "CREATE UNIQUE INDEX ON model_versions (workspace_id,dataset,product,store) WHERE promoted_at IS NOT NULL"
    )
    op.execute(
        "ALTER TABLE gateway_traces ADD COLUMN provider text, ADD COLUMN error_code text"
    )


def downgrade():
    op.execute(
        "ALTER TABLE gateway_traces DROP COLUMN provider, DROP COLUMN error_code"
    )
    op.drop_table("model_versions")
    op.drop_table("conversation_turns")
    op.drop_table("conversations")
