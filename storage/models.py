"""SQLModel ORM models for the evaluation database (SQLite)."""

import json
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlmodel import Column, Field, SQLModel
from sqlalchemy import Text


class VideoStatus(str, Enum):
    queued = "queued"
    downloading = "downloading"
    transcribing = "transcribing"
    correcting = "correcting"
    summarizing = "summarizing"
    evaluating = "evaluating"
    done = "done"
    failed = "failed"


class TranscriptProvider(str, Enum):
    openai_whisper = "openai-whisper"
    gemini_flash = "gemini-2.0-flash"
    sarvam_saaras = "sarvam-saaras-v3"


class TargetAudience(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class Video(SQLModel, table=True):
    __tablename__ = "videos"

    id: str = Field(primary_key=True)  # YouTube video ID
    title: str
    speaker: Optional[str] = None
    youtube_url: str
    conference: str = ""
    year: int = 0
    duration_seconds: int = 0
    language: str = "en"
    audio_path: Optional[str] = None
    status: str = Field(default=VideoStatus.queued.value)
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Transcript(SQLModel, table=True):
    __tablename__ = "transcripts"

    id: Optional[int] = Field(default=None, primary_key=True)
    video_id: str = Field(foreign_key="videos.id")
    provider: str
    raw_text: str = Field(sa_column=Column(Text))
    corrected_text: Optional[str] = Field(default=None, sa_column=Column(Text))
    wer: Optional[float] = None
    cer: Optional[float] = None
    mer: Optional[float] = None
    wil: Optional[float] = None
    processing_time_seconds: float = 0.0
    cost_usd: Optional[float] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Summary(SQLModel, table=True):
    __tablename__ = "summaries"

    id: Optional[int] = Field(default=None, primary_key=True)
    video_id: str = Field(foreign_key="videos.id")
    provider: str = "gpt-4o-mini"
    speaker_identified: Optional[str] = None
    core_argument: str = Field(sa_column=Column(Text))
    key_points: str = Field(sa_column=Column(Text))       # JSON array as text
    bitcoin_concepts: str = Field(sa_column=Column(Text)) # JSON array as text
    target_audience: str = TargetAudience.intermediate.value
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def get_key_points(self) -> list[str]:
        try:
            return json.loads(self.key_points)
        except Exception:
            return []

    def get_bitcoin_concepts(self) -> list[str]:
        try:
            return json.loads(self.bitcoin_concepts)
        except Exception:
            return []


class ReferenceTranscript(SQLModel, table=True):
    __tablename__ = "reference_transcripts"

    id: Optional[int] = Field(default=None, primary_key=True)
    video_id: str = Field(foreign_key="videos.id")
    source_url: str
    text: str = Field(sa_column=Column(Text))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Conference(SQLModel, table=True):
    __tablename__ = "conferences"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    date: str = ""
    location: str = ""
    website_url: str = ""
    relevance_score: float = 0.0
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
