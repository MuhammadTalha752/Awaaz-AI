
from groq import Groq

from app.llm.groq_client import create_groq_client


MODEL_NAME = "openai/gpt-oss-20b"


NORMALIZATION_PROMPT = """
You normalize speech-to-text transcripts for a Pakistani voice assistant.

Convert Urdu or Hindi-script speech into readable Roman Urdu mixed with English.

Rules:
1. Write Urdu/Hindustani speech in Latin script using natural Roman Urdu.
2. Preserve English technical terms, app names, acronyms, and proper nouns.
3. Preserve all numbers, amounts, dates, OTPs, CNIC values, and names.
4. Preserve negation, questions, requests, and the speaker's original meaning.
5. Do not translate the transcript into English.
6. Do not explain, summarize, or paraphrase the transcript.
7. Do not add information that is not present in the input.
8. Correct obvious script-related spelling errors only when the intended word is clear.
9. If a word is unclear, do not guess a replacement.
10. Return only the normalized transcript.

Examples:

Input: میرا اکاؤنٹ لاگ ان نہیں ہو رہا
Output: Mera account login nahi ho raha.

Input: Please مجھے OTP کا مسئلہ بتائیں
Output: Please mujhe OTP ka masla batayein.

Input: यार मेरा इंटरनेट स्लो है और बार बार क्रैश हो रहा है, क्या करूं?
Output: Yaar mera internet slow hai aur baar baar crash ho raha hai, kya karun.
"""


def contains_non_ascii(text: str) -> bool:
    """Return True if text contains characters outside ASCII."""
    return any(ord(character) > 127 for character in text)


class TranscriptNormalizer:
    """Normalize Urdu/Hindi-script transcripts into Roman Urdu."""

    def __init__(self, client: Groq | None = None):
        self.client = client or create_groq_client()

    def normalize(self, transcript: str) -> str:
        """
        Normalize Urdu/Hindi-script transcripts.

        English and already Romanized transcripts are preserved.
        If Groq fails or returns an empty response twice, return the
        original transcript rather than stopping the evaluation.
        """
        if not transcript or not transcript.strip():
            return ""

        transcript = transcript.strip()

        # Preserve English and already Romanized transcripts.
        # Roman Urdu also uses ASCII, so it is preserved as received.
        if not contains_non_ascii(transcript):
            return transcript

        # Try Groq at most twice.
        for attempt in range(2):
            try:
                response = self.client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {
                            "role": "system",
                            "content": NORMALIZATION_PROMPT,
                        },
                        {
                            "role": "user",
                            "content": transcript,
                        },
                    ],
                    temperature=0,
                )

                normalized = response.choices[0].message.content

                if normalized and normalized.strip():
                    return normalized.strip()

                print(
                    f"Warning: Groq returned an empty response "
                    f"(attempt {attempt + 1}/2)."
                )

            except Exception as error:
                print(
                    f"Warning: Groq request failed "
                    f"(attempt {attempt + 1}/2): "
                    f"{type(error).__name__}: {error}"
                )

        # Fallback: preserve the original transcript.
        print("Warning: Returning the original transcript.")
        return transcript


if __name__ == "__main__":
    normalizer = TranscriptNormalizer()

    test_transcripts = [
        "میرا اکاؤنٹ لاگ ان نہیں ہو رہا",
        "Please مجھے OTP کا مسئلہ بتائیں",
        "My account login nahi ho raha",
        "Explain retrieval augmented generation in simple words.",
        "यार मेरा इंटरनेट स्लो है और बार बार क्रैश हो रहा है، क्या करूं؟",
    ]

    for transcript in test_transcripts:
        print(f"\nInput:  {transcript}")

        try:
            print(f"Output: {normalizer.normalize(transcript)}")
        except Exception as error:
            print(f"ERROR: {type(error).__name__}: {error}")
