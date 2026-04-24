"""Pipeline routes: submit videos and check job status."""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, HttpUrl

from storage.database import get_session
from storage.models import Video, VideoStatus

logger = logging.getLogger(__name__)
router = APIRouter()

# In-memory job registry: video_id -> asyncio.Queue for WebSocket progress
_job_queues: dict[str, asyncio.Queue] = {}


class RunRequest(BaseModel):
    url: str
    conference: str = ""
    year: int = 0
    language: str = "en"


class RunResponse(BaseModel):
    video_id: str
    title: str
    status: str
    message: str


class StatusResponse(BaseModel):
    video_id: str
    title: str
    status: str
    error_message: Optional[str] = None


def get_job_queue(video_id: str) -> asyncio.Queue:
    if video_id not in _job_queues:
        _job_queues[video_id] = asyncio.Queue()
    return _job_queues[video_id]


async def _run_pipeline_task(
    url: str,
    conference: str,
    year: int,
    language: str,
    video_id: str,
):
    from evaluation.runner import run_evaluation

    queue = get_job_queue(video_id)

    async def progress_cb(msg: dict):
        await queue.put(msg)

    try:
        await run_evaluation(
            youtube_url=url,
            conference=conference,
            year=year,
            language=language,
            progress_cb=progress_cb,
        )
    except Exception as e:
        logger.error(f"Pipeline task failed for {video_id}: {e}")
        await queue.put({"step": "failed", "progress": 0, "error": str(e)})
    finally:
        await queue.put(None)  # sentinel to close WS


@router.post("/run", response_model=RunResponse)
async def run_pipeline(request: RunRequest, background_tasks: BackgroundTasks):
    """Submit a YouTube URL to the evaluation pipeline."""
    import re

    match = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", request.url)
    if not match:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL")

    video_id = match.group(1)

    # Check if already running
    with get_session() as session:
        existing = session.get(Video, video_id)
        if existing and existing.status in [
            VideoStatus.downloading.value,
            VideoStatus.transcribing.value,
            VideoStatus.correcting.value,
            VideoStatus.summarizing.value,
        ]:
            return RunResponse(
                video_id=video_id,
                title=existing.title,
                status=existing.status,
                message="Job already in progress",
            )

    # Ensure queue exists before background task starts
    get_job_queue(video_id)

    background_tasks.add_task(
        _run_pipeline_task,
        request.url,
        request.conference,
        request.year,
        request.language,
        video_id,
    )
    logger.info(f"Queued pipeline job for {video_id}")

    return RunResponse(
        video_id=video_id,
        title=video_id,
        status=VideoStatus.queued.value,
        message="Pipeline job started",
    )


@router.get("/status/{video_id}", response_model=StatusResponse)
async def get_status(video_id: str):
    """Get the current status of a pipeline job."""
    with get_session() as session:
        video = session.get(Video, video_id)
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")
        return StatusResponse(
            video_id=video.id,
            title=video.title,
            status=video.status,
            error_message=video.error_message,
        )
