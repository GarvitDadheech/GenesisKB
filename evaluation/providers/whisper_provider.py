"""OpenAI Whisper API provider using whisper-large-v3.

Whisper-large-v3 achieves 6.43% WER on the HuggingFace Open ASR Leaderboard,
vs ~20% for whisper-tiny. We use the OpenAI API endpoint (not local inference)
for reproducibility and to avoid GPU requirements.

Cost: $0.006 per minute of audio.
Chunking: if audio file > 24MB, split into 10-min segments via pydub.
"""

import asyncio
import logging
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

WHISPER_COST_PER_MINUTE = 0.006  # USD
MAX_FILE_SIZE_BYTES = 24 * 1024 * 1024  # 24 MB
CHUNK_DURATION_MINUTES = 10


@dataclass
class ProviderResult:
    text: str
    processing_time_seconds: float
    cost_usd: Optional[float]
    provider: str = "openai-whisper"
    error: Optional[str] = None


def _chunk_audio(audio_path: str, chunk_dir: str) -> list[str]:
    """Split audio into 10-minute segments using pydub."""
    try:
        from pydub import AudioSegment
    except ImportError:
        raise RuntimeError("pydub is required for chunking: pip install pydub")

    audio = AudioSegment.from_file(audio_path)
    chunk_ms = CHUNK_DURATION_MINUTES * 60 * 1000
    os.makedirs(chunk_dir, exist_ok=True)
    chunks = []
    for i, start in enumerate(range(0, len(audio), chunk_ms)):
        chunk = audio[start : start + chunk_ms]
        chunk_path = os.path.join(chunk_dir, f"chunk_{i:04d}.mp3")
        chunk.export(chunk_path, format="mp3")
        chunks.append(chunk_path)
        logger.debug(f"(whisper) chunk {i}: {chunk_path}")
    return chunks


def _transcribe_file(client, audio_path: str) -> tuple[str, float]:
    """Transcribe a single audio file. Returns (text, duration_minutes).

    The OpenAI API exposes the model as 'whisper-1' (maps to large-v3 internally).
    whisper-large-v3 is the HuggingFace local model name, not the API model name.
    """
    file_size = os.path.getsize(audio_path)

    with open(audio_path, "rb") as f:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            response_format="text",
        )
    # Estimate duration from file size (rough: 1 MB ≈ 1 min for 128kbps MP3)
    duration_min = file_size / (1024 * 1024)
    return str(response), duration_min


async def transcribe(audio_path: str, language: str = "en") -> ProviderResult:
    """Transcribe audio using OpenAI whisper-large-v3 API."""
    import openai

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return ProviderResult(
            text="", processing_time_seconds=0, cost_usd=None,
            error="OPENAI_API_KEY not set"
        )

    client = openai.OpenAI(api_key=api_key)
    start = time.monotonic()

    try:
        file_size = os.path.getsize(audio_path)
        logger.info(
            f"(whisper) Starting transcription of {audio_path} "
            f"({file_size / 1024 / 1024:.1f} MB)"
        )

        if file_size > MAX_FILE_SIZE_BYTES:
            chunk_dir = str(Path(audio_path).with_suffix("")) + "_whisper_chunks"
            chunk_paths = await asyncio.get_event_loop().run_in_executor(
                None, _chunk_audio, audio_path, chunk_dir
            )
            logger.info(f"(whisper) Split into {len(chunk_paths)} chunks")
            texts = []
            total_minutes = 0.0
            for chunk_path in chunk_paths:
                text, mins = await asyncio.get_event_loop().run_in_executor(
                    None, _transcribe_file, client, chunk_path
                )
                texts.append(text)
                total_minutes += mins
            full_text = " ".join(texts)
        else:
            full_text, total_minutes = await asyncio.get_event_loop().run_in_executor(
                None, _transcribe_file, client, audio_path
            )

        elapsed = time.monotonic() - start
        cost = round(total_minutes * WHISPER_COST_PER_MINUTE, 4)
        logger.info(
            f"(whisper) Done in {elapsed:.1f}s, ~{total_minutes:.1f} min, cost ~${cost:.4f}"
        )
        return ProviderResult(
            text=full_text,
            processing_time_seconds=elapsed,
            cost_usd=cost,
        )

    except Exception as e:
        elapsed = time.monotonic() - start
        logger.error(f"(whisper) Transcription failed: {e}")
        return ProviderResult(
            text="", processing_time_seconds=elapsed, cost_usd=None, error=str(e)
        )
