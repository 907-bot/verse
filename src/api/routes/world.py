import logging
from fastapi import APIRouter, HTTPException
from src.database.redis_client import RedisSimulationCache
from src.simulation.tick_coordinator import WorldTickCoordinator

logger = logging.getLogger("API.World")
router = APIRouter(prefix="/world", tags=["World"])

# Shared simulation instance (lazily initialised on first use)
_coordinator: WorldTickCoordinator = None

def get_coordinator() -> WorldTickCoordinator:
    global _coordinator
    if _coordinator is None:
        _coordinator = WorldTickCoordinator(world_name="Universe Alpha", epoch_interval=10)
    return _coordinator


@router.get("/state", summary="Get full cached world state")
def get_world_state():
    """Returns the current real-time world state snapshot from Redis."""
    try:
        cache = RedisSimulationCache()
        state = cache.get_world_state()
        resources = cache.get_value("sim:world:resources", {})
        prices    = cache.get_value("sim:world:prices", {})
        state["resources"] = resources
        state["prices"]    = prices
        return {"status": "ok", "world": state}
    except Exception as e:
        logger.error(f"Failed to fetch world state: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve world state.")


@router.get("/resources", summary="Get current resource stockpiles")
def get_resources():
    """Returns live resource stockpile quantities from the Redis cache."""
    try:
        cache     = RedisSimulationCache()
        resources = cache.get_value("sim:world:resources", {})
        return {"status": "ok", "resources": resources}
    except Exception as e:
        logger.error(f"Failed to fetch resources: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve resources.")


@router.get("/prices", summary="Get live market prices")
def get_prices():
    """Returns current commodity market prices from the Redis cache."""
    try:
        cache  = RedisSimulationCache()
        prices = cache.get_value("sim:world:prices", {})
        return {"status": "ok", "prices": prices}
    except Exception as e:
        logger.error(f"Failed to fetch prices: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve prices.")


@router.post("/tick", summary="Manually trigger one simulation tick")
def run_tick():
    """Triggers one world tick across all subsystems and returns the resulting state."""
    try:
        coord = get_coordinator()
        state = coord.tick()
        return {"status": "ok", "tick_result": state}
    except Exception as e:
        logger.error(f"Tick failed: {e}")
        raise HTTPException(status_code=500, detail=f"Tick execution failed: {e}")
