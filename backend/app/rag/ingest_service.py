
import hashlib
from pathlib import Path

from app.rag.document_loader import load_document
from app.rag.text_chunker import chunk_documents
from app.rag.embedding_model import embed_documents
from app.rag.vector_store import (
    store_chunks,
    close_qdrant_client,
)
from app.rag.document_service import (
    register_document,
    get_document_by_hash,
)


def calculate_file_hash(file_path: Path) -> str:
    """Calculate SHA-256 without loading the entire file into memory."""
    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(block)

    return sha256.hexdigest()


def ingest_document(
    file_path: str,
    display_filename: str | None = None,
    retain_file: bool = True,
) -> dict:
    """
    Ingest a document and register its metadata.

    Args:
        file_path:
            Path to the readable source file.
        display_filename:
            Original filename to show in the app.
        retain_file:
            True for files that should remain on disk.
            False for temporary uploads whose originals are deleted
            by the caller after processing.

    Note:
        This function does not delete the source file.
        The upload endpoint is responsible for temporary-file cleanup.
    """
    path = Path(file_path).resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    filename = Path(display_filename or path.name).name.strip()

    if not filename:
        raise ValueError("Document filename cannot be empty.")

    print(f"Checking document: {filename}")

    # Step 1: Calculate content hash.
    content_hash = calculate_file_hash(path)
    print(f"SHA-256: {content_hash}")

    # Step 2: Check for duplicates before expensive processing.
    existing_document = get_document_by_hash(content_hash)

    if existing_document is not None:
        print("Duplicate document detected. Skipping ingestion.")

        return {
            "document_id": existing_document["document_id"],
            "filename": existing_document["filename"],
            "chunks_stored": existing_document["chunks_stored"],
            "uploaded_at": existing_document["uploaded_at"],
            "duplicate": True,
        }

    # Step 3: Extract document text.
    print(f"Loading document: {filename}")
    documents = load_document(str(path))

    if not documents:
        raise ValueError("No extractable text found in the document.")

    # Preserve the original filename in retrieval source metadata.
    for document in documents:
        document["source"] = filename

    # Step 4: Create chunks.
    print("Creating chunks...")
    chunks = chunk_documents(documents)

    if not chunks:
        raise ValueError("No text chunks were created.")

    print(f"Created {len(chunks)} chunks.")

    # Step 5: Generate embeddings.
    print("Generating embeddings...")
    embeddings = embed_documents(
        [chunk["text"] for chunk in chunks]
    )

    if len(embeddings) != len(chunks):
        raise RuntimeError(
            "Embedding count does not match the chunk count."
        )

    # Step 6: Store chunks in Qdrant.
    print("Storing document in Qdrant...")
    document_id = store_chunks(chunks, embeddings)

    if document_id is None:
        raise RuntimeError("Document could not be stored in Qdrant.")

    # Step 7: Register metadata in SQLite.
    # Temporary uploads retain their metadata, but not a file path.
    stored_file_path = str(path) if retain_file else None

    print("Registering document in SQLite...")

    metadata = register_document(
        document_id=document_id,
        filename=filename,
        file_path=stored_file_path,
        chunks_stored=len(chunks),
        content_hash=content_hash,
    )

    print("Document registered successfully.")

    return {
        "document_id": metadata["document_id"],
        "filename": metadata["filename"],
        "chunks_stored": metadata["chunks_stored"],
        "uploaded_at": metadata["uploaded_at"],
        "duplicate": False,
    }


if __name__ == "__main__":
    try:
        project_dir = Path(__file__).resolve().parents[3]

        file_path = (
            project_dir
            / "sample_documents"
            / "Muhammad_Talha_CV.pdf"
        )

        # Keep the existing manual-test behavior: retain this file.
        result = ingest_document(
            str(file_path),
            retain_file=True,
        )

        print("\nIngestion result:")
        print(f"Filename: {result['filename']}")
        print(f"Document ID: {result['document_id']}")
        print(f"Chunks stored: {result['chunks_stored']}")
        print(f"Duplicate: {result['duplicate']}")
        print(f"Uploaded at: {result['uploaded_at']}")

    except Exception as error:
        print(
            f"\nIngestion failed: "
            f"{type(error).__name__}: {error}"
        )

    finally:
        close_qdrant_client()
        print("\nQdrant client closed.")
