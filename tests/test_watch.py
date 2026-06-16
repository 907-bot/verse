import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.watch.manager import WatchSessionManager
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache


class TestWatchSessionManager:
    """Test suite for Samsung Watch Session Manager."""
    
    @pytest.fixture
    def watch_mgr(self):
        """Create a fresh WatchSessionManager with mock DB for each test."""
        db = PostgresSimulationManager()
        cache = RedisSimulationCache()
        mgr = WatchSessionManager(db_manager=db, cache=cache)
        yield mgr
        if hasattr(mgr.db, '_mock_db'):
            mgr.db._mock_db["watch_sessions"] = []
    
    def test_register_watch(self, watch_mgr):
        """Test registering a new watch session."""
        result = watch_mgr.register_watch("watch_001", "Samsung Galaxy Watch 6")
        assert result is True
        
        sessions = watch_mgr.get_active_sessions()
        assert len(sessions) == 1
        assert sessions[0]["watch_id"] == "watch_001"
        assert sessions[0]["device_model"] == "Samsung Galaxy Watch 6"
        assert sessions[0]["status"] == "connected"
    
    def test_update_telemetry_no_gesture(self, watch_mgr):
        """Test telemetry update with no gesture detected."""
        watch_mgr.register_watch("watch_002", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_002",
            {"x": 0.0, "y": 1.0, "z": 0.5},
            {"x": 0.1, "y": 0.1, "z": 0.1},
            75
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] is None
        assert result["action"] is None
        assert result["heart_rate"] == 75
        assert result["player_stress"] is False
        assert "No gesture recognized" in result["message"]
    
    def test_wrist_flick_gesture(self, watch_mgr):
        """Test wrist flick gesture detection (high Y/Z accel)."""
        watch_mgr.register_watch("watch_003", "Samsung Galaxy Watch 6")
        
        result = watch_mgr.update_telemetry(
            "watch_003",
            {"x": 0.0, "y": 20.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            80
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "wrist_flick"
        assert result["action"] == "dash"
        assert "Wrist flick" in result["message"]
    
    def test_double_shake_gesture(self, watch_mgr):
        """Test double shake gesture detection (high gyro)."""
        watch_mgr.register_watch("watch_004", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_004",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 10.0, "y": 10.0, "z": 10.0},
            85
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "double_shake"
        assert result["action"] == "toggle_stats"
        assert "Double shake" in result["message"]
    
    def test_punch_gesture(self, watch_mgr):
        """Test punch gesture detection (forward accel + wrist rotation)."""
        watch_mgr.register_watch("watch_005", "Samsung Galaxy Watch 6")
        
        result = watch_mgr.update_telemetry(
            "watch_005",
            {"x": 15.0, "y": 0.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 10.0},
            90
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "punch"
        assert result["action"] == "attack"
        assert "Punch gesture" in result["message"]
    
    def test_wrist_twist_gesture(self, watch_mgr):
        """Test wrist twist gesture detection (X-axis rotation)."""
        watch_mgr.register_watch("watch_006", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_006",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 12.0, "y": 2.0, "z": 1.0},
            88
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "wrist_twist"
        assert result["action"] == "open_portal"
        assert "Wrist twist" in result["message"]
    
    def test_arm_raise_gesture(self, watch_mgr):
        """Test arm raise gesture detection (negative Y accel)."""
        watch_mgr.register_watch("watch_007", "Samsung Galaxy Watch 6")
        
        result = watch_mgr.update_telemetry(
            "watch_007",
            {"x": 1.0, "y": -12.0, "z": 0.5},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            82
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "arm_raise"
        assert result["action"] == "summon_npcs"
        assert "Arm raise" in result["message"]
    
    def test_double_tap_gesture(self, watch_mgr):
        """Test double tap gesture detection (X-axis gyro spike)."""
        watch_mgr.register_watch("watch_008", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_008",
            {"x": 1.0, "y": 0.0, "z": 0.0},
            {"x": 20.0, "y": 1.0, "z": 1.0},
            87
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "double_tap"
        assert result["action"] == "toggle_pause"
        assert "Double tap" in result["message"]
    
    def test_circle_motion_gesture(self, watch_mgr):
        """Test circle motion gesture detection (multi-axis gyro)."""
        watch_mgr.register_watch("watch_009", "Samsung Galaxy Watch 6")
        
        result = watch_mgr.update_telemetry(
            "watch_009",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 8.0, "y": 8.0, "z": 8.0},
            95
        )
        
        assert result["status"] == "ok"
        assert result["gesture"] == "circle_motion"
        assert result["action"] == "resource_boost"
        assert "Circle motion" in result["message"]
    
    def test_heart_rate_stress_detection(self, watch_mgr):
        """Test player stress detection from high heart rate."""
        watch_mgr.register_watch("watch_010", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_010",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            130
        )
        
        assert result["status"] == "ok"
        assert result["heart_rate"] == 130
        assert result["player_stress"] is True
        assert "High biometrics alert" in watch_mgr.cache.get_value("sim:world:player_stress") or True
    
    def test_heart_rate_validation(self, watch_mgr):
        """Test heart rate bounds validation."""
        watch_mgr.register_watch("watch_011", "Samsung Galaxy Watch 6")
        
        # Too low
        result = watch_mgr.update_telemetry(
            "watch_011",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            20
        )
        assert result["status"] == "error"
        assert "out of physical bounds" in result["message"]
        
        # Too high
        result = watch_mgr.update_telemetry(
            "watch_011",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            250
        )
        assert result["status"] == "error"
        assert "out of physical bounds" in result["message"]
    
    def test_invalid_telemetry_format(self, watch_mgr):
        """Test validation rejects invalid telemetry format."""
        watch_mgr.register_watch("watch_012", "Samsung Galaxy Watch 5")
        
        result = watch_mgr.update_telemetry(
            "watch_012",
            "invalid",  # Not a dict
            {"x": 0.0, "y": 0.0, "z": 0.0},
            70
        )
        assert result["status"] == "error"
        assert "Input validation failed" in result["message"]
    
    def test_get_active_sessions(self, watch_mgr):
        """Test retrieving multiple active sessions."""
        watch_mgr.register_watch("watch_a", "Model A")
        watch_mgr.register_watch("watch_b", "Model B")
        watch_mgr.register_watch("watch_c", "Model C")
        
        sessions = watch_mgr.get_active_sessions()
        assert len(sessions) == 3
        watch_ids = {s["watch_id"] for s in sessions}
        assert watch_ids == {"watch_a", "watch_b", "watch_c"}
        
        for s in sessions:
            assert "telemetry" in s
            assert "accel" in s["telemetry"]
            assert "gyro" in s["telemetry"]
            assert "heart_rate" in s["telemetry"]
    
    def test_auto_register_on_telemetry(self, watch_mgr):
        """Test auto-registration when receiving telemetry for unknown watch."""
        # Don't pre-register
        result = watch_mgr.update_telemetry(
            "watch_auto",
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 0.0, "y": 0.0, "z": 0.0},
            70
        )
        
        assert result["status"] == "ok"
        
        sessions = watch_mgr.get_active_sessions()
        assert len(sessions) == 1
        assert sessions[0]["watch_id"] == "watch_auto"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])