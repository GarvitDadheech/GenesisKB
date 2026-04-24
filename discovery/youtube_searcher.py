"""Search YouTube for conference talks using the YouTube Data API v3.

Filters for long videos (>20 min) to focus on conference talks, not shorts.
Returns structured results that can be directly fed into run_evaluation().
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

YT_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YT_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


@dataclass
class YouTubeVideo:
    title: str
    video_id: str
    url: str
    duration: str  # ISO 8601 e.g. "PT42M30S"
    duration_seconds: int
    channel: str
    description: str = ""


def _parse_iso_duration(duration: str) -> int:
    """Convert ISO 8601 duration (PT1H2M3S) to total seconds."""
    import re

    m = re.match(
        r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration or ""
    )
    if not m:
        return 0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


async def search_conference_videos(
    conference_name: str,
    max_results: int = 25,
    min_duration_seconds: int = 20 * 60,  # 20 minutes
) -> list[YouTubeVideo]:
    """Search YouTube for videos from a conference. Returns long-form talks only."""
    api_key = os.getenv("YOUTUBE_DATA_API_KEY") or os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        logger.error("YOUTUBE_DATA_API_KEY not set")
        return []

    logger.info(f"Searching YouTube for: '{conference_name}'")

    async with httpx.AsyncClient(timeout=30) as client:
        # Step 1: Search
        search_resp = await client.get(
            YT_SEARCH_URL,
            params={
                "part": "snippet",
                "q": conference_name,
                "type": "video",
                "videoDuration": "long",  # > 20 min
                "maxResults": max_results,
                "key": api_key,
                "order": "relevance",
            },
        )
        search_resp.raise_for_status()
        search_data = search_resp.json()
        items = search_data.get("items", [])

        if not items:
            logger.info(f"No results for '{conference_name}'")
            return []

        video_ids = [
            item["id"]["videoId"]
            for item in items
            if item.get("id", {}).get("kind") == "youtube#video"
        ]

        # Step 2: Get durations via videos.list
        videos_resp = await client.get(
            YT_VIDEOS_URL,
            params={
                "part": "contentDetails,snippet",
                "id": ",".join(video_ids),
                "key": api_key,
            },
        )
        videos_resp.raise_for_status()
        videos_data = videos_resp.json()

    results = []
    for item in videos_data.get("items", []):
        vid_id = item["id"]
        snippet = item.get("snippet", {})
        content = item.get("contentDetails", {})
        duration_iso = content.get("duration", "")
        duration_seconds = _parse_iso_duration(duration_iso)

        if duration_seconds < min_duration_seconds:
            continue

        results.append(
            YouTubeVideo(
                title=snippet.get("title", ""),
                video_id=vid_id,
                url=f"https://www.youtube.com/watch?v={vid_id}",
                duration=duration_iso,
                duration_seconds=duration_seconds,
                channel=snippet.get("channelTitle", ""),
                description=snippet.get("description", "")[:200],
            )
        )

    logger.info(
        f"Found {len(results)} long-form videos for '{conference_name}' "
        f"(filtered from {len(items)} results)"
    )
    return results
