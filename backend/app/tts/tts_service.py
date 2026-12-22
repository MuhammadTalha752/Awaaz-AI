"""app/tts/tts_service.py  (no subprocess, hard timeout, timing log)"""
import asyncio
import logging
import re
from pathlib import Path
from time import perf_counter

import edge_tts

logger = logging.getLogger(__name__)

# One attempt never waits longer than this (it used to be 180 seconds).
TTS_TIMEOUT_SECONDS = 60


class EdgeTTSService:
    """Generate Urdu and English speech using Microsoft Edge TTS."""

    URDU_VOICE = "ur-PK-UzmaNeural"
    ENGLISH_VOICE = "en-US-JennyNeural"

    def __init__(self):
        # Keep the tested English voice settings.
        self.english_settings = {
            "rate": "-8%",
            "pitch": "-2Hz",
        }

    @staticmethod
    def detect_language(text: str) -> str:
        """Detect Urdu script; default to English otherwise."""
        urdu_pattern = r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]"

        if re.search(urdu_pattern, text):
            return "ur"

        return "en"

    @staticmethod
    async def _synthesize(
        text: str,
        voice: str,
        settings: dict,
        output_path: Path,
    ) -> None:
        communicate = edge_tts.Communicate(text, voice, **settings)
        await communicate.save(str(output_path))

    def generate_speech(
        self,
        text: str,
        output_path: str | Path,
        language: str | None = None,
    ) -> Path:
        """Generate MP3 speech and return its path."""

        text = text.strip()

        if not text:
            raise ValueError("Text cannot be empty.")

        language = (language or self.detect_language(text)).lower()

        if language.startswith("ur"):
            voice = self.URDU_VOICE
            settings = {}

        elif language.startswith("en"):
            voice = self.ENGLISH_VOICE
            settings = dict(self.english_settings)

        else:
            raise ValueError(
                "Unsupported language. Use Urdu ('ur') or English ('en')."
            )

        output_path = Path(output_path).resolve()

        if output_path.suffix.lower() != ".mp3":
            raise ValueError("Edge TTS output path must end with .mp3.")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        started = perf_counter()

        try:
            # Called from a worker thread (sync FastAPI endpoint), so it is
            # safe to create a fresh event loop here.
            asyncio.run(
                asyncio.wait_for(
                    self._synthesize(text, voice, settings, output_path),
                    timeout=TTS_TIMEOUT_SECONDS,
                )
            )
        except asyncio.TimeoutError as exc:
            output_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"Edge TTS timed out after {TTS_TIMEOUT_SECONDS}s "
                "(check the internet connection)."
            ) from exc
        except Exception as exc:
            output_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"Edge TTS speech generation failed: {exc}"
            ) from exc

        if not output_path.is_file() or output_path.stat().st_size == 0:
            output_path.unlink(missing_ok=True)
            raise RuntimeError("Edge TTS did not create a valid audio file.")

        logger.info(
            "TTS[%s]: %d chars -> %d bytes in %.1fs",
            language,
            len(text),
            output_path.stat().st_size,
            perf_counter() - started,
        )

        return output_path