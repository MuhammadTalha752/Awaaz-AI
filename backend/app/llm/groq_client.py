
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


# Resolve backend/.env reliably, regardless of the working directory.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BACKEND_DIR / ".env"

load_dotenv(ENV_PATH, override=True)


def create_groq_client() -> Groq:
    """Create a Groq client using the API key in backend/.env."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError(
            f"GROQ_API_KEY is missing or not configured in {ENV_PATH}"
        )

    return Groq(api_key=api_key)


def test_groq_connection() -> None:
    """Send a small request to verify Groq API connectivity."""
    client = create_groq_client()

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "user",
                "content": "Reply with exactly: Groq connection successful",
            }
        ],
        temperature=0,
    )

    answer = response.choices[0].message.content

    print("Groq API connection successful.")
    print("Model response:", answer)


if __name__ == "__main__":
    try:
        test_groq_connection()
    except Exception as error:
        print(
            f"Groq API test failed: "
            f"{type(error).__name__}: {error}"
        )
