from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
import logging
import asyncio

from src.watch.manager import WatchSessionManager
from src.vr.gesture import GestureProcessor
from src.api.websocket_hub import manager

logger = logging.getLogger("API.Watch")
router = APIRouter(prefix="/watch", tags=["Samsung Watch"])

_watch_mgr = WatchSessionManager()
_gesture_proc = GestureProcessor()

class RegisterWatchRequest(BaseModel):
    watch_id: str
    device_model: str = "Samsung Galaxy Watch"

class TelemetryRequest(BaseModel):
    watch_id: str
    accel: Dict[str, float]
    gyro: Dict[str, float]
    heart_rate: int

class WatchSessionResponse(BaseModel):
    watch_id: str
    device_model: str
    status: str
    last_heart_rate: int
    registered_at: str
    last_sync: str
    telemetry: Optional[Dict[str, Any]] = None

@router.post("/register", summary="Register a Samsung Watch session")
def register_watch(req: RegisterWatchRequest):
    try:
        success = _watch_mgr.register_watch(req.watch_id, req.device_model)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to persist watch session registration.")
        return {"status": "ok", "watch_id": req.watch_id, "device_model": req.device_model}
    except Exception as e:
        logger.error(f"Failed to register watch: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/telemetry", summary="Update watch sensor telemetry")
def update_telemetry(req: TelemetryRequest):
    try:
        result = _watch_mgr.update_telemetry(req.watch_id, req.accel, req.gyro, req.heart_rate)
        if result.get("status") == "error":
            raise HTTPException(status_code=400, detail=result.get("message"))
        
        if result.get("action"):
            vr_result = _gesture_proc.process_gesture(req.watch_id, result["action"])
            result["vr_execution"] = vr_result
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update watch telemetry: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions", response_model=List[WatchSessionResponse], summary="Get all active watch sessions")
def get_sessions():
    try:
        sessions = _watch_mgr.get_active_sessions()
        return sessions
    except Exception as e:
        logger.error(f"Failed to get watch sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{watch_id}", response_model=WatchSessionResponse, summary="Get a specific watch session")
def get_session(watch_id: str):
    try:
        sessions = _watch_mgr.get_active_sessions()
        for s in sessions:
            if s.get("watch_id") == watch_id:
                return s
        raise HTTPException(status_code=404, detail=f"Watch session '{watch_id}' not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get watch session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/sessions/{watch_id}", summary="Disconnect a watch session")
def disconnect_watch(watch_id: str):
    try:
        sessions = _watch_mgr.db.get_watch_sessions()
        for s in sessions:
            if s.get("watch_id") == watch_id:
                if _watch_mgr.db.is_mock:
                    _watch_mgr.db._mock_db["watch_sessions"] = [
                        ws for ws in _watch_mgr.db._mock_db["watch_sessions"] if ws["watch_id"] != watch_id
                    ]
                else:
                    import psycopg2
                    with _watch_mgr.db.conn.cursor() as cursor:
                        cursor.execute("DELETE FROM watch_sessions WHERE watch_id = %s", (watch_id,))
                
                if watch_id in _watch_mgr.telemetry_cache:
                    del _watch_mgr.telemetry_cache[watch_id]
                
                logger.info(f"Disconnected watch session: {watch_id}")
                return {"status": "ok", "message": f"Watch '{watch_id}' disconnected"}
        
        raise HTTPException(status_code=404, detail=f"Watch session '{watch_id}' not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to disconnect watch: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.websocket("/ws/{watch_id}")
async def websocket_watch(websocket: WebSocket, watch_id: str):
    await manager.connect(websocket, f"watch:{watch_id}")
    logger.info(f"Watch WebSocket connected for '{watch_id}'")
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data.get("type") == "telemetry":
                accel = data.get("accel", {"x": 0, "y": 0, "z": 0})
                gyro = data.get("gyro", {"x": 0, "y": 0, "z": 0})
                heart_rate = data.get("heart_rate", 70)
                
                result = _watch_mgr.update_telemetry(watch_id, accel, gyro, heart_rate)
                
                if result.get("action"):
                    vr_result = _gesture_proc.process_gesture(watch_id, result["action"])
                    result["vr_execution"] = vr_result
                
                await manager.send_personal_message(result, websocket)
                
            elif data.get("type") == "ping":
                await manager.send_personal_message({"type": "pong"}, websocket)
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, f"watch:{watch_id}")
        logger.info(f"Watch WebSocket disconnected for '{watch_id}'")
    except Exception as e:
        logger.error(f"Watch WebSocket error for '{watch_id}': {e}")
        manager.disconnect(websocket, f"watch:{watch_id}")