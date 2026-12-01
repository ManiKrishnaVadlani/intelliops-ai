from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
        CREATE TABLE documents (
            id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces(id),
            title text NOT NULL, UNIQUE (id, workspace_id)
        )
    """)
    op.execute("""
        CREATE TABLE document_chunks (
            id uuid PRIMARY KEY, document_id uuid NOT NULL, workspace_id uuid NOT NULL,
            ordinal int NOT NULL, excerpt text NOT NULL, embedding vector(384) NOT NULL,
            terms tsvector GENERATED ALWAYS AS (to_tsvector('english', excerpt)) STORED,
            FOREIGN KEY (document_id, workspace_id) REFERENCES documents(id, workspace_id)
        )
    """)
    op.execute("CREATE INDEX ON document_chunks (workspace_id)")
    op.execute("CREATE INDEX ON document_chunks USING gin (terms)")
    op.execute(
        "CREATE INDEX ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade():
    op.drop_table("document_chunks")
    op.drop_table("documents")
