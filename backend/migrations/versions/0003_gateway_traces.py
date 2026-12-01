from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.execute("""
        CREATE TABLE gateway_traces (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            occurred_at timestamptz NOT NULL DEFAULT now(), policy text NOT NULL,
            outcome text NOT NULL, model text, latency_ms double precision NOT NULL,
            prompt_tokens integer, completion_tokens integer, estimated_cost_usd double precision,
            cached boolean NOT NULL DEFAULT false
        )
    """)
    op.execute("CREATE INDEX ON gateway_traces (workspace_id, occurred_at DESC)")


def downgrade():
    op.drop_table("gateway_traces")
