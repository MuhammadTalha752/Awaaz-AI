
def chunk_documents(
    documents: list[dict],
    chunk_size: int = 500,
    chunk_overlap: int = 100,
) -> list[dict]:
    """
    Split extracted document text into overlapping word-based chunks.

    Each chunk preserves its source and page metadata.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "chunk_overlap must be >= 0 and smaller than chunk_size."
        )

    chunks = []
    step = chunk_size - chunk_overlap

    for document in documents:
        text = document.get("text", "").strip()

        if not text:
            continue

        words = text.split()

        for start in range(0, len(words), step):
            chunk_words = words[start : start + chunk_size]

            if not chunk_words:
                break

            chunks.append(
                {
                    "text": " ".join(chunk_words),
                    "source": document.get("source"),
                    "page": document.get("page"),
                }
            )

            if start + chunk_size >= len(words):
                break

    return chunks
