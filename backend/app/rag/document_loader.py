
import csv
import json
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".pptx",
    ".xlsx",
    ".csv",
    ".md",
    ".markdown",
    ".json",
}


def _make_document(
    text: str,
    filename: str,
    page: int | None = None,
) -> dict | None:
    """Create a document record only when text is not empty."""
    text = text.strip()

    if not text:
        return None

    return {
        "text": text,
        "source": filename,
        "page": page,
    }


def load_document(file_path: str) -> list[dict]:
    """
    Extract text from supported document formats.

    PDF:
        One record per page.

    DOCX, TXT, Markdown, JSON, CSV, PPTX and XLSX:
        One record per file or logical section.
    """
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported file type: {extension}. "
            f"Supported types: {supported}"
        )

    documents = []

    # PDF: preserve page numbers.
    if extension == ".pdf":
        reader = PdfReader(str(path))

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            record = _make_document(
                text,
                path.name,
                page_number,
            )

            if record:
                documents.append(record)

    # DOCX: paragraphs and tables.
    elif extension == ".docx":
        doc = Document(str(path))
        text_parts = []

        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if text:
                text_parts.append(text)

        for table in doc.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]
                if cells:
                    text_parts.append(" | ".join(cells))

        record = _make_document(
            "\n".join(text_parts),
            path.name,
        )

        if record:
            documents.append(record)

    # TXT and Markdown.
    elif extension in {".txt", ".md", ".markdown"}:
        text = path.read_text(
            encoding="utf-8-sig",
            errors="replace",
        )

        record = _make_document(text, path.name)

        if record:
            documents.append(record)

    # JSON: retain readable keys and nested structure.
    elif extension == ".json":
        with path.open(
            "r",
            encoding="utf-8-sig",
        ) as file:
            data = json.load(file)

        text = json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        )

        record = _make_document(text, path.name)

        if record:
            documents.append(record)

    # CSV: convert rows into readable text.
    elif extension == ".csv":
        with path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            sample = file.read(8192)
            file.seek(0)

            try:
                dialect = csv.Sniffer().sniff(sample)
            except csv.Error:
                dialect = csv.excel

            reader = csv.reader(file, dialect)

            rows = []
            for row in reader:
                cells = [cell.strip() for cell in row]

                if any(cells):
                    rows.append(" | ".join(cells))

        record = _make_document(
            "\n".join(rows),
            path.name,
        )

        if record:
            documents.append(record)

    # PowerPoint: one record per slide.
    elif extension == ".pptx":
        presentation = Presentation(str(path))

        for slide_number, slide in enumerate(
            presentation.slides,
            start=1,
        ):
            text_parts = []

            for shape in slide.shapes:
                if shape.has_text_frame:
                    text = shape.text.strip()
                    if text:
                        text_parts.append(text)

                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [
                            cell.text.strip()
                            for cell in row.cells
                            if cell.text.strip()
                        ]
                        if cells:
                            text_parts.append(" | ".join(cells))

            record = _make_document(
                "\n".join(text_parts),
                path.name,
                slide_number,
            )

            if record:
                documents.append(record)

    # Excel: one record per worksheet.
    elif extension == ".xlsx":
        workbook = load_workbook(
            filename=str(path),
            read_only=True,
            data_only=True,
        )

        try:
            for worksheet in workbook.worksheets:
                rows = []

                for row in worksheet.iter_rows(values_only=True):
                    cells = [
                        str(value).strip()
                        for value in row
                        if value is not None
                        and str(value).strip()
                    ]

                    if cells:
                        rows.append(" | ".join(cells))

                text = (
                    f"Worksheet: {worksheet.title}\n"
                    + "\n".join(rows)
                )

                record = _make_document(text, path.name)

                if record:
                    documents.append(record)
        finally:
            workbook.close()

    return documents
