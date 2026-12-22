
from qdrant_client import models

from app.rag.vector_store import (
    get_qdrant_client,
    close_qdrant_client,
)

DOCUMENT_IDS = [
    "127819b6-2b3c-4d7c-b84e-7ee9599d2524",
    "dcc38370-64d1-46a2-9355-1fcacd054a6d",
]


def main():
    client = get_qdrant_client()

    try:
        collection_name = "awaaz_documents"

        if not client.collection_exists(collection_name):
            print("Qdrant collection does not exist.")
            return

        for document_id in DOCUMENT_IDS:
            count_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(value=document_id),
                    )
                ]
            )

            result = client.count(
                collection_name=collection_name,
                count_filter=count_filter,
                exact=True,
            )

            print(f"\nDocument ID: {document_id}")
            print(f"Qdrant chunks: {result.count}")

    finally:
        close_qdrant_client()
        print("\nQdrant client closed.")


if __name__ == "__main__":
    main()
