import uuid
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache

def test_postgres_client_mock():
    # Instantiate client; it should fall back to mock since postgres is not running
    pg_mgr = PostgresSimulationManager()
    assert pg_mgr.is_mock is True
    
    world_id = str(uuid.uuid4())
    # Save World
    success = pg_mgr.save_world(world_id, "Test World", "forest", 9.8, {})
    assert success is True
    
    # Save tick
    success = pg_mgr.save_tick(1, world_id, "08:00", "sunny", 20.0, [])
    assert success is True
    
    # Save resource
    success = pg_mgr.update_resource(world_id, "wood", 150, 1.5)
    assert success is True
    
    # Retrieve resource
    res = pg_mgr.get_world_resources(world_id)
    assert len(res) == 1
    assert res[0]["name"] == "wood"
    assert res[0]["quantity"] == 150

def test_redis_client_mock():
    redis_cache = RedisSimulationCache()
    assert redis_cache.is_mock is True
    
    # Cache and get values
    success = redis_cache.set_value("test_key", "hello_world")
    assert success is True
    assert redis_cache.get_value("test_key") == "hello_world"
    
    # Cache dictionary structure
    dict_val = {"a": 1, "b": "two"}
    redis_cache.set_value("dict_key", dict_val)
    retrieved = redis_cache.get_value("dict_key")
    assert retrieved["a"] == 1
    assert retrieved["b"] == "two"
    
    # Set and get world state helper
    redis_cache.set_world_state({
        "tick": 42,
        "sim_time": "12:30",
        "weather": "rainy",
        "temperature": 15.5
    })
    
    state = redis_cache.get_world_state()
    assert state["tick"] == 42
    assert state["sim_time"] == "12:30"
    assert state["weather"] == "rainy"
    assert state["temperature"] == 15.5
