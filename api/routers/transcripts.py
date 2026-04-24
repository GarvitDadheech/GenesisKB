"""Transcript routes."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import select

from storage.database import get_session
from storage.models import Summary, Transcript, Video

logger = logging.getLogger(__name__)
router = APIRouter()


class TranscriptOut(BaseModel):
    id: int
    video_id: str
    video_title: str
    video_url: str
    conference: str
    year: int
    language: str
    provider: str
    raw_text: str
    corrected_text: Optional[str]
    wer: Optional[float]
    cer: Optional[float]
    mer: Optional[float]
    wil: Optional[float]
    processing_time_seconds: float
    cost_usd: Optional[float]


class VideoDetail(BaseModel):
    video_id: str
    title: str
    youtube_url: str
    conference: str
    year: int
    language: str
    status: str
    duration_seconds: int
    transcripts: list[TranscriptOut]
    summary: Optional[dict] = None


@router.get("", response_model=list[VideoDetail])
async def list_transcripts(
    conference: Optional[str] = Query(None),
    year: Optional[int] = Query(None),
    language: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    """List all processed videos with their transcripts."""
    with get_session() as session:
        query = select(Video).where(Video.status == "done")
        if conference:
            query = query.where(Video.conference == conference)
        if year:
            query = query.where(Video.year == year)
        if language:
            query = query.where(Video.language == language)
        if search:
            query = query.where(Video.title.ilike(f"%{search}%"))
        query = query.offset(offset).limit(limit)
        videos = session.exec(query).all()

        results = []
        for video in videos:
            transcripts = session.exec(
                select(Transcript).where(Transcript.video_id == video.id)
            ).all()
            summary = session.exec(
                select(Summary).where(Summary.video_id == video.id)
            ).first()

            transcript_outs = [
                TranscriptOut(
                    id=t.id,
                    video_id=t.video_id,
                    video_title=video.title,
                    video_url=video.youtube_url,
                    conference=video.conference,
                    year=video.year,
                    language=video.language,
                    provider=t.provider,
                    raw_text=t.raw_text,
                    corrected_text=t.corrected_text,
                    wer=t.wer,
                    cer=t.cer,
                    mer=t.mer,
                    wil=t.wil,
                    processing_time_seconds=t.processing_time_seconds,
                    cost_usd=t.cost_usd,
                )
                for t in transcripts
            ]

            summary_dict = None
            if summary:
                import json
                summary_dict = {
                    "speaker_identified": summary.speaker_identified,
                    "core_argument": summary.core_argument,
                    "key_points": json.loads(summary.key_points or "[]"),
                    "bitcoin_concepts": json.loads(summary.bitcoin_concepts or "[]"),
                    "target_audience": summary.target_audience,
                }

            results.append(
                VideoDetail(
                    video_id=video.id,
                    title=video.title,
                    youtube_url=video.youtube_url,
                    conference=video.conference,
                    year=video.year,
                    language=video.language,
                    status=video.status,
                    duration_seconds=video.duration_seconds,
                    transcripts=transcript_outs,
                    summary=summary_dict,
                )
            )
        return results


@router.get("/{video_id}", response_model=VideoDetail)
async def get_transcript(video_id: str):
    """Get all transcript data for a specific video."""
    with get_session() as session:
        video = session.get(Video, video_id)
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")

        transcripts = session.exec(
            select(Transcript).where(Transcript.video_id == video_id)
        ).all()
        summary = session.exec(
            select(Summary).where(Summary.video_id == video_id)
        ).first()

        transcript_outs = [
            TranscriptOut(
                id=t.id,
                video_id=t.video_id,
                video_title=video.title,
                video_url=video.youtube_url,
                conference=video.conference,
                year=video.year,
                language=video.language,
                provider=t.provider,
                raw_text=t.raw_text,
                corrected_text=t.corrected_text,
                wer=t.wer,
                cer=t.cer,
                mer=t.mer,
                wil=t.wil,
                processing_time_seconds=t.processing_time_seconds,
                cost_usd=t.cost_usd,
            )
            for t in transcripts
        ]

        summary_dict = None
        if summary:
            import json
            summary_dict = {
                "speaker_identified": summary.speaker_identified,
                "core_argument": summary.core_argument,
                "key_points": json.loads(summary.key_points or "[]"),
                "bitcoin_concepts": json.loads(summary.bitcoin_concepts or "[]"),
                "target_audience": summary.target_audience,
            }

        return VideoDetail(
            video_id=video.id,
            title=video.title,
            youtube_url=video.youtube_url,
            conference=video.conference,
            year=video.year,
            language=video.language,
            status=video.status,
            duration_seconds=video.duration_seconds,
            transcripts=transcript_outs,
            summary=summary_dict,
        )
