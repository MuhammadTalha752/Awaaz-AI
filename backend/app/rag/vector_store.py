
from pathlib import Path
from uuid import uuid4

from qdrant_client import QdrantClient, models


PROJECT_DIR = Path(__file__).resolve().parents[3]
QDRANT_PATH = PROJECT_DIR / "data" / "qdrant"

COLLECTION_NAME = "awaaz_documents"
VECTOR_SIZE = 384

_client = None


def get_qdrant_client() -> QdrantClient:
    """Create and reuse a local persistent Qdrant client."""
    global _client

    if _client is None:
        QDRANT_PATH.mkdir(parents=True, exist_ok=True)
        _client = QdrantClient(path=str(QDRANT_PATH))

    return _client


def close_qdrant_client() -> None:
    """Close the Qdrant client cleanly."""
    global _client

    if _client is not None:
        _client.close()
        _client = None


def create_collection() -> None:
    """Create the collection if it doesn't exist."""
    client = get_qdrant_client()

    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE,
            ),
        )
        print(f"Created collection: {COLLECTION_NAME}")
    else:
        print(f"Collection already exists: {COLLECTION_NAME}")


def store_chunks(
    chunks: list[dict],
    embeddings: list[list[float]],
) -> str | None:
    """
    Store document chunks with unique IDs and document metadata.

    Each chunk should contain:
        text, source, page

    Optional:
        document_id

    Returns the document ID.
    """
    if len(chunks) != len(embeddings):
        raise ValueError(
            "Each chunk must have exactly one embedding."
        )

    if not chunks:
        print("No chunks to store.")
        return None

    document_id = chunks[0].get("document_id") or str(uuid4())

    client = get_qdrant_client()
    create_collection()

    points = []

    for chunk, embedding in zip(chunks, embeddings):
        if len(embedding) != VECTOR_SIZE:
            raise ValueError(
                f"Each embedding must have {VECTOR_SIZE} dimensions."
            )

        points.append(
            models.PointStruct(
                id=str(uuid4()),
                vector=embedding,
                payload={
                    "document_id": document_id,
                    "text": chunk["text"],
                    "source": chunk.get("source"),
                    "page": chunk.get("page"),
                },
            )
        )

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True,
    )

    print(f"Stored {len(points)} chunks in Qdrant.")
    print(f"Document ID: {document_id}")

    return document_id


def search_chunks(
    query_embedding: list[float],
    limit: int = 3,
    document_id: str | None = None,
) -> list[dict]:
    """Retrieve similar chunks, optionally from one document."""
    if limit <= 0:
        raise ValueError("Limit must be greater than zero.")

    if len(query_embedding) != VECTOR_SIZE:
        raise ValueError(
            f"Query embedding must have {VECTOR_SIZE} dimensions."
        )

    client = get_qdrant_client()

    if not client.collection_exists(COLLECTION_NAME):
        return []

    query_filter = None

    if document_id is not None:
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id),
                )
            ]
        )

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_embedding,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    ).points

    return [
        {
            "document_id": result.payload.get("document_id"),
            "text": result.payload.get("text", ""),
            "source": result.payload.get("source"),
            "page": result.payload.get("page"),
            "score": result.score,
        }
        for result in results
    ]
