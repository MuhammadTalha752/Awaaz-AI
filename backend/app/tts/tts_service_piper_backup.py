from pathlib import Path
import re
import subprocess
import sys
import tempfile


# Backend directory
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Urdu Piper voice
URDU_MODEL = (
    BACKEND_DIR
    / "models"
    / "piper"
    / "ur_PK_aegis_female"
    / "ur_PK-aegis_female-medium.onnx"
)
URDU_CONFIG = URDU_MODEL.with_suffix(".onnx.json")

# English Piper voice
ENGLISH_MODEL = (
    BACKEND_DIR
    / "models"
    / "piper"
    / "en_US_lessac_female"
    / "en_US-lessac-medium.onnx"
)
ENGLISH_CONFIG = ENGLISH_MODEL.with_suffix(".onnx.json")


class PiperTTSService:
    """Generate WAV audio using local Urdu and English Piper voices."""

    def __init__(self):
        self.urdu_model = URDU_MODEL
        self.urdu_config = URDU_CONFIG

        self.english_model = ENGLISH_MODEL
        self.english_config = ENGLISH_CONFIG

        # Adjusted English voice settings
        # Lower noise values may reduce variation.
        # Higher length_scale makes speech slower.
        self.english_settings = {
            "noise_scale": "0.35",
            "noise_w_scale": "0.50",
            "length_scale": "1.10",
        }

    @staticmethod
    def detect_language(text: str) -> str:
        """Detect Urdu script; default to English otherwise."""
        urdu_pattern = r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]"

        if re.search(urdu_pattern, text):
            return "ur"

        return "en"

    def generate_speech(
        self,
        text: str,
        output_path: str | Path,
        language: str | None = None,
    ) -> Path:
        """Generate speech and return the output WAV path."""

        text = text.strip()

        if not text:
            raise ValueError("Text cannot be empty.")

        language = (language or self.detect_language(text)).lower()

        if language in ("ur", "urdu"):
            model = self.urdu_model
            config = self.urdu_config
            settings = {}

        elif language in ("en", "english"):
            model = self.english_model
            config = self.english_config
            settings = self.english_settings

        else:
            raise ValueError(
                "Unsupported language. Use 'ur' or 'en'."
            )

        if not model.is_file():
            raise FileNotFoundError(
                f"Piper model not found: {model}"
            )

        if not config.is_file():
            raise FileNotFoundError(
                f"Piper config not found: {config}"
            )

        output_path = Path(output_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory() as temp_dir:
            input_file = Path(temp_dir) / "input.txt"
            input_file.write_text(text, encoding="utf-8")

            command = [
                sys.executable,
                "-m",
                "piper",
                "--model",
                str(model),
                "--config",
                str(config),
                "--input_file",
                str(input_file),
                "--output_file",
                str(output_path),
            ]

            # Apply tuned settings only to English
            for option, value in settings.items():
                command.extend([f"--{option}", value])

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )

            if result.returncode != 0:
                raise RuntimeError(
                    "Piper speech generation failed: "
                    f"{result.stderr.strip()}"
                )

        if (
            not output_path.is_file()
            or output_path.stat().st_size == 0
        ):
            raise RuntimeError(
                "Piper did not create the audio file."
            )

        return output_path
