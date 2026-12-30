"""
Data Ingestion API
==================
Endpoint for receiving data from AI pipeline.

This is the main integration point between AI and backend.
"""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.config import settings
from app.services import swimmer_service, websocket_service
from app.repositories import CameraRepository
from app.database import database
from app.models import FrameResult
from app.utils import results_storage
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/data", tags=["ingestion"])


# Legacy request format (for backward compatibility)
class IngestRequest(BaseModel):
    """Request body for AI pipeline data (LEGACY - use FrameResult instead)"""
    camera_id: str
    timestamp: float
    swimmers: List[dict]  # List of {track_id, bbox, confidence}
    heatmap: Optional[dict] = None  # Optional heatmap data


def require_ingest_token(x_ingest_token: Optional[str] = Header(default=None)) -> None:
    expected = settings.INGEST_TOKEN
    if not expected:
        return
    if not x_ingest_token or not hmac.compare_digest(x_ingest_token, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing ingest token")


@router.post("/ingest", dependencies=[Depends(require_ingest_token)])
async def ingest_data(frame_result: FrameResult):
    """
    Receive FrameResult from AI pipeline

    Pipeline:
    1. Serialize to JSON-safe dict (datetime → ISO string) — single source of truth.
    2. Append to results.jsonl for playback replay.
    3. Persist swimmers to MongoDB (if available) so REST fallback works.
    4. Broadcast via WebSocket to live clients.
    """
    # Single canonical JSON-safe dict. Avoids datetime serialization bugs in
    # results_storage.write_frame_result (json.dump) and broadcast (json.dumps).
    payload = frame_result.to_websocket_message()

    try:
        try:
            results_storage.write_frame_result(
                video_id=frame_result.video_id,
                frame_result=payload,
            )
            if frame_result.frame_index % 30 == 0:
                logger.debug(f"Saved frame {frame_result.frame_index} to storage")
        except Exception as e:
            logger.error(
                f"Failed to store frame result for video_id={frame_result.video_id}: {e}",
                exc_info=True,
            )

        if database.database is not None:
            try:
                camera_repo = CameraRepository(database.database)
                await camera_repo.update_last_seen(frame_result.camera_id)
            except Exception as e:
                logger.warning(f"Failed to update camera last_seen: {e}")

            # Persist swimmers so GET /api/swimmers has data when WS is down.
            # Best-effort: never block ingest on DB failures.
            try:
                ai_swimmers = []
                for s in frame_result.swimmers:
                    bbox = s.bbox
                    ai_swimmers.append({
                        "track_id": s.track_id,
                        "bbox": {
                            "x1": int(bbox.x),
                            "y1": int(bbox.y),
                            "x2": int(bbox.x + bbox.w),
                            "y2": int(bbox.y + bbox.h),
                        },
                        "confidence": float(s.confidence),
                    })
                if ai_swimmers:
                    await swimmer_service.process_detections(
                        camera_id=frame_result.camera_id,
                        swimmers=ai_swimmers,
                        timestamp=frame_result.timestamp_ms / 1000.0,
                    )
            except Exception as e:
                logger.debug(f"Swimmer persistence skipped: {e}")

        await websocket_service.broadcast_frame_result(
            camera_id=frame_result.camera_id,
            frame_result=payload,
        )

        logger.info(
            f"Ingested FrameResult: camera={frame_result.camera_id}, "
            f"frame={frame_result.frame_index}, swimmers={len(frame_result.swimmers)}, "
            f"dims={frame_result.video_width}x{frame_result.video_height}"
        )
        
        return {
            "success": True,
            "message": f"Processed frame {frame_result.frame_index} with {len(frame_result.swimmers)} swimmers",
            "camera_id": frame_result.camera_id,
            "frame_index": frame_result.frame_index,
            "video_dimensions": {
                "width": frame_result.video_width,
                "height": frame_result.video_height
            }
        }
        
    except Exception as e:
        logger.error(f"Error ingesting FrameResult: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Ingest failed")

