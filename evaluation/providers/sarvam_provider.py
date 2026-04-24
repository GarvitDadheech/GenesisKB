"""Sarvam saaras:v3 STT provider.

Supports Indian regional languages natively (hi, ta, kn, te, ml, bn, gu, mr)
and English with Indian accent (en-IN). Falls back to translate mode for
non-Indian, non-English content.

Note: Sarvam API has a 30-second audio limit per request. Longer files are
split into 30-second chunks, transcribed individually, and concatenated.

SDK method call order:
  1. client.speech_to_text.transcribe(file=..., model="saaras:v3", ...)
  2. On failure: client.asr(file=..., model="saaras:v3")  [older SDK versions]
"""

import logging
import os
import tempfile
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

INDIAN_LANGUAGES = {"hi", "ta", "kn", "te", "ml", "bn", "gu", "mr"}
LANGUAGE_CODE_MAP = {
    "hi": "hi-IN", "ta": "ta-IN", "kn": "kn-IN", "te": "te-IN",
    "ml": "ml-IN", "bn": "bn-IN", "gu": "gu-IN", "mr": "mr-IN",
    "en": "en-IN",
}
# Sarvam API maximum per request
SARVAM_MAX_SECONDS = 29


@dataclass
class ProviderResult:
    text: str
    processing_time_seconds: float
    cost_usd: Optional[float]
    provider: str = "sarvam-saaras-v3"
    error: Optional[str] = None


def _determine_mode(language: str) -> tuple[str, str]:
    lang = language.lower().split("-")[0]
    if lang in INDIAN_LANGUAGES or lang == "en":
        return "transcribe", LANGUAGE_CODE_MAP.get(lang, "en-IN")
    return "translate", "en-IN"


def _split_audio_chunks(audio_path: str, chunk_seconds: int = SARVAM_MAX_SECONDS) -> list[str]:
    """Split audio into chunks of at most chunk_seconds each."""
    try:
        from pydub import AudioSegment
    except ImportError:
        raise RuntimeError("pydub required: pip install pydub")

    audio = AudioSegment.from_file(audio_path)
    chunk_ms = chunk_seconds * 1000
    chunks = []
    tmp_dir = tempfile.mkdtemp(prefix="sarvam_chunks_")

    for i, start in enumerate(range(0, len(audio), chunk_ms)):
        chunk = audio[start: start + chunk_ms]
        chunk_path = os.path.join(tmp_dir, f"chunk_{i:04d}.mp3")
        chunk.export(chunk_path, format="mp3")
        chunks.append(chunk_path)

    logger.debug(f"(sarvam) Split into {len(chunks)} chunks of {chunk_seconds}s each")
    return chunks


def _call_sarvam_single(client, audio_path: str, mode: str, language_code: str) -> str:
    """Call Sarvam API for a single audio file with primary+fallback."""
    primary_err = None
    with open(audio_path, "rb") as f:
        try:
            response = client.speech_to_text.transcribe(
                file=f,
                model="saaras:v3",
                mode=mode,
                language_code=language_code,
            )
            if hasattr(response, "transcript"):
                return response.transcript
            if isinstance(response, dict):
                return response.get("transcript", "")
            return str(response)
        except Exception as e:
            primary_err = e
            logger.warning(f"(sarvam) Primary call failed: {e}. Trying fallback...")

    # Fallback — older SDK versions
    try:
        with open(audio_path, "rb") as f:
            response = client.asr(file=f, model="saaras:v2")
        if hasattr(response, "transcript"):
            return response.transcript
        if isinstance(response, dict):
            return response.get("transcript", "")
        return str(response)
    except AttributeError:
        raise RuntimeError(
            f"Sarvam SDK has no .asr() method. Primary error was: {primary_err}"
        )
    except Exception as fallback_err:
        raise RuntimeError(
            f"Both Sarvam calls failed. Primary: {primary_err}. Fallback: {fallback_err}"
        )


async def transcribe(audio_path: str, language: str = "en") -> ProviderResult:
    """Transcribe audio using Sarvam saaras:v3, with chunking for long audio."""
    import asyncio

    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        return ProviderResult(
            text="", processing_time_seconds=0, cost_usd=None,
            error="SARVAM_API_KEY not set"
        )

    start = time.monotonic()
    try:
        from sarvamai import SarvamAI
        client = SarvamAI(api_subscription_key=api_key)

        mode, language_code = _determine_mode(language)
        logger.info(
            f"(sarvam) Starting transcription of {audio_path} "
            f"[lang={language}, mode={mode}, lang_code={language_code}]"
        )

        # Always chunk — Sarvam has 30s limit per request
        chunk_paths = await asyncio.get_event_loop().run_in_executor(
            None, _split_audio_chunks, audio_path
        )
        logger.info(f"(sarvam) Processing {len(chunk_paths)} chunks…")

        texts = []
        for i, chunk_path in enumerate(chunk_paths):
            logger.debug(f"(sarvam) chunk {i + 1}/{len(chunk_paths)}")
            text = await asyncio.get_event_loop().run_in_executor(
                None, _call_sarvam_single, client, chunk_path, mode, language_code
            )
            texts.append(text)
            # Clean up chunk
            try:
                os.remove(chunk_path)
            except OSError:
                pass

        full_text = " ".join(t for t in texts if t)
        elapsed = time.monotonic() - start
        logger.info(f"(sarvam) Done in {elapsed:.1f}s, {len(full_text)} chars")
        return ProviderResult(text=full_text, processing_time_seconds=elapsed, cost_usd=None)

    except Exception as e:
        elapsed = time.monotonic() - start
        logger.error(f"(sarvam) Transcription failed after {elapsed:.1f}s: {e}")
        return ProviderResult(
            text="", processing_time_seconds=elapsed, cost_usd=None, error=str(e)
        )
