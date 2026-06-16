import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.database.postgres_client import PostgresSimulationManager
from src.blender.pipeline import BlenderAssetPipeline, ALLOWED_ASSET_TYPES, ALLOWED_STYLES

logger = logging.getLogger("API.Blender")
router = APIRouter(prefix="/blender", tags=["Blender"])


# ── Request / Response Models ────────────────────────────────────────────────

class GenerateAssetRequest(BaseModel):
    asset_type: str = Field(..., description="Type of asset to generate: 'building' or 'character'")
    style: str = Field(..., description="Theme style: 'medieval', 'cyberpunk', or 'alien'")
    seed: int = Field(42, description="Random number generator seed")
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Nested generation parameters: height_floors, width, length, height, weight, faction_color"
    )


# ── Shared client ────────────────────────────────────────────────────────────

def _db() -> PostgresSimulationManager:
    return PostgresSimulationManager()


@router.post("/generate", summary="Procedurally generate a 3D asset")
def generate_asset(req: GenerateAssetRequest):
    """
    Triggers headless Blender to procedurally model a building or character.
    Saves the generation history in Postgres and returns a static download URL.
    """
    # 1. Validation before executing commands
    if req.asset_type not in ALLOWED_ASSET_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid asset_type. Allowed values: {ALLOWED_ASSET_TYPES}"
        )
    if req.style not in ALLOWED_STYLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid style. Allowed values: {ALLOWED_STYLES}"
        )

    try:
        pipeline = BlenderAssetPipeline()
        # Runs the pipeline (subprocess spawn)
        result = pipeline.generate_asset(
            asset_type=req.asset_type,
            style=req.style,
            seed=req.seed,
            parameters=req.parameters
        )

        # 2. Persist metadata to Postgres
        db = _db()
        db.save_generated_asset(
            asset_id=result["id"],
            asset_type=result["asset_type"],
            style=result["style"],
            seed=result["seed"],
            filepath=result["filepath"],
            parameters=result["parameters"]
        )

        # 3. Construct external URL path matching StaticFiles mount
        download_url = f"/export/{result['filename']}"

        return {
            "status": "ok",
            "asset_id": result["id"],
            "asset_type": result["asset_type"],
            "style": result["style"],
            "seed": result["seed"],
            "file_url": download_url,
            "size_bytes": result["size_bytes"],
            "parameters": result["parameters"]
        }

    except ValueError as e:
        # Invalid input parameters (e.g. dimensions out of bounds)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Head-less asset generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")


@router.get("/assets", summary="Get generated assets history")
def get_assets(limit: int = 50):
    """Returns a list of all procedurally generated 3D models with their URLs."""
    try:
        db = _db()
        records = db.get_generated_assets(limit=limit)

        result = []
        for r in records:
            import os
            filename = os.path.basename(r["filepath"])
            result.append({
                "asset_id": r["id"],
                "asset_type": r["asset_type"],
                "style": r["style"],
                "seed": r["seed"],
                "file_url": f"/export/{filename}",
                "parameters": r["parameters"],
                "created_at": r["created_at"]
            })

        return {"status": "ok", "assets": result}
    except Exception as e:
        logger.error(f"Failed to query generated assets: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve assets history.")
