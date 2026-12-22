
from sentence_transformers import SentenceTransformer


MODEL_NAME = "intfloat/multilingual-e5-small"

_model = None


def get_embedding_model() -> SentenceTransformer:
    """Load the embedding model once and reuse it."""
    global _model

    if _model is None:
        print(f"Loading embedding model: {MODEL_NAME}")
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Generate normalized embeddings for document chunks."""
    if not texts:
        return []

    model = get_embedding_model()

    # E5 models use this prefix for document passages.
    prepared_texts = [f"passage: {text}" for text in texts]

    embeddings = model.encode(
        prepared_texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    return embeddings.tolist()


def embed_query(query: str) -> list[float]:
    """Generate an embedding for a user's question."""
    if not query.strip():
        raise ValueError("Query cannot be empty.")

    model = get_embedding_model()

    # E5 models use a different prefix for queries.
    embedding = model.encode(
        f"query: {query.strip()}",
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    return embedding.tolist()
