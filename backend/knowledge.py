import io
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text

MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def encoder():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise HTTPException(503, "Embedding runtime is not installed") from error

    return SentenceTransformer(MODEL, device="cpu", trust_remote_code=False)


def embeddings(chunks):
    return [
        str(vector.tolist())
        for vector in encoder().encode(
            chunks, batch_size=16, normalize_embeddings=True, show_progress_bar=False
        )
    ]


def parse(filename, raw):
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md"):
        return raw.decode("utf-8-sig")
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > 40:
            raise ValueError("PDF is limited to 40 pages")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == ".docx":
        from zipfile import ZipFile

        from docx import Document

        with ZipFile(io.BytesIO(raw)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 20_000_000:
                raise ValueError("Expanded document exceeds 20 MB")
        document = Document(io.BytesIO(raw))
        return "\n".join(p.text for p in document.paragraphs)
    raise ValueError("Choose a PDF, DOCX, TXT, or Markdown file")


def chunk(content):
    words = content.split()
    if not words or len(content) > 100_000:
        raise ValueError("Document must contain 1 to 100,000 extracted characters")
    return [" ".join(words[start : start + 100]) for start in range(0, len(words), 80)]


def search(db, workspace, question):
    vector = embeddings([question])[0]
    result = db.execute(
        text("""
        WITH semantic AS (
            SELECT id, row_number() OVER (ORDER BY embedding <=> CAST(:vector AS vector)) AS rank
            FROM document_chunks WHERE workspace_id=:ws
            ORDER BY embedding <=> CAST(:vector AS vector) LIMIT 20
        ), lexical AS (
            SELECT id, row_number() OVER (ORDER BY ts_rank(terms, plainto_tsquery('english', :q)) DESC) AS rank
            FROM document_chunks
            WHERE workspace_id=:ws AND terms @@ plainto_tsquery('english', :q)
            ORDER BY ts_rank(terms, plainto_tsquery('english', :q)) DESC LIMIT 20
        )
        SELECT c.id, c.document_id, c.ordinal, c.excerpt, d.title
        FROM semantic s FULL JOIN lexical l USING (id)
        JOIN document_chunks c ON c.id=COALESCE(s.id,l.id)
        JOIN documents d ON d.id=c.document_id AND d.workspace_id=c.workspace_id
        WHERE c.workspace_id=:ws
        ORDER BY COALESCE(1.0/(60+s.rank),0)+COALESCE(1.0/(60+l.rank),0) DESC, c.id
        LIMIT 4
    """),
        {"vector": vector, "q": question, "ws": workspace},
    ).mappings()
    return [dict(row) for row in result]
