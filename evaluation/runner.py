"""Evaluation orchestrator — runs all 7 steps for a YouTube video URL.

Step 1: Download audio using existing MediaProcessor
Step 2: Run 3 STT providers in parallel (asyncio.gather)
Step 3: Fetch reference transcript from bitcointranscripts
Step 4: Compute WER/CER/MER/WIL metrics
Step 5: Bitcoin-domain LLM correction on best provider
Step 6: Structured summarization
Step 7: Emit WebSocket completion event

One provider failure never kills the whole job.
Audio deleted after transcription unless KEEP_AUDIO_FILES=true.
"""

import asyncio
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Optional

# Allow imports from transcription_engine when running from repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "transcription_engine"))

from sqlmodel import select

from evaluation.providers import gemini_provider, sarvam_provider, whisper_provider
from evaluation import corrector, metrics, reference_fetcher, summarizer
from storage.database import get_session, init_db
from storage.models import (
    Summary,
    Transcript,
    TranscriptProvider,
    Video,
    VideoStatus,
)

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[dict], Coroutine[Any, Any, None]]

# Persistent audio folder — survives between runs when KEEP_AUDIO_FILES=true
AUDIO_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "audio")


def _extract_video_id(url: str) -> Optional[str]:
    match = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


async def _run_provider_safe(name: str, coro):
    """Run a provider coroutine and always return a result — never raises."""
    try:
        return await coro
    except Exception as e:
        logger.error(f"Provider {name} raised unhandled exception: {e}")

        class _ErrResult:
            text = ""
            processing_time_seconds = 0.0
            cost_usd = None
            provider = name
            error = str(e)

        return _ErrResult()


async def run_evaluation(
    youtube_url: str,
    conference: str = "",
    year: int = 0,
    language: str = "en",
    progress_cb: Optional[ProgressCallback] = None,
) -> dict:
    """Full evaluation pipeline for a YouTube video."""
    init_db()
    os.makedirs(AUDIO_DIR, exist_ok=True)

    async def emit(step: str, progress: int, **extra):
        msg = {"step": step, "progress": progress, **extra}
        logger.info(f"[pipeline] {msg}")
        if progress_cb:
            await progress_cb(msg)

    video_id = _extract_video_id(youtube_url)
    if not video_id:
        raise ValueError(f"Cannot extract YouTube video ID from: {youtube_url}")

    audio_path: Optional[str] = None

    try:
        # ── Step 1: Download audio ────────────────────────────────────────────
        await emit("downloading", 10)
        from app.media_processor import MediaProcessor

        processor = MediaProcessor()

        logger.info(f"Fetching video info for {video_id}…")
        info = processor.get_youtube_video_info(youtube_url)
        title = info.get("title", video_id)
        duration_seconds = int(info.get("duration", 0))
        logger.info(f"Title: {title!r} ({duration_seconds}s)")

        # Check if we already have a converted mp3 for this video (e.g. from a
        # previous partial run) — skip download and conversion if so.
        import glob as _glob
        from app.utils import slugify as _slugify

        slug = _slugify(title)
        mp3_glob = _glob.glob(os.path.join(AUDIO_DIR, f"*{video_id}*.mp3"))
        mp3_glob += _glob.glob(os.path.join(AUDIO_DIR, f"{slug}*.mp3"))

        if mp3_glob:
            audio_path = mp3_glob[0]
            logger.info(f"Reusing cached audio: {audio_path}")
        else:
            # Delete any leftover partial/full webm from a previous run to
            # prevent yt-dlp HTTP 416 resume errors.
            for stale in _glob.glob(os.path.join(AUDIO_DIR, "*.webm")):
                try:
                    os.remove(stale)
                    logger.debug(f"Removed stale file: {stale}")
                except OSError:
                    pass

            downloaded_path = processor.download_youtube_video(
                youtube_url,
                output_dir=AUDIO_DIR,
                format_selector="bestaudio/best",
            )
            logger.info(f"Downloaded: {downloaded_path}")

            # Convert to mp3 — convert_to_mp3(input, output_path_or_dir)
            if not downloaded_path.endswith(".mp3"):
                audio_path = processor.convert_to_mp3(downloaded_path, AUDIO_DIR)
                try:
                    os.remove(downloaded_path)
                except OSError:
                    pass
            else:
                audio_path = downloaded_path

        logger.info(f"Audio ready: {audio_path}")

        # ── Persist Video record ──────────────────────────────────────────────
        with get_session() as session:
            existing = session.get(Video, video_id)
            if existing:
                existing.status = VideoStatus.transcribing.value
                existing.updated_at = datetime.now(timezone.utc)
            else:
                session.add(Video(
                    id=video_id,
                    title=title,
                    youtube_url=youtube_url,
                    conference=conference,
                    year=year,
                    duration_seconds=duration_seconds,
                    language=language,
                    audio_path=audio_path,
                    status=VideoStatus.transcribing.value,
                ))

        # ── Step 2: Run all 3 providers in parallel ───────────────────────────
        # Set SKIP_PROVIDERS=whisper,gemini to skip quota-exhausted providers
        _skip = {p.strip().lower() for p in os.getenv("SKIP_PROVIDERS", "").split(",") if p.strip()}

        async def _maybe(name: str, short: str, coro):
            if short in _skip:
                logger.info(f"Skipping {name} (in SKIP_PROVIDERS)")

                class _SkipResult:
                    text = ""
                    processing_time_seconds = 0.0
                    cost_usd = None
                    provider = name
                    error = "skipped"

                return _SkipResult()
            return await _run_provider_safe(name, coro)

        await emit("transcribing", 30, provider="all")
        active = [n for n in ["whisper", "gemini", "sarvam"] if n not in _skip]
        logger.info(f"Starting parallel transcription ({', '.join(active) or 'none'})…")

        whisper_result, gemini_result, sarvam_result = await asyncio.gather(
            _maybe("openai-whisper", "whisper",
                   whisper_provider.transcribe(audio_path, language)),
            _maybe("gemini-2.0-flash", "gemini",
                   gemini_provider.transcribe(audio_path, language)),
            _maybe("sarvam-saaras-v3", "sarvam",
                   sarvam_provider.transcribe(audio_path, language)),
        )

        await emit("transcribing", 70)

        provider_results = {
            TranscriptProvider.openai_whisper.value: whisper_result,
            TranscriptProvider.gemini_flash.value: gemini_result,
            TranscriptProvider.sarvam_saaras.value: sarvam_result,
        }

        # Log what each provider returned
        for pname, res in provider_results.items():
            if getattr(res, "error", None):
                logger.warning(f"  {pname}: FAILED — {res.error}")
            else:
                logger.info(f"  {pname}: {len(res.text or '')} chars "
                            f"in {res.processing_time_seconds:.1f}s")

        # Persist transcripts (delete old ones for this video first to allow reruns)
        with get_session() as session:
            old = session.exec(
                select(Transcript).where(Transcript.video_id == video_id)
            ).all()
            for t in old:
                session.delete(t)

            for provider_name, result in provider_results.items():
                session.add(Transcript(
                    video_id=video_id,
                    provider=provider_name,
                    raw_text=result.text or "",
                    processing_time_seconds=result.processing_time_seconds,
                    cost_usd=result.cost_usd,
                ))

        # ── Step 3: Fetch reference transcript ───────────────────────────────
        await emit("evaluating", 75)
        reference_text = None
        with get_session() as session:
            reference_text = reference_fetcher.fetch_reference(
                video_id=video_id,
                title=title,
                session=session,
            )
        logger.info(f"Reference transcript: {'found' if reference_text else 'not found'}")

        # ── Step 4: Compute metrics ───────────────────────────────────────────
        best_provider_name = TranscriptProvider.openai_whisper.value
        metric_results = {}

        if reference_text:
            best_wer = float("inf")
            with get_session() as session:
                for provider_name, result in provider_results.items():
                    if not result.text:
                        continue
                    m = metrics.compute_metrics(reference_text, result.text)
                    metric_results[provider_name] = m
                    logger.info(f"  {provider_name}: WER={m.wer}, CER={m.cer}")

                    tr = session.exec(
                        select(Transcript).where(
                            Transcript.video_id == video_id,
                            Transcript.provider == provider_name,
                        )
                    ).first()
                    if tr:
                        tr.wer = m.wer
                        tr.cer = m.cer
                        tr.mer = m.mer
                        tr.wil = m.wil

                    if m.wer is not None and m.wer < best_wer:
                        best_wer = m.wer
                        best_provider_name = provider_name
        else:
            logger.info("No reference transcript — metrics set to None, defaulting to Whisper")

        logger.info(f"Best provider: {best_provider_name}")

        # ── Step 5: Correct best transcript ──────────────────────────────────
        await emit("correcting", 80)
        # Use best_provider text; fall back to any provider that actually returned text
        best_result = provider_results.get(best_provider_name)
        if not (best_result and best_result.text):
            for pname, res in provider_results.items():
                if res and res.text:
                    best_result = res
                    best_provider_name = pname
                    logger.info(f"Best provider had no text — falling back to {pname}")
                    break
        best_text = (best_result.text if best_result else None) or ""
        corrected_text = None

        if best_text:
            logger.info(f"Correcting {len(best_text)} chars via Azure OpenAI…")
            corrected_text = await asyncio.get_event_loop().run_in_executor(
                None, corrector.correct_transcript, best_text
            )
            if corrected_text:
                with get_session() as session:
                    tr = session.exec(
                        select(Transcript).where(
                            Transcript.video_id == video_id,
                            Transcript.provider == best_provider_name,
                        )
                    ).first()
                    if tr:
                        tr.corrected_text = corrected_text

        # ── Step 6: Summarize ─────────────────────────────────────────────────
        await emit("summarizing", 90)
        summary_text = corrected_text or best_text
        summary_data = None

        if summary_text:
            logger.info("Generating structured summary via Azure OpenAI…")
            summary_data = await asyncio.get_event_loop().run_in_executor(
                None, summarizer.summarize_transcript, summary_text, video_id,
            )
            if summary_data:
                with get_session() as session:
                    old_sum = session.exec(
                        select(Summary).where(Summary.video_id == video_id)
                    ).first()
                    if old_sum:
                        session.delete(old_sum)
                    session.add(Summary(
                        video_id=video_id,
                        speaker_identified=summary_data.get("speaker_identified"),
                        core_argument=summary_data.get("core_argument", ""),
                        key_points=json.dumps(summary_data.get("key_points", [])),
                        bitcoin_concepts=json.dumps(summary_data.get("bitcoin_concepts", [])),
                        target_audience=summary_data.get("target_audience", "intermediate"),
                    ))

        # ── Update Video to done ──────────────────────────────────────────────
        with get_session() as session:
            v = session.get(Video, video_id)
            if v:
                v.status = VideoStatus.done.value
                v.updated_at = datetime.now(timezone.utc)
                if summary_data and summary_data.get("speaker_identified"):
                    v.speaker = summary_data["speaker_identified"]

        # ── Clean up audio ────────────────────────────────────────────────────
        keep_audio = os.getenv("KEEP_AUDIO_FILES", "false").lower() == "true"
        if not keep_audio and audio_path and os.path.exists(audio_path):
            os.remove(audio_path)
            logger.info(f"Deleted audio: {audio_path}")

        # ── Step 7: Done ──────────────────────────────────────────────────────
        await emit("done", 100,
                   metrics={p: {"wer": m.wer, "cer": m.cer} for p, m in metric_results.items()},
                   best_provider=best_provider_name,
                   title=title)

        return {
            "video_id": video_id,
            "title": title,
            "status": "done",
            "best_provider": best_provider_name,
            "metrics": metric_results,
            "has_reference": reference_text is not None,
            "has_summary": summary_data is not None,
            "has_correction": corrected_text is not None,
        }

    except Exception as e:
        logger.error(f"Pipeline failed for {youtube_url}: {e}", exc_info=True)
        with get_session() as session:
            v = session.get(Video, video_id)
            if v:
                v.status = VideoStatus.failed.value
                v.error_message = str(e)
                v.updated_at = datetime.now(timezone.utc)
            else:
                session.add(Video(
                    id=video_id,
                    title=video_id,
                    youtube_url=youtube_url,
                    conference=conference,
                    year=year,
                    status=VideoStatus.failed.value,
                    error_message=str(e),
                ))
        await emit("failed", 0, error=str(e))
        raise
