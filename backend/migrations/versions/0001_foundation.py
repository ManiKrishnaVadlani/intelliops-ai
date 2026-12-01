from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.execute("CREATE TABLE workspaces (id uuid PRIMARY KEY)")
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY, email text UNIQUE NOT NULL, password_hash text NOT NULL,
            workspace_id uuid NOT NULL REFERENCES workspaces(id),
            role text NOT NULL CHECK (role IN ('owner', 'analyst'))
        )
    """)
    op.execute("""
        CREATE TABLE datasets (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            title text NOT NULL, records jsonb NOT NULL
        )
    """)
    op.execute("CREATE INDEX datasets_workspace_idx ON datasets (workspace_id)")
    op.execute("""
        CREATE TABLE proposals (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            evidence jsonb NOT NULL, status text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected'))
        )
    """)
    op.execute("CREATE INDEX proposals_workspace_idx ON proposals (workspace_id)")


def downgrade():
    for table in ("proposals", "datasets", "users", "workspaces"):
        op.drop_table(table)
