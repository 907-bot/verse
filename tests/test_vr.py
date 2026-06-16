import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from src.api.app import app
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache
from src.vr.session import VRSessionManager
from src.vr.voice import VoiceCommandProcessor
from src.vr.gesture import GestureProcessor

client = TestClient(app)

# 1. Test VRSessionManager and Session registration/telemetry
def test_vr_session_registration_and_telemetry():
    db = PostgresSimulationManager()
    # Ensure it's in mock mode for unit tests
    assert db.is_mock is True
    
    session_mgr = VRSessionManager(db_manager=db)
    
    # Register session
    sess_id = "test-session-123"
    assert session_mgr.register_session(sess_id, "Meta Quest 3") is True
    
    # Telemetry updates (headset and left/right controller coordinates (X, Y, Z, Roll, Pitch, Yaw))
    head = {"x": 1.0, "y": 2.0, "z": 3.0, "roll": 0.0, "pitch": 45.0, "yaw": 90.0}
    left = {"x": 0.5, "y": 1.5, "z": 2.5, "roll": 10.0, "pitch": 20.0, "yaw": 30.0}
    right = {"x": 1.5, "y": 2.5, "z": 3.5, "roll": -10.0, "pitch": -20.0, "yaw": -30.0}
    
    assert session_mgr.update_telemetry(sess_id, head, left, right) is True
    
    # Check active sessions
    active = session_mgr.get_active_sessions()
    assert len(active) == 1
    assert active[0]["session_id"] == sess_id
    assert active[0]["device_type"] == "Meta Quest 3"
    assert active[0]["status"] == "active"
    assert active[0]["telemetry"]["head"] == head
    assert active[0]["telemetry"]["hand_left"] == left
    assert active[0]["telemetry"]["hand_right"] == right

# 2. Test input validation and sanitization
def test_vr_telemetry_sanitization_errors():
    db = PostgresSimulationManager()
    session_mgr = VRSessionManager(db_manager=db)
    sess_id = "test-session-invalid"
    
    # Invalid coordinate type (string instead of numeric)
    head_invalid = {"x": "invalid_number", "y": 2.0, "z": 3.0, "roll": 0.0, "pitch": 45.0, "yaw": 90.0}
    left = {"x": 0.5, "y": 1.5, "z": 2.5, "roll": 10.0, "pitch": 20.0, "yaw": 30.0}
    right = {"x": 1.5, "y": 2.5, "z": 3.5, "roll": -10.0, "pitch": -20.0, "yaw": -30.0}
    
    assert session_mgr.update_telemetry(sess_id, head_invalid, left, right) is False

# 3. Test VoiceCommandProcessor (regex fallback and LLM mock)
@patch("src.vr.voice.get_llm")
def test_voice_command_regex_fallback(mock_get_llm):
    # Force fallback to regex by throwing an error from mock LLM
    mock_get_llm.side_effect = Exception("LLM offline")
    
    voice_proc = VoiceCommandProcessor()
    
    # Spawn building
    res1 = voice_proc.process_transcript("Spawn a cyberpunk building")
    assert res1["action"] == "spawn"
    assert res1["type"] == "building"
    assert res1["style"] == "cyberpunk"
    
    # Tick simulation
    res2 = voice_proc.process_transcript("Please advance the simulation")
    assert res2["action"] == "tick"
    
    # Status
    res3 = voice_proc.process_transcript("Report faction status")
    assert res3["action"] == "status"
    
    # Unknown
    res4 = voice_proc.process_transcript("Hello world")
    assert res4["action"] == "unknown"

@patch("src.vr.voice.get_llm")
def test_voice_command_llm_parsing(mock_get_llm):
    # Mock ChatOllama client
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content='{"action": "spawn", "type": "portal", "style": "medieval"}')
    mock_get_llm.return_value = mock_llm
    
    voice_proc = VoiceCommandProcessor()
    res = voice_proc.process_transcript("open a portal with medieval style")
    assert res["action"] == "spawn"
    assert res["type"] == "portal"
    assert res["style"] == "medieval"

# 4. Test GestureProcessor and Simulation Effects
def test_gesture_processor_actions():
    db = PostgresSimulationManager()
    cache = RedisSimulationCache()
    
    # Seed some mock agent states for hand_raise gesture
    db.save_agent_state("agent-1", {"name": "Arthur", "personality": {}})
    db.save_agent_state("agent-2", {"name": "Ginevra", "personality": {}})
    
    gesture_proc = GestureProcessor(db_manager=db, cache=cache)
    
    # wrist_twist: spawn portal
    res_twist = gesture_proc.process_gesture("session-1", "wrist_twist")
    assert res_twist["status"] == "ok"
    assert res_twist["action"] == "open_portal"
    assert res_twist["portals_spawned"] == 1
    
    # hand_raise: summon active NPCs
    res_raise = gesture_proc.process_gesture("session-1", "hand_raise")
    assert res_raise["status"] == "ok"
    assert res_raise["action"] == "summon_npcs"
    assert res_raise["summoned_count"] >= 2
    names = [npc["name"] for npc in res_raise["npcs"]]
    assert "Arthur" in names
    assert "Ginevra" in names
    
    # double_tap: pause/unpause simulation
    cache.set_value("sim:world:paused", False)
    res_tap1 = gesture_proc.process_gesture("session-1", "double_tap")
    assert res_tap1["status"] == "ok"
    assert res_tap1["paused"] is True
    
    res_tap2 = gesture_proc.process_gesture("session-1", "double_tap")
    assert res_tap2["status"] == "ok"
    assert res_tap2["paused"] is False
    
    # circle_motion: trigger dynamic resource boost
    cache.set_value("sim:faction:oakhaven_alliance:modifiers", {"wood_multiplier": 1.0, "iron_multiplier": 2.0})
    res_circle = gesture_proc.process_gesture("session-1", "circle_motion")
    assert res_circle["status"] == "ok"
    assert res_circle["modifiers"]["wood_multiplier"] == 5.0
    assert res_circle["modifiers"]["iron_multiplier"] == 10.0

# 5. API router integration tests
@patch("src.vr.voice.get_llm")
def test_api_vr_endpoints(mock_get_llm):
    # Force fallback to regex
    mock_get_llm.side_effect = Exception("LLM offline")

    # POST /vr/session/register
    resp = client.post("/vr/session/register", json={"session_id": "api-session-456", "device_type": "Apple Vision Pro"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["device_type"] == "Apple Vision Pro"
    
    # POST /vr/session/telemetry
    telemetry_payload = {
        "session_id": "api-session-456",
        "head": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0},
        "hand_left": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0},
        "hand_right": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0}
    }
    resp = client.post("/vr/session/telemetry", json=telemetry_payload)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    
    # POST /vr/command/voice (regex check)
    resp = client.post("/vr/command/voice", json={"transcript": "Report faction status"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["parsed"]["action"] == "status"
    
    # POST /vr/command/gesture
    resp = client.post("/vr/command/gesture", json={"session_id": "api-session-456", "gesture_type": "wrist_twist"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["action"] == "open_portal"
