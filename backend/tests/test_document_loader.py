
from pathlib import Path

from app.rag.document_loader import load_document


PROJECT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = PROJECT_DIR / "sample_documents"


def main():
    files = [
        path
        for path in SAMPLE_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in {".pdf", ".docx", ".txt"}
    ]

    if not files:
        print(f"No sample documents found in: {SAMPLE_DIR}")
        print("Please place a PDF, DOCX, or TXT file in sample_documents.")
        return

    file_path = files[0]
    print(f"Testing file: {file_path.name}")

    records = load_document(str(file_path))

    print(f"Non-empty sections extracted: {len(records)}")

    for record in records[:3]:
        print(f"\nSource: {record['source']}")
        print(f"Page: {record['page']}")
        print(f"Text preview: {record['text'][:500]}")

    if not records:
        print("No text extracted. If this is a scanned PDF, OCR may be needed.")


if __name__ == "__main__":
    main()
