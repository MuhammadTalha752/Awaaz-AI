
from app.rag.document_service import (
    get_document,
    delete_document,
)
from app.rag.vector_store import close_qdrant_client


OLD_DOCUMENT_ID = "dcc38370-64d1-46a2-9355-1fcacd054a6d"
KEEP_DOCUMENT_ID = "127819b6-2b3c-4d7c-b84e-7ee9599d2524"


def main():
    try:
        old_document = get_document(OLD_DOCUMENT_ID)
        keep_document = get_document(KEEP_DOCUMENT_ID)

        if old_document is None:
            print("Old document is already absent.")
            return

        if keep_document is None:
            print("Safety check failed: current document not found.")
            return

        if old_document["filename"] != keep_document["filename"]:
            print("Safety check failed: filenames do not match.")
            return

        print("Old document:")
        print(old_document["document_id"])

        print("\nDocument to keep:")
        print(keep_document["document_id"])

        confirmation = input(
            "\nType DELETE to remove only the old document: "
        )

        if confirmation != "DELETE":
            print("Cancelled. No document deleted.")
            return

        deleted = delete_document(OLD_DOCUMENT_ID)

        if deleted:
            print("Old document and its Qdrant chunks deleted.")
        else:
            print("Document was not deleted.")

    finally:
        close_qdrant_client()
        print("Qdrant client closed.")


if __name__ == "__main__":
    main()
