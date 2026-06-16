import logging
from typing import Dict, Any, List, Optional
import datetime
from src.database.postgres_client import PostgresSimulationManager

logger = logging.getLogger("VRSessionManager")

class VRSessionManager:
    def __init__(self, db_manager: Optional[PostgresSimulationManager] = None):
        self.db = db_manager or PostgresSimulationManager()
        # In-memory telemetry cache: session_id -> { "head": {...}, "hand_left": {...}, "hand_right": {...} }
        self.telemetry_cache: Dict[str, Dict[str, Any]] = {}

    def register_session(self, session_id: str, device_type: str) -> bool:
        """Registers or heartbeats a VR session."""
        logger.info(f"Registering VR session '{session_id}' with device '{device_type}'")
        # Save to database (persisted state)
        success = self.db.save_vr_session(session_id, device_type, "active")
        # Ensure it is tracked in memory too
        if session_id not in self.telemetry_cache:
            self.telemetry_cache[session_id] = {
                "head": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0},
                "hand_left": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0},
                "hand_right": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0}
            }
        return success

    def update_telemetry(self, session_id: str, head: Dict[str, float], hand_left: Dict[str, float], hand_right: Dict[str, float]) -> bool:
        """Updates real-time controller and headset telemetry in memory. Sanitizes input coordinates to ensure they are float dicts."""
        # Input validation / sanitization
        def sanitize_transform(t: Any) -> Dict[str, float]:
            if not isinstance(t, dict):
                raise ValueError("Transform must be a dictionary.")
            keys = ["x", "y", "z", "roll", "pitch", "yaw"]
            sanitized = {}
            for k in keys:
                val = t.get(k, 0.0)
                try:
                    sanitized[k] = float(val)
                except (TypeError, ValueError):
                    raise ValueError(f"Coordinate field '{k}' must be a valid float.")
            return sanitized

        try:
            head_san = sanitize_transform(head)
            hand_l_san = sanitize_transform(hand_left)
            hand_r_san = sanitize_transform(hand_right)
        except ValueError as e:
            logger.error(f"Failed to sanitize telemetry transform for session '{session_id}': {e}")
            return False

        # If not already registered, register it
        if session_id not in self.telemetry_cache:
            # Look up in DB first to get device type
            sessions = self.db.get_vr_sessions()
            device_type = "unknown"
            for s in sessions:
                if s.get("session_id") == session_id:
                    device_type = s.get("device_type", "unknown")
                    break
            self.register_session(session_id, device_type)

        self.telemetry_cache[session_id] = {
            "head": head_san,
            "hand_left": hand_l_san,
            "hand_right": hand_r_san
        }
        
        # We also send a heartbeat to DB to keep the session active
        # Find device type
        device_type = "unknown"
        sessions = self.db.get_vr_sessions()
        for s in sessions:
            if s.get("session_id") == session_id:
                device_type = s.get("device_type", "unknown")
                break
        self.db.save_vr_session(session_id, device_type, "active")
        return True

    def get_active_sessions(self) -> List[Dict[str, Any]]:
        """Retrieves list of active VR sessions from db and includes in-memory telemetry if available."""
        db_sessions = self.db.get_vr_sessions()
        active = []
        for s in db_sessions:
            if s.get("status") == "active":
                sess_id = s.get("session_id")
                # Merge telemetry if cached in memory
                telemetry = self.telemetry_cache.get(sess_id, {
                    "head": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0},
                    "hand_left": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0},
                    "hand_right": {"x": 0.0, "y": 0.0, "z": 0.0, "roll": 0.0, "pitch": 0.0, "yaw": 0.0}
                })
                # In PostgreSQL RealDictCursor or dict returned by DB can have registered_at/last_heartbeat as datetime.
                # Let's ensure standard serialization format or keep as is.
                merged = {**s, "telemetry": telemetry}
                active.append(merged)
        return active
