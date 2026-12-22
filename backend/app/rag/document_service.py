
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from qdrant_client import models

from app.rag.vector_store import get_qdrant_client


# Project root: Awaaz-AI/
PROJECT_DIR = Path(__file__).resolve().parents[3]

# Persistent SQLite database
DATA_DIR = PROJECT_DIR / "data"
DATABASE_PATH = DATA_DIR / "awaaz_documents.db"

COLLECTION_NAME = "awaaz_documents"


def get_db_connection() -> sqlite3.Connection:
    """Create the database directory and return a connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def initialize_document_database() -> None:
    """Create the documents table and add the content hash column."""
    with get_db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL DEFAULT '',
                chunks_stored INTEGER NOT NULL DEFAULT 0,
                uploaded_at TEXT NOT NULL
            )
            """
        )

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(documents)"
            ).fetchall()
        }

        if "content_hash" not in columns:
            connection.execute(
                "ALTER TABLE documents ADD COLUMN content_hash TEXT"
            )

        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_documents_content_hash
            ON documents(content_hash)
            WHERE content_hash IS NOT NULL
            """
        )


def get_document_by_hash(content_hash: str) -> dict | None:
    """Find an already registered document by its SHA-256 hash."""
    initialize_document_database()

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT document_id, filename, file_path,
                   chunks_stored, uploaded_at, content_hash
            FROM documents
            WHERE content_hash = ?
            """,
            (content_hash.strip().lower(),),
        ).fetchone()

    return dict(row) if row else None


def register_document(
    document_id: str,
    filename: str,
    file_path: str | None,
    chunks_stored: int,
    content_hash: str,
) -> dict:
    """Register an ingested document and its content hash."""
    document_id = document_id.strip()
    filename = filename.strip()
    content_hash = content_hash.strip().lower()

    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    if not filename:
        raise ValueError("Filename cannot be empty.")

    if not content_hash:
        raise ValueError("Content hash cannot be empty.")

    if chunks_stored < 0:
        raise ValueError("Chunk count cannot be negative.")

    # Original documents can be deleted after ingestion.
    # An empty path means no original file is retained.
    stored_file_path = (
        str(Path(file_path).resolve())
        if file_path and file_path.strip()
        else ""
    )

    initialize_document_database()

    uploaded_at = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO documents (
                document_id,
                filename,
                file_path,
                chunks_stored,
                uploaded_at,
                content_hash
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                filename,
                stored_file_path,
                chunks_stored,
                uploaded_at,
                content_hash,
            ),
        )

    document = get_document(document_id)

    if document is None:
        raise RuntimeError("Document registration failed.")

    return document


def list_documents() -> list[dict]:
    """Return all registered documents, newest first."""
    initialize_document_database()

    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT document_id, filename, file_path,
                   chunks_stored, uploaded_at, content_hash
            FROM documents
            ORDER BY uploaded_at DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_document(document_id: str) -> dict | None:
    """Return metadata for one document, or None if not found."""
    initialize_document_database()

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT document_id, filename, file_path,
                   chunks_stored, uploaded_at, content_hash
            FROM documents
            WHERE document_id = ?
            """,
            (document_id.strip(),),
        ).fetchone()

    return dict(row) if row else None


def delete_document(document_id: str) -> bool:
    """
    Delete a registered document and its Qdrant chunks.
    Returns False if the document is not registered.
    """
    document_id = document_id.strip()

    document = get_document(document_id)

    if document is None:
        return False

    client = get_qdrant_client()

    try:
        if client.collection_exists(COLLECTION_NAME):
            client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="document_id",
                                match=models.MatchValue(
                                    value=document_id
                                ),
                            )
                        ]
                    )
                ),
                wait=True,
            )

        # Remove metadata only after Qdrant deletion succeeds.
        with get_db_connection() as connection:
            connection.execute(
                "DELETE FROM documents WHERE document_id = ?",
                (document_id,),
            )

        return True

    except Exception:
        # Preserve metadata if deletion fails so the operation can be retried.
        raise


if __name__ == "__main__":
    from app.rag.vector_store import close_qdrant_client

    try:
        print("Registered documents:")

        documents = list_documents()

        if not documents:
            print("No documents registered yet.")
        else:
            for document in documents:
                print(f"\nFilename: {document['filename']}")
                print(f"Document ID: {document['document_id']}")
                print(f"Chunks: {document['chunks_stored']}")
                print(f"SHA-256: {document['content_hash']}")
                print(f"Uploaded at: {document['uploaded_at']}")
                print(
                    "Original file retained: "
                    f"{bool(document['file_path'])}"
                )

    finally:
        close_qdrant_client()
        print("\nQdrant client closed.")
