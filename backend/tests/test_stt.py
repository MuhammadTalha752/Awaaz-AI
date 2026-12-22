
import json
import sys
from pathlib import Path

from app.stt.transcriber import SpeechTranscriber


def main():
    if len(sys.argv) < 2:
        print(
            'Usage: python -m tests.test_stt "path/to/audio.wav"'
        )
        raise SystemExit(1)

    audio_path = Path(sys.argv[1]).expanduser()

    if not audio_path.is_file():
        print(f"Error: Audio file not found: {audio_path}")
        raise SystemExit(1)

    print("=" * 60)
    print("Awaaz AI - Speech-to-Text Test")
    print("=" * 60)
    print(f"Audio file: {audio_path.resolve()}")
    print("Model: medium")
    print("Device: CPU")
    print("Compute type: int8")
    print("\nLoading Whisper model...")

    try:
        transcriber = SpeechTranscriber(
            model_size="medium",
            device="cpu",
            compute_type="int8",
        )

        print("Model loaded successfully.")
        print("\nTranscribing audio...")

        result = transcriber.transcribe(str(audio_path))

        print("\n" + "=" * 60)
        print("TRANSCRIPTION RESULT")
        print("=" * 60)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    except FileNotFoundError as error:
        print(f"\nFile error: {error}")
        raise SystemExit(1)

    except Exception as error:
        print(f"\nTranscription failed: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
