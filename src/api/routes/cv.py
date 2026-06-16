from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import logging
import uuid

from src.cv.pipeline import CVWorldCapturePipeline
from src.database.postgres_client import PostgresSimulationManager

logger = logging.getLogger("API.CV")
router = APIRouter(prefix="/cv", tags=["Computer Vision"])

# Singletons/shared managers
_db = PostgresSimulationManager()
_pipeline = CVWorldCapturePipeline(db_manager=_db)

class CaptureStartRequest(BaseModel):
    image_bytes_len: int = 1024 * 1024  # Default to 1MB
    resolution: str = "1920x1080"
    depth_algo: str = "depth_anything_v2"

@router.post("/capture/start", summary="Start a room capture reconstruction")
def start_capture(req: CaptureStartRequest):
    try:
        capture_id = str(uuid.uuid4())
        # Spawn the reconstruction pipeline
        result = _pipeline.start_reconstruction(
            capture_id=capture_id,
            image_bytes_len=req.image_bytes_len,
            resolution=req.resolution,
            depth_algo=req.depth_algo
        )
        if result.get("status") == "failed":
            raise HTTPException(status_code=400, detail=result.get("error"))
        return {
            "status": "ok",
            "capture_id": capture_id,
            "splats_count": result.get("splats_count"),
            "filepath": result.get("filepath")
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start world capture: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/capture/list", summary="List all capture sessions")
def list_captures():
    try:
        captures = _db.get_world_captures()
        return {"status": "ok", "captures": captures}
    except Exception as e:
        logger.error(f"Failed to list capture sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/capture/{capture_id}", summary="Get a capture session details")
def get_capture(capture_id: str):
    try:
        cap = _db.get_world_capture(capture_id)
        if cap is None:
            raise HTTPException(status_code=404, detail=f"Capture session '{capture_id}' not found.")
        return {"status": "ok", "capture": cap}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch capture session details: {e}")
        raise HTTPException(status_code=500, detail=str(e))
