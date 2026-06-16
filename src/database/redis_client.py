import os
import json
import logging
import redis
from typing import Dict, Any, Optional

logger = logging.getLogger("RedisClient")

class RedisSimulationCache:
    """Manages hot real-time simulation state in Redis with mock fallback if Redis is unavailable."""
    
    # Class-level mock cache to share state across instances in mock mode
    _mock_cache: Dict[str, str] = {}
    
    def __init__(self, host: str = None, port: int = None, db: int = 0):
        self.host = host or os.environ.get("REDIS_HOST", "localhost")
        self.port = port or int(os.environ.get("REDIS_PORT", 6379))
        self.db = db
        self.client = None
        self.is_mock = False
        
        self.connect()

    def connect(self):
        """Attempts to connect to Redis. Falls back to mock dictionary caching if unavailable."""
        try:
            self.client = redis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
                decode_responses=True,
                socket_connect_timeout=2.0
            )
            self.client.ping()
            logger.info("Connected to Redis successfully.")
        except Exception as e:
            logger.warning(
                f"Could not connect to Redis: {e}. "
                "Falling back to local cache mode."
            )
            self.is_mock = True

    def set_value(self, key: str, value: Any, expire_seconds: Optional[int] = None) -> bool:
        """Stores a value in the cache."""
        str_val = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
        
        if self.is_mock:
            self._mock_cache[key] = str_val
            return True
            
        try:
            self.client.set(key, str_val, ex=expire_seconds)
            return True
        except Exception as e:
            logger.error(f"Redis set failed for key '{key}': {e}")
            return False

    def get_value(self, key: str, default: Any = None) -> Any:
        """Retrieves a value from the cache."""
        if self.is_mock:
            val = self._mock_cache.get(key)
        else:
            try:
                val = self.client.get(key)
            except Exception as e:
                logger.error(f"Redis get failed for key '{key}': {e}")
                val = None
                
        if val is None:
            return default
            
        # Try to parse as JSON if it looks like a list or dict
        if val.startswith("{") or val.startswith("["):
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return val
        return val

    def publish_event(self, channel: str, message: Dict[str, Any]) -> bool:
        """Publishes a message to a Redis channel for event-driven coordination."""
        str_msg = json.dumps(message)
        
        if self.is_mock:
            logger.debug(f"[Mock Pub/Sub Channel '{channel}']: {str_msg}")
            return True
            
        try:
            self.client.publish(channel, str_msg)
            return True
        except Exception as e:
            logger.error(f"Redis publish failed on channel '{channel}': {e}")
            return False
            
    def set_world_state(self, state: Dict[str, Any]) -> bool:
        """Helper to cache multiple world state fields simultaneously."""
        success = True
        for key, val in state.items():
            if not self.set_value(f"sim:world:{key}", val):
                success = False
        return success

    def get_world_state(self) -> Dict[str, Any]:
        """Retrieves active cached world state parameters."""
        return {
            "tick": int(self.get_value("sim:world:tick", 0)),
            "sim_time": self.get_value("sim:world:sim_time", "08:00"),
            "weather": self.get_value("sim:world:weather", "sunny"),
            "temperature": float(self.get_value("sim:world:temperature", 20.0)),
        }
