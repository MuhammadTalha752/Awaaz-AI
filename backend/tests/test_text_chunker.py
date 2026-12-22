
from pathlib import Path

from app.rag.document_loader import load_document
from app.rag.text_chunker import chunk_documents


def main():
    project_dir = Path(__file__).resolve().parents[2]
    file_path = project_dir / "sample_documents" / "Muhammad_Talha_CV.pdf"

    print(f"Testing file: {file_path}")
    print(f"File exists: {file_path.is_file()}")

    documents = load_document(str(file_path))
    chunks = chunk_documents(documents)

    print(f"Extracted document sections: {len(documents)}")
    print(f"Total chunks created: {len(chunks)}")

    for index, chunk in enumerate(chunks[:3], start=1):
        print(f"\n--- Chunk {index} ---")
        print(f"Source: {chunk['source']}")
        print(f"Page: {chunk['page']}")
        print(f"Word count: {len(chunk['text'].split())}")
        print(f"Text preview: {chunk['text'][:300]}")


if __name__ == "__main__":
    main()
