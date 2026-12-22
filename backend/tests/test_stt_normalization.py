
import csv
import sys
from pathlib import Path
from time import perf_counter

# Make the backend directory importable when running this file directly.
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.llm.transcript_normalizer import TranscriptNormalizer
from app.stt.transcriber import SpeechTranscriber


AUDIO_DIR = PROJECT_DIR / "evaluation" / "stt" / "audio"
OUTPUT_CSV = PROJECT_DIR / "evaluation" / "stt" / "normalization_results.csv"


def main():
    audio_files = sorted(
        path
        for path in AUDIO_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in {".ogg", ".wav", ".mp3", ".m4a"}
    )

    if not audio_files:
        print(f"No audio files found in: {AUDIO_DIR}")
        return

    print(f"Audio files found: {len(audio_files)}")
    print("Loading Whisper Medium model...")
    transcriber = SpeechTranscriber(
        model_size="medium",
        device="cpu",
        compute_type="int8",
    )

    print("Initializing Groq normalizer...")
    normalizer = TranscriptNormalizer()

    rows = []

    for index, audio_path in enumerate(audio_files, start=1):
        print(f"\n[{index}/{len(audio_files)}] {audio_path.name}")
        start = perf_counter()

        try:
            whisper_result = transcriber.transcribe(str(audio_path))
            original_text = whisper_result["text"]

            normalized_text = normalizer.normalize(original_text)
            total_seconds = round(perf_counter() - start, 2)

            rows.append({
                "filename": audio_path.name,
                "detected_language": whisper_result["language"],
                "language_probability": whisper_result["language_probability"],
                "audio_duration_seconds": whisper_result["audio_duration_seconds"],
                "whisper_processing_seconds": whisper_result["processing_time_seconds"],
                "normalization_total_seconds": total_seconds,
                "whisper_transcript": original_text,
                "normalized_transcript": normalized_text,
                "status": "success",
                "error": "",
            })

            print("Language:", whisper_result["language"])
            print("Whisper:", original_text)
            print("Normalized:", normalized_text)

        except Exception as error:
            rows.append({
                "filename": audio_path.name,
                "detected_language": "",
                "language_probability": "",
                "audio_duration_seconds": "",
                "whisper_processing_seconds": "",
                "normalization_total_seconds": round(perf_counter() - start, 2),
                "whisper_transcript": "",
                "normalized_transcript": "",
                "status": "failed",
                "error": f"{type(error).__name__}: {error}",
            })
            print("ERROR:", type(error).__name__, error)

        # Save after each file so completed results are not lost if a later file fails.
        with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    print("\nEvaluation finished.")
    print("Results saved to:", OUTPUT_CSV)
    print("Successful:", sum(row["status"] == "success" for row in rows))
    print("Failed:", sum(row["status"] == "failed" for row in rows))


if __name__ == "__main__":
    main()
