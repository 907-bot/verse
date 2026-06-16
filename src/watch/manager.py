import logging
from typing import Dict, Any, List, Optional
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache

logger = logging.getLogger("WatchSessionManager")

class WatchSessionManager:
    def __init__(self, db_manager: Optional[PostgresSimulationManager] = None, cache: Optional[RedisSimulationCache] = None):
        self.db = db_manager or PostgresSimulationManager()
        self.cache = cache or RedisSimulationCache()
        # High-frequency telemetry cache in memory
        self.telemetry_cache: Dict[str, Dict[str, Any]] = {}

    def register_watch(self, watch_id: str, device_model: str) -> bool:
        """Pairs a Samsung Watch session and registers it in the database."""
        logger.info(f"Registering Samsung Watch '{watch_id}' (Model: {device_model})")
        # Save to database
        success = self.db.save_watch_session(watch_id, device_model, "connected", 0)
        if watch_id not in self.telemetry_cache:
            self.telemetry_cache[watch_id] = {
                "accel": {"x": 0.0, "y": 0.0, "z": 0.0},
                "gyro": {"x": 0.0, "y": 0.0, "z": 0.0},
                "heart_rate": 0
            }
        return success

    def update_telemetry(self, watch_id: str, accel: Dict[str, float], gyro: Dict[str, float], heart_rate: int) -> Dict[str, Any]:
        """Ingests smartwatch sensor coordinates and returns any recognized gesture commands."""
        # 1. Validation & Input Sanitization
        def sanitize_vector(v: Any) -> Dict[str, float]:
            if not isinstance(v, dict):
                raise ValueError("Sensor reading must be a dictionary.")
            sanitized = {}
            for axis in ["x", "y", "z"]:
                val = v.get(axis, 0.0)
                try:
                    sanitized[axis] = float(val)
                except (TypeError, ValueError):
                    raise ValueError(f"Sensor axis '{axis}' must be numeric.")
            return sanitized

        try:
            accel_san = sanitize_vector(accel)
            gyro_san = sanitize_vector(gyro)
            hr_san = int(heart_rate)
        except (ValueError, TypeError) as e:
            logger.error(f"Telemetry validation failed for watch '{watch_id}': {e}")
            return {"status": "error", "message": f"Input validation failed: {str(e)}"}

        if hr_san < 30 or hr_san > 220:
            logger.error(f"Heart rate reading '{hr_san}' out of bounds (30-220)")
            return {"status": "error", "message": f"Heart rate '{hr_san}' out of physical bounds."}

        # Automatically pair/register if session is new
        if watch_id not in self.telemetry_cache:
            # Check db first
            sessions = self.db.get_watch_sessions()
            device_model = "Samsung Galaxy Watch"
            for s in sessions:
                if s.get("watch_id") == watch_id:
                    device_model = s.get("device_model", device_model)
                    break
            self.register_watch(watch_id, device_model)

        # 2. Store in-memory cache
        self.telemetry_cache[watch_id] = {
            "accel": accel_san,
            "gyro": gyro_san,
            "heart_rate": hr_san
        }

        # Persist status and heartbeat biometrics in DB
        device_model = "Samsung Galaxy Watch"
        sessions = self.db.get_watch_sessions()
        for s in sessions:
            if s.get("watch_id") == watch_id:
                device_model = s.get("device_model", device_model)
                break
        self.db.save_watch_session(watch_id, device_model, "connected", hr_san)

        # 3. Biometrics evaluation: Modulate player stress in Redis cache
        is_stressed = hr_san > 120
        self.cache.set_value("sim:world:player_stress", is_stressed)
        if is_stressed:
            logger.warning(f"High biometrics alert! Heart rate {hr_san} BPM. Player stress activated in simulation.")

        # 4. Gesture recognition
        gesture_detected = None
        action = None
        message = "No gesture recognized"

        # Accel-based gesture: Wrist Flick (quick motion along Y/Z axis)
        if abs(accel_san["y"]) > 15.0 or abs(accel_san["z"]) > 15.0:
            gesture_detected = "wrist_flick"
            action = "dash"
            message = "Wrist flick recognized: trigger player dash command in VR."
        
        # Gyro-based gesture: Double Shake (rapid rotational change across all axes)
        elif (abs(gyro_san["x"]) + abs(gyro_san["y"]) + abs(gyro_san["z"])) > 25.0:
            gesture_detected = "double_shake"
            action = "toggle_stats"
            message = "Double shake recognized: toggle simulation display dashboard."
        
        # Accel + Gyro combined: Punch gesture (forward thrust + wrist rotation)
        elif abs(accel_san["x"]) > 12.0 and abs(gyro_san["z"]) > 8.0:
            gesture_detected = "punch"
            action = "attack"
            message = "Punch gesture recognized: trigger attack action in VR."
        
        # Gyro-based: Double tap simulation (quick X axis rotation back and forth) - check first as more specific
        elif abs(gyro_san["x"]) > 15.0 and abs(accel_san["x"]) < 3.0:
            gesture_detected = "double_tap"
            action = "toggle_pause"
            message = "Double tap gesture recognized: toggle simulation pause."
        
        # Gyro-based: Wrist twist (rotation around X axis with minimal Y/Z)
        elif abs(gyro_san["x"]) > 10.0 and abs(gyro_san["y"]) < 5.0 and abs(gyro_san["z"]) < 5.0:
            gesture_detected = "wrist_twist"
            action = "open_portal"
            message = "Wrist twist recognized: open spatial portal in simulation."
        
        # Accel-based: Arm raise (Y axis upward)
        elif accel_san["y"] < -10.0 and abs(accel_san["x"]) < 5.0:
            gesture_detected = "arm_raise"
            action = "summon_npcs"
            message = "Arm raise recognized: summon nearby NPCs."
        
        # Circle motion (rotational pattern in gyro - all axes active)
        elif (abs(gyro_san["x"]) > 5.0 and abs(gyro_san["y"]) > 5.0 and abs(gyro_san["z"]) > 5.0):
            gesture_detected = "circle_motion"
            action = "resource_boost"
            message = "Circle motion recognized: boost resource generation."

        return {
            "status": "ok",
            "gesture": gesture_detected,
            "action": action,
            "heart_rate": hr_san,
            "player_stress": is_stressed,
            "message": message
        }

    def get_active_sessions(self) -> List[Dict[str, Any]]:
        """Retrieves active sessions from database merged with hot telemetry cache."""
        db_sessions = self.db.get_watch_sessions()
        active = []
        for s in db_sessions:
            if s.get("status") == "connected":
                w_id = s.get("watch_id")
                telemetry = self.telemetry_cache.get(w_id, {
                    "accel": {"x": 0.0, "y": 0.0, "z": 0.0},
                    "gyro": {"x": 0.0, "y": 0.0, "z": 0.0},
                    "heart_rate": 0
                })
                merged = {**s, "telemetry": telemetry}
                active.append(merged)
        return active
