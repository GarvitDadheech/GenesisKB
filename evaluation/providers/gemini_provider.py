"""Google Gemini 2.0 Flash STT provider.

Uses the google-genai SDK (same package as existing transcription_engine).
Uploads audio via the Files API, then generates a transcription via gemini-2.0-flash.
"""

import asyncio
import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

TRANSCRIPTION_PROMPT = (
    "Transcribe this audio exactly. Output only the transcript with no commentary, "
    "no timestamps, no speaker labels unless clearly distinguishable. "
    "Preserve proper nouns, technical terms, and Bitcoin-specific terminology accurately."
)


@dataclass
class ProviderResult:
    text: str
    processing_time_seconds: float
    cost_usd: Optional[float]
    provider: str = "gemini-2.0-flash"
    error: Optional[str] = None


def _upload_and_transcribe(api_key: str, audio_path: str) -> tuple[str, float]:
    """Upload audio and transcribe using google-genai SDK."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    logger.info(f"(gemini) Uploading {audio_path}...")
    with open(audio_path, "rb") as f:
        audio_bytes = f.read()

    # Use inline data for files under ~20MB, Files API for larger
    file_size = os.path.getsize(audio_path)
    ext = os.path.splitext(audio_path)[1].lower()
    mime = "audio/mpeg" if ext == ".mp3" else "audio/wav"

    if file_size < 20 * 1024 * 1024:
        # Inline upload
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=[
                TRANSCRIPTION_PROMPT,
                types.Part.from_bytes(data=audio_bytes, mime_type=mime),
            ],
        )
    else:
        # Files API for larger files
        uploaded = client.files.upload(
            file=audio_path,
            config=types.UploadFileConfig(mime_type=mime),
        )
        logger.info(f"(gemini) Upload complete: {uploaded.name}")
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=[TRANSCRIPTION_PROMPT, uploaded],
        )
        try:
            client.files.delete(name=uploaded.name)
        except Exception as e:
            logger.warning(f"(gemini) Could not delete uploaded file: {e}")

    # Rough cost estimate: ~$0.001/min at 128kbps
    estimated_minutes = file_size / (1024 * 1024)
    estimated_cost = round(estimated_minutes * 0.001, 4)

    return response.text, estimated_cost


async def transcribe(audio_path: str, language: str = "en") -> ProviderResult:
    """Transcribe audio using Gemini 2.0 Flash."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return ProviderResult(
            text="", processing_time_seconds=0, cost_usd=None,
            error="GEMINI_API_KEY (or GOOGLE_API_KEY) not set"
        )

    start = time.monotonic()
    try:
        logger.info(f"(gemini) Starting transcription of {audio_path}")
        text, cost = await asyncio.get_event_loop().run_in_executor(
            None, _upload_and_transcribe, api_key, audio_path
        )
        elapsed = time.monotonic() - start
        logger.info(f"(gemini) Done in {elapsed:.1f}s, estimated cost ~${cost:.4f}")
        return ProviderResult(text=text, processing_time_seconds=elapsed, cost_usd=cost)
    except Exception as e:
        elapsed = time.monotonic() - start
        logger.error(f"(gemini) Transcription failed: {e}")
        return ProviderResult(
            text="", processing_time_seconds=elapsed, cost_usd=None, error=str(e)
        )
