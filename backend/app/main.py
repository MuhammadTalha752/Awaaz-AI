from pathlib import Path
from uuid import uuid4
import logging
import re
import shutil
import sqlite3
import time
from contextlib import closing

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.openapi.utils import get_openapi
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.rag.answer_generator import generate_answer
from app.rag.document_loader import SUPPORTED_EXTENSIONS
from app.rag.ingest_service import ingest_document
from app.rag.document_service import (
    list_documents,
    get_document,
    delete_document,
)
from app.tts.tts_service import EdgeTTSService
from app.stt.transcriber import SpeechTranscriber


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[1]

AUDIO_DIR = BACKEND_DIR / "data" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

TEMP_DIR = BACKEND_DIR / "data" / "uploads"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

MAX_DOCUMENTS_PER_BATCH = 3

# Privacy: when False, document excerpts / source details are never sent
# to the app, so they cannot appear in the chat. Sources are still used
# internally (for example to decide whether an answer was found).
SHOW_SOURCES_IN_RESPONSE = False

# Android recorders may produce .aac, .3gp or .mp4 files, so these are
# allowed too. PyAV (used by faster-whisper) can decode all of them.
ALLOWED_AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
    ".webm",
    ".aac",
    ".3gp",
    ".mp4",
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Awaaz AI API",
    description=(
        "Document-based question answering with "
        "speech-to-text, text-to-speech, and document management"
    ),
    version="1.7.0",
)


# --------------------------------------------------
# Swagger / OpenAPI compatibility
# --------------------------------------------------

def _fix_binary(schema: dict) -> None:
    """
    Convert the OpenAPI 3.1 style file representation
    (contentMediaType) into the OpenAPI 3.0 style
    (format: binary) that Swagger UI needs to show
    the "Choose File" button.
    """

    if (
        isinstance(schema, dict)
        and schema.get("type") == "string"
        and schema.get("contentMediaType") == "application/octet-stream"
    ):
        schema.pop("contentMediaType", None)
        schema["format"] = "binary"


def custom_openapi():
    """
    Generate an OpenAPI 3.0 schema and represent uploaded
    files (single and multiple) using the binary format
    expected by Swagger UI.
    """

    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        openapi_version="3.0.3",
    )

    schemas = (
        openapi_schema
        .get("components", {})
        .get("schemas", {})
    )

    for schema in schemas.values():
        for property_schema in schema.get("properties", {}).values():
            # Single file upload, e.g. /voice-ask and /transcribe
            _fix_binary(property_schema)

            # Multiple file upload, e.g. /documents/upload
            _fix_binary(property_schema.get("items", {}))

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# --------------------------------------------------
# Services
# --------------------------------------------------

tts_service = EdgeTTSService()

transcriber = SpeechTranscriber(
    model_size="medium",
    device="cpu",
    compute_type="int8",
)

app.mount(
    "/audio",
    StaticFiles(directory=str(AUDIO_DIR)),
    name="audio",
)


# --------------------------------------------------
# Document ownership (privacy)
# --------------------------------------------------
#
# Every app installation sends a random id in the "X-Client-Id" header.
# A document is visible only to the client ids that uploaded it, so one
# user never sees documents added by another user (or old saved ones).

OWNERSHIP_DB = BACKEND_DIR / "data" / "ownership.db"


def init_ownership_db() -> None:
    with closing(sqlite3.connect(OWNERSHIP_DB)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS document_owners (
                document_id TEXT NOT NULL,
                client_id TEXT NOT NULL,
                PRIMARY KEY (document_id, client_id)
            )
            """
        )
        conn.commit()


init_ownership_db()


def add_owner(document_id: str, client_id: str) -> None:
    with closing(sqlite3.connect(OWNERSHIP_DB)) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO document_owners VALUES (?, ?)",
            (document_id, client_id),
        )
        conn.commit()


def remove_owner(document_id: str, client_id: str) -> None:
    with closing(sqlite3.connect(OWNERSHIP_DB)) as conn:
        conn.execute(
            "DELETE FROM document_owners "
            "WHERE document_id = ? AND client_id = ?",
            (document_id, client_id),
        )
        conn.commit()


def get_owned_ids(client_id: str) -> set[str]:
    with closing(sqlite3.connect(OWNERSHIP_DB)) as conn:
        rows = conn.execute(
            "SELECT document_id FROM document_owners WHERE client_id = ?",
            (client_id,),
        ).fetchall()

    return {row[0] for row in rows}


def count_owners(document_id: str) -> int:
    with closing(sqlite3.connect(OWNERSHIP_DB)) as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM document_owners WHERE document_id = ?",
            (document_id,),
        ).fetchone()

    return row[0]


def get_client_id(
    x_client_id: str | None = Header(default=None),
) -> str:
    """Validate the per-installation id sent by the app."""

    client_id = (x_client_id or "").strip()

    if not re.fullmatch(r"[A-Za-z0-9_\-]{8,128}", client_id):
        raise HTTPException(
            status_code=400,
            detail="A valid X-Client-Id header is required.",
        )

    return client_id


def require_owner(document_id: str, client_id: str) -> None:
    """Hide documents that belong to other users."""

    if document_id not in get_owned_ids(client_id):
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )


# --------------------------------------------------
# Request schemas
# --------------------------------------------------

class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    document_id: str = Field(..., min_length=1)
    top_k: int = Field(default=3, ge=1, le=10)
    language: str | None = None


# --------------------------------------------------
# Language normalization
# --------------------------------------------------

def normalize_tts_language(
    language: str | None,
    text: str,
) -> str:
    """
    Normalize language codes for the available Urdu and English voices.
    Whisper may identify Urdu speech as Hindi ('hi').
    """

    if language:
        code = language.strip().lower().replace("_", "-")

        if code.startswith(("ur", "hi")):
            return "ur"

        if code.startswith("en"):
            return "en"

    return EdgeTTSService.detect_language(text)


def get_fallback_message(language: str | None) -> str:
    """Return a localized message when document information is absent."""

    normalized = (language or "").strip().lower()

    if normalized.startswith(("ur", "hi")):
        return (
            "معذرت، منتخب دستاویز میں آپ کے سوال سے متعلق "
            "معلومات نہیں مل سکیں۔"
        )

    return (
        "Sorry, I could not find relevant information "
        "in the selected document."
    )


# --------------------------------------------------
# Answer generation
# --------------------------------------------------

def clean_markdown(text: str) -> str:
    """
    Remove Markdown symbols (#, **, *, `, links) from an answer so the
    chat shows clean text and the TTS voice does not read the symbols.
    """

    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text, flags=re.DOTALL)  # bold
    text = re.sub(r"^\s*[\*\-]\s+", "• ", text, flags=re.MULTILINE)  # bullets
    text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"\1", text)  # italics
    text = re.sub(r"```+", "", text)  # code fences
    text = re.sub(r"`([^`]*)`", r"\1", text)  # inline code
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # links
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def public_sources(sources: list) -> list:
    """Return sources only if the privacy flag allows it."""

    return sources if SHOW_SOURCES_IN_RESPONSE else []


def create_answer(
    question: str,
    document_id: str,
    top_k: int,
) -> dict:
    try:
        return generate_answer(
            question=question,
            document_id=document_id,
            top_k=top_k,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Answer generation failed")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate an answer.",
        ) from exc


# --------------------------------------------------
# Text-to-speech with retries
# --------------------------------------------------

def create_audio(
    text: str,
    language: str | None = None,
) -> tuple[str | None, str | None]:
    """
    Return (audio_url, audio_error).

    Retry temporary TTS failures up to three total attempts.
    The text answer is still returned if audio generation fails.
    """

    text = text.strip()

    if not text:
        return None, "Cannot generate speech from empty text."

    tts_language = normalize_tts_language(language, text)
    filename = f"{uuid4().hex}.mp3"
    output_path = AUDIO_DIR / filename

    last_error = None
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        output_path.unlink(missing_ok=True)

        try:
            logger.info(
                "TTS attempt %d/%d; language=%s",
                attempt,
                max_attempts,
                tts_language,
            )

            generated_path = tts_service.generate_speech(
                text=text,
                output_path=output_path,
                language=tts_language,
            )

            generated_path = Path(generated_path)

            if (
                not generated_path.is_file()
                or generated_path.stat().st_size == 0
            ):
                raise RuntimeError(
                    "TTS did not create a valid audio file."
                )

            logger.info(
                "TTS audio generated: %s (%d bytes)",
                generated_path.name,
                generated_path.stat().st_size,
            )

            return f"/audio/{generated_path.name}", None

        except Exception as exc:
            last_error = str(exc)
            output_path.unlink(missing_ok=True)

            logger.warning(
                "TTS attempt %d/%d failed: %s",
                attempt,
                max_attempts,
                last_error,
            )

            if attempt < max_attempts:
                time.sleep(attempt * 2)

    logger.error(
        "TTS failed after %d attempts: %s",
        max_attempts,
        last_error,
    )

    return None, last_error or "Speech generation failed."


# --------------------------------------------------
# Audio upload handling
# --------------------------------------------------

def save_upload(upload: UploadFile) -> Path:
    suffix = Path(upload.filename or "").suffix.lower()

    if suffix not in ALLOWED_AUDIO_EXTENSIONS:
        logger.warning(
            "Rejected audio upload: filename=%r, content_type=%r",
            upload.filename,
            upload.content_type,
        )

        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported audio file extension. "
                "Use WAV, MP3, M4A, OGG, FLAC, WEBM, AAC, 3GP, or MP4."
            ),
        )

    destination = TEMP_DIR / f"{uuid4().hex}{suffix}"

    try:
        with destination.open("wb") as output_file:
            shutil.copyfileobj(upload.file, output_file)

        size = destination.stat().st_size

        if size == 0:
            destination.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail="Uploaded audio file is empty.",
            )

        logger.info(
            "Audio saved: %s (%d bytes, original=%r)",
            destination.name,
            size,
            upload.filename,
        )

        return destination

    except HTTPException:
        raise

    except Exception as exc:
        destination.unlink(missing_ok=True)
        logger.exception("Could not save uploaded audio")

        raise HTTPException(
            status_code=500,
            detail="Could not save the uploaded audio.",
        ) from exc


# --------------------------------------------------
# Document upload handling
# --------------------------------------------------

def get_safe_filename(upload: UploadFile) -> str:
    """Extract a filename without accepting directory components."""

    filename = Path(upload.filename or "").name.strip()

    if not filename or filename in {".", ".."}:
        raise ValueError("A valid filename is required.")

    return filename


@app.post("/documents/upload")
def upload_documents(
    files: list[UploadFile] = File(...),
    client_id: str = Depends(get_client_id),
):
    """
    Upload and ingest up to three documents in one request.

    Original uploaded files are temporary. Indexed chunks and metadata
    remain in Qdrant and SQLite after the original file is deleted.

    Each file receives its own result, allowing partial batch success.
    """

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Select at least one document.",
        )

    if len(files) > MAX_DOCUMENTS_PER_BATCH:
        for upload in files:
            upload.file.close()

        raise HTTPException(
            status_code=400,
            detail="You can upload a maximum of 3 documents at a time.",
        )

    results = []

    for upload in files:
        temporary_path = None
        filename = upload.filename or ""

        try:
            filename = get_safe_filename(upload)
            suffix = Path(filename).suffix.lower()

            if suffix not in SUPPORTED_EXTENSIONS:
                supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))

                results.append({
                    "filename": filename,
                    "success": False,
                    "detail": (
                        f"Unsupported file type: {suffix or '(none)'}. "
                        f"Supported types: {supported}"
                    ),
                })
                continue

            # Use a unique physical filename to avoid collisions.
            temporary_path = TEMP_DIR / f"{uuid4().hex}{suffix}"

            with temporary_path.open("wb") as output_file:
                shutil.copyfileobj(upload.file, output_file)

            if temporary_path.stat().st_size == 0:
                raise ValueError("Uploaded document is empty.")

            # Keep the original filename in metadata and source labels.
            ingestion_result = ingest_document(
                file_path=str(temporary_path),
                display_filename=filename,
                retain_file=False,
            )

            # Register this user as an owner (also for duplicates).
            add_owner(ingestion_result["document_id"], client_id)

            results.append({
                "filename": ingestion_result["filename"],
                "success": True,
                "document_id": ingestion_result["document_id"],
                "chunks_stored": ingestion_result["chunks_stored"],
                "uploaded_at": ingestion_result["uploaded_at"],
                "duplicate": ingestion_result["duplicate"],
            })

        except Exception:
            logger.exception(
                "Document ingestion failed: %s",
                filename,
            )

            results.append({
                "filename": filename,
                "success": False,
                "detail": "Document ingestion failed. Check the backend logs.",
            })

        finally:
            # Always remove the temporary original, including duplicates.
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

            upload.file.close()

    successful = sum(
        1 for result in results if result["success"]
    )

    return {
        "total": len(files),
        "successful": successful,
        "failed": len(files) - successful,
        "results": results,
    }


# --------------------------------------------------
# Document list
# --------------------------------------------------

@app.get("/documents")
def get_documents(client_id: str = Depends(get_client_id)):
    """Return only the documents uploaded by this user."""

    try:
        owned_ids = get_owned_ids(client_id)

        documents = [
            document
            for document in list_documents()
            if document["document_id"] in owned_ids
        ]

        # Do not expose internal file paths or content hashes to the app.
        public_documents = [
            {
                "document_id": document["document_id"],
                "filename": document["filename"],
                "chunks_stored": document["chunks_stored"],
                "uploaded_at": document["uploaded_at"],
            }
            for document in documents
        ]

        return {
            "total": len(public_documents),
            "documents": public_documents,
        }

    except Exception as exc:
        logger.exception("Could not list documents")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve the document list.",
        ) from exc


# --------------------------------------------------
# Delete document
# --------------------------------------------------

@app.delete("/documents/{document_id}")
def remove_document(
    document_id: str,
    client_id: str = Depends(get_client_id),
):
    """
    Delete a document's Qdrant chunks and SQLite metadata.

    Newly uploaded original files have already been removed after
    ingestion. This endpoint does not delete arbitrary legacy file paths.
    """

    document_id = document_id.strip()

    if not document_id:
        raise HTTPException(
            status_code=400,
            detail="Document ID cannot be empty.",
        )

    require_owner(document_id, client_id)

    document = get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        # If another user also owns this document, only remove it
        # from this user's list and keep the indexed data.
        if count_owners(document_id) > 1:
            remove_owner(document_id, client_id)

            return {
                "deleted": True,
                "document_id": document_id,
                "filename": document["filename"],
                "message": "Document removed from your list.",
            }

        deleted = delete_document(document_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Document not found.",
            )

        remove_owner(document_id, client_id)

        return {
            "deleted": True,
            "document_id": document_id,
            "filename": document["filename"],
            "message": "Document metadata and indexed chunks deleted.",
        }

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception(
            "Failed to delete document: %s",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Document deletion failed. "
                "The document may still be available."
            ),
        ) from exc


# --------------------------------------------------
# Health checks
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Awaaz AI API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# --------------------------------------------------
# Text question -> RAG -> TTS
# --------------------------------------------------

@app.post("/ask")
def ask_question(
    request: AskRequest,
    client_id: str = Depends(get_client_id),
):
    question = request.question.strip()
    document_id = request.document_id.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    if not document_id:
        raise HTTPException(
            status_code=400,
            detail="Document ID cannot be empty.",
        )

    require_owner(document_id, client_id)

    result = create_answer(
        question=question,
        document_id=document_id,
        top_k=request.top_k,
    )

    response_language = normalize_tts_language(
        request.language,
        question,
    )

    answer_text = clean_markdown(result["answer"])
    sources = result.get("sources", [])

    if not sources:
        answer_text = get_fallback_message(response_language)

    audio_url, audio_error = create_audio(
        text=answer_text,
        language=response_language,
    )

    return {
        "question": question,
        "answer": answer_text,
        "sources": public_sources(sources),
        "audio_url": audio_url,
        "audio_error": audio_error,
    }


# --------------------------------------------------
# Audio upload -> Speech-to-text
# --------------------------------------------------

@app.post("/transcribe")
def transcribe_audio(file: UploadFile = File(...)):
    audio_path = save_upload(file)

    try:
        result = transcriber.transcribe(str(audio_path))

        if not result.get("text", "").strip():
            raise HTTPException(
                status_code=422,
                detail="No speech could be detected in the audio.",
            )

        return result

    except HTTPException:
        raise

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=400,
            detail="Audio file could not be processed.",
        ) from exc

    except Exception as exc:
        logger.exception("Audio transcription failed")

        raise HTTPException(
            status_code=500,
            detail="Speech transcription failed.",
        ) from exc

    finally:
        audio_path.unlink(missing_ok=True)
        file.file.close()


# --------------------------------------------------
# Audio upload -> STT -> RAG -> TTS
# --------------------------------------------------

@app.post("/voice-ask")
def voice_ask(
    document_id: str,
    top_k: int = 3,
    language: str | None = None,
    file: UploadFile = File(...),
    client_id: str = Depends(get_client_id),
):
    document_id = document_id.strip()

    if not document_id:
        raise HTTPException(
            status_code=400,
            detail="Document ID cannot be empty.",
        )

    if not 1 <= top_k <= 10:
        raise HTTPException(
            status_code=400,
            detail="top_k must be between 1 and 10.",
        )

    require_owner(document_id, client_id)

    audio_path = save_upload(file)

    try:
        # 1. Speech-to-text
        transcript_result = transcriber.transcribe(str(audio_path))

        question = transcript_result.get("text", "").strip()

        if not question:
            raise HTTPException(
                status_code=422,
                detail="No speech could be detected in the audio.",
            )

        detected_language = transcript_result.get("language")

        # 2. Select response language from the request or detected speech.
        response_language = normalize_tts_language(
            language or detected_language,
            question,
        )

        # 3. Retrieve information and generate an answer.
        answer_result = create_answer(
            question=question,
            document_id=document_id,
            top_k=top_k,
        )

        answer_text = clean_markdown(answer_result["answer"])
        sources = answer_result.get("sources", [])

        # 4. Localized fallback if no relevant sources were retrieved.
        if not sources:
            answer_text = get_fallback_message(response_language)

        # 5. Generate audio in the selected language.
        audio_url, audio_error = create_audio(
            text=answer_text,
            language=response_language,
        )

        return {
            "transcript": question,
            "detected_language": detected_language,
            "tts_language": response_language,
            "answer": answer_text,
            "sources": public_sources(sources),
            "audio_url": audio_url,
            "audio_error": audio_error,
        }

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Voice question pipeline failed")

        raise HTTPException(
            status_code=500,
            detail="Voice question processing failed.",
        ) from exc

    finally:
        audio_path.unlink(missing_ok=True)
        file.file.close()