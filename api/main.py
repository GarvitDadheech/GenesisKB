"""GenesisKB Evaluation API — FastAPI entrypoint.

Runs on port 8001 (separate from the existing transcription_engine server on 8000).
WebSocket at /ws/pipeline/{video_id} streams real-time job progress.

Job execution: FastAPI BackgroundTasks (acceptable for POC).
Known limitation: jobs are lost on server restart.
Production upgrade path: replace BackgroundTasks with Celery + Redis.
"""

import asyncio
import json
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.routers import benchmark, discovery, export, pipeline, transcripts
from storage.database import init_db

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="GenesisKB Evaluation API",
    description="STT provider benchmarking and Bitcoin conference knowledge base",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    init_db()
    logger.info("GenesisKB API started — DB initialized")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "genesiskb-eval-api"}


# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])
app.include_router(transcripts.router, prefix="/transcripts", tags=["transcripts"])
app.include_router(benchmark.router, prefix="/benchmark", tags=["benchmark"])
app.include_router(discovery.router, prefix="/discovery", tags=["discovery"])
app.include_router(export.router, prefix="/export", tags=["export"])


# ── WebSocket ─────────────────────────────────────────────────────────────────
@app.websocket("/ws/pipeline/{video_id}")
async def ws_pipeline(websocket: WebSocket, video_id: str):
    """
    Stream real-time pipeline progress for a video job.
    Emits JSON messages: { step, progress, ...extra }
    """
    await websocket.accept()
    logger.info(f"WebSocket connected for video_id={video_id}")

    queue = pipeline.get_job_queue(video_id)
    try:
        while True:
            try:
                msg = await asyncio.wait_for(queue.get(), timeout=60.0)
            except asyncio.TimeoutError:
                await websocket.send_text(json.dumps({"step": "heartbeat", "progress": -1}))
                continue

            if msg is None:
                # Sentinel — job complete, close connection
                break

            await websocket.send_text(json.dumps(msg))

            if msg.get("step") in ("done", "failed"):
                break

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for video_id={video_id}")
    except Exception as e:
        logger.error(f"WebSocket error for {video_id}: {e}")
        try:
            await websocket.send_text(json.dumps({"step": "failed", "error": str(e)}))
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
