from fastapi.testclient import TestClient
from src.api.app import app
from src.database.redis_client import RedisSimulationCache
from unittest.mock import patch, MagicMock

client = TestClient(app)


def test_root_and_health():
    # Test root route
    response = client.get("/")
    assert response.status_code == 200
    assert "OmniVerse-X Simulation API" in response.json()["message"]

    # Test health route
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_get_world_state():
    cache = RedisSimulationCache()
    # Seed values in the mock cache
    cache.set_value("sim:world:tick", 42)
    cache.set_value("sim:world:sim_time", "12:00")
    cache.set_value("sim:world:weather", "sunny")
    cache.set_value("sim:world:temperature", 25.5)
    cache.set_value("sim:world:resources", {"wood": 100, "food": 50})
    cache.set_value("sim:world:prices", {"wood": 1.5, "food": 2.0})

    response = client.get("/world/state")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["world"]["tick"] == 42
    assert data["world"]["sim_time"] == "12:00"
    assert data["world"]["weather"] == "sunny"
    assert data["world"]["temperature"] == 25.5
    assert data["world"]["resources"] == {"wood": 100, "food": 50}
    assert data["world"]["prices"] == {"wood": 1.5, "food": 2.0}


def test_get_resources():
    cache = RedisSimulationCache()
    cache.set_value("sim:world:resources", {"wood": 150, "iron": 20})

    response = client.get("/world/resources")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["resources"] == {"wood": 150, "iron": 20}


def test_get_prices():
    cache = RedisSimulationCache()
    cache.set_value("sim:world:prices", {"iron": 10.0, "water": 0.5})

    response = client.get("/world/prices")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["prices"] == {"iron": 10.0, "water": 0.5}


@patch("src.api.routes.world.get_coordinator")
def test_run_tick(mock_get_coordinator):
    mock_coord = MagicMock()
    mock_coord.tick.return_value = {
        "world_id": "test-uuid",
        "tick": 43,
        "sim_time": "12:10",
        "weather": "sunny",
        "temperature": 25.5,
        "resources": {"wood": 101, "food": 51},
        "prices": {"wood": 1.4, "food": 2.1}
    }
    mock_get_coordinator.return_value = mock_coord

    response = client.post("/world/tick")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["tick_result"]["tick"] == 43
    assert data["tick_result"]["sim_time"] == "12:10"
