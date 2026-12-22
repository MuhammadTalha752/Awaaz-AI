
from pathlib import Path

from app.rag.document_loader import load_document
from app.rag.text_chunker import chunk_documents
from app.rag.embedding_model import embed_documents, embed_query
from app.rag.vector_store import (
    store_chunks,
    search_chunks,
    close_qdrant_client,
)


def main():
    project_dir = Path(__file__).resolve().parents[2]
    file_path = (
        project_dir
        / "sample_documents"
        / "Muhammad_Talha_CV.pdf"
    )

    try:
        if not file_path.is_file():
            print(f"Sample PDF not found: {file_path}")
            return

        print("1. Loading document...")
        documents = load_document(str(file_path))

        print("2. Creating chunks...")
        chunks = chunk_documents(documents)
        print(f"Chunks created: {len(chunks)}")

        if not chunks:
            print("No text chunks were created.")
            return

        print("3. Generating embeddings...")
        embeddings = embed_documents(
            [chunk["text"] for chunk in chunks]
        )

        print("4. Storing chunks in Qdrant...")
        store_chunks(chunks, embeddings)

        query = (
            "Which technologies did Talha use "
            "for CNIC information extraction?"
        )

        print(f"\n5. Searching for: {query}")
        query_embedding = embed_query(query)
        results = search_chunks(query_embedding, limit=3)

        if not results:
            print("No matching chunks found.")
            return

        for index, result in enumerate(results, start=1):
            print(f"\n--- Result {index} ---")
            print(f"Similarity score: {result['score']:.4f}")
            print(f"Source: {result['source']}")
            print(f"Page: {result['page']}")
            print(f"Text: {result['text'][:400]}")

    finally:
        close_qdrant_client()
        print("\nQdrant client closed.")


if __name__ == "__main__":
    main()
