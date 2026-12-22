"""app/stt/transcriber.py  (faster, with timing logs)"""
import ast
import logging
import re
import unicodedata
from pathlib import Path
from time import perf_counter

from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)

# Python 3.14 compatibility: `ast.Str` was removed, but the aksharamukha
# library still does `from ast import Str`. This shim must run before
# aksharamukha is imported (it is imported lazily below).
if not hasattr(ast, "Str"):
    ast.Str = ast.Constant

# Short and neutral on purpose. A long, topic-specific prompt (banking words,
# example sentences) slows decoding and can leak into the transcript.
INITIAL_PROMPT = "Urdu and English mixed speech."


def convert_hindi_to_urdu(text: str) -> str:
    """
    Convert Devanagari text to Urdu script and remove diacritics.

    If the conversion fails for any reason, the original text is returned
    so that the voice pipeline does not crash.
    """
    try:
        # Imported here so the server starts fast; loaded on first use only.
        from aksharamukha import transliterate

        converted = transliterate.process(
            "hi-Deva",
            "ur-Arab",
            text,
            param="lang_code",
        )

        return "".join(
            char
            for char in converted
            if not unicodedata.category(char).startswith("M")
        )

    except Exception:
        logger.exception(
            "Devanagari to Urdu conversion failed; using original text"
        )
        return text


def convert_devanagari_runs(text: str) -> str:
    """Convert Devanagari portions while preserving other scripts."""
    pattern = (
        r"[\u0900-\u097F\uA8E0-\uA8FF]+"
        r"(?:\s+[\u0900-\u097F\uA8E0-\uA8FF]+)*"
    )

    return re.sub(
        pattern,
        lambda match: convert_hindi_to_urdu(match.group(0)),
        text,
    )


class SpeechTranscriber:
    """Transcribe speech using Faster Whisper."""

    def __init__(
        self,
        model_size: str = "medium",
        device: str = "cpu",
        compute_type: str = "int8",
    ):
        self.model_size = model_size
        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
        )

    def transcribe(self, audio_path: str) -> dict:
        path = Path(audio_path)

        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")

        start_time = perf_counter()

        segments, info = self.model.transcribe(
            str(path),
            language=None,
            task="transcribe",
            beam_size=1,                       # greedy: much faster than 5
            temperature=0.0,                   # no slow re-decoding fallbacks
            condition_on_previous_text=False,
            vad_filter=True,
            initial_prompt=INITIAL_PROMPT,
        )

        # `segments` is lazy: the real decoding happens while we loop here.
        results = [
            {
                "text": segment.text.strip(),
                "start": round(segment.start, 2),
                "end": round(segment.end, 2),
            }
            for segment in segments
        ]

        decode_time = perf_counter() - start_time

        transcript = " ".join(item["text"] for item in results).strip()

        # Convert only Devanagari text into Urdu script.
        convert_time = 0.0
        if any(
            "\u0900" <= char <= "\u097F" or "\uA8E0" <= char <= "\uA8FF"
            for char in transcript
        ):
            t = perf_counter()
            transcript = convert_devanagari_runs(transcript)
            convert_time = perf_counter() - t

        elapsed = perf_counter() - start_time

        logger.info(
            "STT[%s]: audio=%.1fs decode=%.1fs devanagari->urdu=%.1fs total=%.1fs",
            self.model_size,
            info.duration,
            decode_time,
            convert_time,
            elapsed,
        )

        return {
            "text": transcript,
            "language": info.language,
            "language_probability": round(info.language_probability, 4),
            "audio_duration_seconds": round(info.duration, 2),
            "processing_time_seconds": round(elapsed, 2),
            "segments": results,
        }