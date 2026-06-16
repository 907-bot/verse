from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import logging

from src.vr.session import VRSessionManager
from src.vr.voice import VoiceCommandProcessor
from src.vr.gesture import GestureProcessor
from src.api.routes.world import get_coordinator

logger = logging.getLogger("API.VR")
router = APIRouter(prefix="/vr", tags=["VR"])

# Singletons/shared managers
_session_mgr = VRSessionManager()
_voice_proc = VoiceCommandProcessor()
_gesture_proc = GestureProcessor()

class RegisterSessionRequest(BaseModel):
    session_id: str
    device_type: str

class TelemetryRequest(BaseModel):
    session_id: str
    head: Dict[str, float]
    hand_left: Dict[str, float]
    hand_right: Dict[str, float]

class VoiceCommandRequest(BaseModel):
    transcript: str

class GestureRequest(BaseModel):
    session_id: str
    gesture_type: str

@router.post("/session/register", summary="Register a VR session")
def register_session(req: RegisterSessionRequest):
    try:
        success = _session_mgr.register_session(req.session_id, req.device_type)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to persist session registration.")
        return {"status": "ok", "session_id": req.session_id, "device_type": req.device_type}
    except Exception as e:
        logger.error(f"Failed to register VR session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/session/telemetry", summary="Update session telemetry")
def update_telemetry(req: TelemetryRequest):
    try:
        success = _session_mgr.update_telemetry(req.session_id, req.head, req.hand_left, req.hand_right)
        if not success:
            raise HTTPException(status_code=400, detail="Failed to update telemetry. Ensure all coordinate fields are numeric.")
        return {"status": "ok"}
    except Exception as e:
        logger.error(f"Failed to update VR telemetry: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/command/voice", summary="Process natural language voice command")
def voice_command(req: VoiceCommandRequest):
    try:
        parsed = _voice_proc.process_transcript(req.transcript)
        action = parsed.get("action")
        
        execution_result = {}
        # Execute action on simulation if mapped
        if action == "tick":
            coord = get_coordinator()
            execution_result = coord.tick()
        elif action == "status":
            from src.database.redis_client import RedisSimulationCache
            cache = RedisSimulationCache()
            state = cache.get_world_state()
            execution_result = {
                "world_state": state,
                "resources": cache.get_value("sim:world:resources", {}),
                "prices": cache.get_value("sim:world:prices", {})
            }
        elif action == "spawn":
            import uuid
            asset_id = str(uuid.uuid4())
            asset_type = parsed.get("type", "building")
            style = parsed.get("style", "default")
            db = _session_mgr.db
            db.save_generated_asset(
                asset_id=asset_id,
                asset_type=asset_type,
                style=style,
                seed=42,
                filepath=f"export/{asset_id}.obj",
                parameters={"description": f"Voice-spawned {style} {asset_type}"}
            )
            execution_result = {
                "asset_id": asset_id,
                "asset_type": asset_type,
                "style": style,
                "filepath": f"export/{asset_id}.obj"
            }
            
        return {
            "status": "ok",
            "parsed": parsed,
            "execution_result": execution_result
        }
    except Exception as e:
        logger.error(f"Failed to process voice command: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/command/gesture", summary="Process hand tracking gesture")
def gesture_command(req: GestureRequest):
    try:
        result = _gesture_proc.process_gesture(req.session_id, req.gesture_type)
        if result.get("status") == "error":
            raise HTTPException(status_code=400, detail=result.get("message"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to process gesture command: {e}")
        raise HTTPException(status_code=500, detail=str(e))
