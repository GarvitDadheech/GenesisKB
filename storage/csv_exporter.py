"""Export evaluation results to CSV for proposal submission."""

import io
import json
import logging
from typing import Optional

import pandas as pd
from sqlmodel import Session, select

from storage.models import (
    ReferenceTranscript,
    Summary,
    Transcript,
    TranscriptProvider,
    Video,
)

logger = logging.getLogger(__name__)


def _get_provider_metrics(
    transcripts: list[Transcript], provider: str
) -> dict:
    for t in transcripts:
        if t.provider == provider:
            return {
                "wer": t.wer,
                "cer": t.cer,
                "mer": t.mer,
                "time_sec": t.processing_time_seconds,
                "cost_usd": t.cost_usd,
            }
    return {"wer": None, "cer": None, "mer": None, "time_sec": None, "cost_usd": None}


def _best_provider(transcripts: list[Transcript]) -> str:
    ranked = [t for t in transcripts if t.wer is not None]
    if not ranked:
        return TranscriptProvider.openai_whisper.value
    return min(ranked, key=lambda t: t.wer).provider


def export_to_dataframe(session: Session) -> pd.DataFrame:
    videos = session.exec(select(Video)).all()
    rows = []

    for video in videos:
        transcripts = session.exec(
            select(Transcript).where(Transcript.video_id == video.id)
        ).all()

        ref = session.exec(
            select(ReferenceTranscript).where(ReferenceTranscript.video_id == video.id)
        ).first()

        summary = session.exec(
            select(Summary).where(Summary.video_id == video.id)
        ).first()

        w = _get_provider_metrics(transcripts, TranscriptProvider.openai_whisper.value)
        g = _get_provider_metrics(transcripts, TranscriptProvider.gemini_flash.value)
        s = _get_provider_metrics(transcripts, TranscriptProvider.sarvam_saaras.value)

        best = _best_provider(transcripts)

        corrected_transcript = next(
            (t.corrected_text for t in transcripts if t.corrected_text), None
        )
        corrected_preview = (corrected_transcript or "")[:500]

        key_points_str = ""
        bitcoin_concepts_str = ""
        core_argument = ""
        target_audience = ""
        speaker = video.speaker or ""

        if summary:
            try:
                key_points_str = " | ".join(json.loads(summary.key_points))
            except Exception:
                key_points_str = summary.key_points
            try:
                bitcoin_concepts_str = " | ".join(json.loads(summary.bitcoin_concepts))
            except Exception:
                bitcoin_concepts_str = summary.bitcoin_concepts
            core_argument = summary.core_argument
            target_audience = summary.target_audience
            if summary.speaker_identified:
                speaker = summary.speaker_identified

        notes = ""
        if ref is None:
            notes = "no reference transcript available — qualitative only"

        rows.append({
            "video_id": video.id,
            "title": video.title,
            "speaker": speaker,
            "youtube_url": video.youtube_url,
            "conference": video.conference,
            "year": video.year,
            "duration_sec": video.duration_seconds,
            "language": video.language,
            "reference_source": ref.source_url if ref else "",
            "whisper_wer": w["wer"],
            "whisper_cer": w["cer"],
            "whisper_mer": w["mer"],
            "whisper_time_sec": w["time_sec"],
            "whisper_cost_usd": w["cost_usd"],
            "gemini_wer": g["wer"],
            "gemini_cer": g["cer"],
            "gemini_mer": g["mer"],
            "gemini_time_sec": g["time_sec"],
            "gemini_cost_usd": g["cost_usd"],
            "sarvam_wer": s["wer"],
            "sarvam_cer": s["cer"],
            "sarvam_mer": s["mer"],
            "sarvam_time_sec": s["time_sec"],
            "sarvam_cost_usd": s["cost_usd"],
            "best_provider": best,
            "corrected_transcript_preview": corrected_preview,
            "summary_core_argument": core_argument,
            "summary_key_points": key_points_str,
            "bitcoin_concepts": bitcoin_concepts_str,
            "target_audience": target_audience,
            "notes": notes,
        })

    return pd.DataFrame(rows)


def export_to_csv_bytes(session: Session) -> bytes:
    df = export_to_dataframe(session)
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def export_to_csv_file(session: Session, output_path: str) -> None:
    df = export_to_dataframe(session)
    df.to_csv(output_path, index=False)
    logger.info(f"Exported {len(df)} rows to {output_path}")
