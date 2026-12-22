
from app.rag.embedding_model import embed_query
from app.rag.vector_store import search_chunks, close_qdrant_client


DOCUMENT_ID = "488b13f3-f37d-4a67-bd3e-86ec84b68cac"

QUESTIONS = [
    "What is the candidate's educational background?",
    "Which university did the candidate graduate from?",
    "What skills are listed in this CV?",
    "What is this?",
]


def main():
    for question in QUESTIONS:
        print("\n" + "=" * 70)
        print("QUESTION:", question)

        query_embedding = embed_query(question)

        # Diagnostic only: retrieve the top 3 chunks without
        # applying answer_generator.py's 0.80 threshold.
        chunks = search_chunks(
            query_embedding=query_embedding,
            limit=3,
            document_id=DOCUMENT_ID,
        )

        if not chunks:
            print("No chunks retrieved for this document.")
            continue

        for index, chunk in enumerate(chunks, start=1):
            print(f"\n--- Result {index} ---")
            print("Score:", round(chunk["score"], 4))
            print("Source:", chunk["source"])
            print("Page:", chunk["page"])
            print("Text:", chunk["text"][:1500])


if __name__ == "__main__":
    try:
        main()
    finally:
        close_qdrant_client()
