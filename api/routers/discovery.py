"""Discovery routes: conferences and YouTube video search."""

import logging
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlmodel import select

from storage.database import get_session
from storage.models import Conference

logger = logging.getLogger(__name__)
router = APIRouter()


class ConferenceOut(BaseModel):
    id: int
    name: str
    date: str
    location: str
    website_url: str
    relevance_score: float


class YouTubeVideoOut(BaseModel):
    title: str
    video_id: str
    url: str
    duration: str
    duration_seconds: int
    channel: str
    description: str


@router.get("/conferences", response_model=list[ConferenceOut])
async def list_conferences(
    min_relevance: float = Query(0.0),
    refresh: bool = Query(False, description="Re-scrape from coinpedia.org"),
):
    """List discovered conferences, optionally re-scraping from coinpedia.org."""
    if refresh:
        from discovery.coinpedia_scraper import scrape_conferences

        await scrape_conferences(save_to_db=True)

    with get_session() as session:
        query = select(Conference)
        if min_relevance > 0:
            query = query.where(Conference.relevance_score >= min_relevance)
        query = query.order_by(Conference.relevance_score.desc())
        conferences = session.exec(query).all()
        return [
            ConferenceOut(
                id=c.id,
                name=c.name,
                date=c.date,
                location=c.location,
                website_url=c.website_url,
                relevance_score=c.relevance_score,
            )
            for c in conferences
        ]


@router.get("/youtube-search", response_model=list[YouTubeVideoOut])
async def youtube_search(
    conference: str = Query(..., description="Conference name to search for"),
    max_results: int = Query(20, le=50),
):
    """Search YouTube for talks from a conference (long videos only)."""
    from discovery.youtube_searcher import search_conference_videos

    videos = await search_conference_videos(
        conference_name=conference,
        max_results=max_results,
    )
    return [
        YouTubeVideoOut(
            title=v.title,
            video_id=v.video_id,
            url=v.url,
            duration=v.duration,
            duration_seconds=v.duration_seconds,
            channel=v.channel,
            description=v.description,
        )
        for v in videos
    ]
