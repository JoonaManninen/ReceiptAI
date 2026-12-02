import mimetypes
import os
from pathlib import Path

from google import genai
from google.genai import types

from core.schemas import Receipt

FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.8-pro"]

def extract_receipt_from_file(
    file_path: str | Path,
    models: list[str] | None = None,
) -> Receipt:
    """
    Sends a receipt image (JPG/PNG/WEBP) or PDF to Gemini Vision with a strict
    15-second timeout and model fallback so requests never hang indefinitely.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Receipt file not found: {path}")

    mime_type, _ = mimetypes.guess_type(path)
    if not mime_type:
        mime_type = "application/pdf" if path.suffix.lower() == ".pdf" else "image/jpeg"

    # 15-second timeout prevents silent hangs during API spikes
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=15_000),
    )
    file_bytes = path.read_bytes()

    prompt = (
        "Extract all receipt or invoice details accurately from this document. "
        "Normalize the date to YYYY-MM-DD. If a field like VAT or unit price is not visible, leave it null."
    )

    last_error: Exception | None = None
    for model_name in models or FALLBACK_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Receipt,
                    temperature=0.0,
                ),
            )
            return response.parsed
        except Exception as exc:
            last_error = exc
            print(f"Model {model_name} failed ({type(exc).__name__}), trying fallback...")

    raise RuntimeError(f"All Gemini models failed to extract receipt: {last_error}")