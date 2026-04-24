"""CSV export route."""

import logging

from fastapi import APIRouter
from fastapi.responses import Response

from storage.database import get_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/csv")
async def export_csv():
    """Download all evaluation results as a CSV file."""
    from storage.csv_exporter import export_to_csv_bytes

    with get_session() as session:
        csv_bytes = export_to_csv_bytes(session)

    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=genesis_kb_results.csv"},
    )
