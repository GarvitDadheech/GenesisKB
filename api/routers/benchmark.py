"""Benchmark results route."""

import logging
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from storage.database import get_session
from storage.models import Transcript, Video

logger = logging.getLogger(__name__)
router = APIRouter()


class ProviderMetrics(BaseModel):
    provider: str
    wer: Optional[float]
    cer: Optional[float]
    mer: Optional[float]
    wil: Optional[float]
    processing_time_seconds: float
    cost_usd: Optional[float]


class BenchmarkResult(BaseModel):
    video_id: str
    title: str
    conference: str
    year: int
    language: str
    duration_seconds: int
    has_reference: bool
    providers: list[ProviderMetrics]
    best_provider: Optional[str]


@router.get("/results", response_model=list[BenchmarkResult])
async def get_benchmark_results():
    """Return WER/CER/MER metrics for all evaluated videos across all providers."""
    with get_session() as session:
        videos = session.exec(
            select(Video).where(Video.status == "done")
        ).all()

        results = []
        for video in videos:
            transcripts = session.exec(
                select(Transcript).where(Transcript.video_id == video.id)
            ).all()

            has_reference = any(t.wer is not None for t in transcripts)

            provider_metrics = [
                ProviderMetrics(
                    provider=t.provider,
                    wer=t.wer,
                    cer=t.cer,
                    mer=t.mer,
                    wil=t.wil,
                    processing_time_seconds=t.processing_time_seconds,
                    cost_usd=t.cost_usd,
                )
                for t in transcripts
            ]

            # Best = lowest WER; fallback to whisper if no metrics
            ranked = [t for t in transcripts if t.wer is not None]
            best = (
                min(ranked, key=lambda t: t.wer).provider
                if ranked
                else "openai-whisper"
            )

            results.append(
                BenchmarkResult(
                    video_id=video.id,
                    title=video.title,
                    conference=video.conference,
                    year=video.year,
                    language=video.language,
                    duration_seconds=video.duration_seconds,
                    has_reference=has_reference,
                    providers=provider_metrics,
                    best_provider=best,
                )
            )
        return results
