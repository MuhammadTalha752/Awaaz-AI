
from app.rag.embedding_model import embed_documents, embed_query


def main():
    sample_chunks = [
        "Muhammad Talha is an AI and Machine Learning Engineer.",
        "Talha worked on CNIC detection and OCR using YOLO and EasyOCR.",
        "The project uses React Native for mobile app development.",
    ]

    print("Generating document embeddings...")
    document_vectors = embed_documents(sample_chunks)

    print("\nGenerating query embedding...")
    query_vector = embed_query(
        "Which technologies were used for CNIC information extraction?"
    )

    print(f"\nNumber of document vectors: {len(document_vectors)}")
    print(f"Document vector dimensions: {len(document_vectors[0])}")
    print(f"Query vector dimensions: {len(query_vector)}")

    print("\nFirst 5 values of the first document vector:")
    print(document_vectors[0][:5])

    print("\nEmbedding test completed successfully.")


if __name__ == "__main__":
    main()
