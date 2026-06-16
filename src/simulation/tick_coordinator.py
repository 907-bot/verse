import uuid
import logging
from typing import Dict, Any, List
from src.simulation.time_system import TimeSystem
from src.simulation.weather_system import WeatherSystem
from src.simulation.resource_system import ResourceSystem
from src.simulation.economy_system import EconomySystem
from src.civilization.civ_coordinator import CivilizationCoordinator
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache

logger = logging.getLogger("TickCoordinator")

class WorldTickCoordinator:
    """Orchestrates simulation sub-systems, caches hot state in Redis, and persists ticks in PostgreSQL."""
    
    def __init__(self, world_id: str = None, world_name: str = "Universe Alpha", epoch_interval: int = 10):
        self.world_id = world_id or str(uuid.uuid4())
        self.world_name = world_name
        self.biome_type = "forest"
        self.epoch_interval = epoch_interval
        
        # Initialize Sub-systems
        self.time_sys = TimeSystem()
        self.weather_sys = WeatherSystem()
        self.resource_sys = ResourceSystem()
        self.economy_sys = EconomySystem()
        
        # Initialize Database connections
        self.db = PostgresSimulationManager()
        self.cache = RedisSimulationCache()
        
        # Initialize Faction Cabinet Orchestrator
        self.faction_id = "oakhaven_alliance"
        self.civ_coord = CivilizationCoordinator(self.faction_id, "Oakhaven Alliance")
        
        # Register the world in database persistence layers
        self._register_world()

    def _register_world(self):
        """Persists initial world config to the Postgres and Redis layers."""
        self.db.save_world(
            world_id=self.world_id,
            name=self.world_name,
            biome=self.biome_type,
            gravity=9.8,
            weather_sys={"states": ["sunny", "cloudy", "rainy", "stormy"]}
        )
        # Seed cache configuration
        self.cache.set_value("sim:world:id", self.world_id)
        self.cache.set_value("sim:world:name", self.world_name)
        self.cache.set_value("sim:world:biome", self.biome_type)

    def tick(self) -> Dict[str, Any]:
        """Executes one simulation step across all subsystems and registers database records."""
        # Check if paused
        is_paused = self.cache.get_value("sim:world:paused", False)
        if isinstance(is_paused, str):
            is_paused = is_paused.lower() == "true"
        if is_paused:
            logger.info("Simulation is paused. Tick skipped.")
            current_tick = int(self.cache.get_value("sim:world:tick", 0))
            return {
                "world_id": self.world_id,
                "tick": current_tick,
                "paused": True,
                "message": "Simulation is currently paused."
            }

        # 1. Update Time System
        time_state = self.time_sys.tick()
        current_tick = time_state["tick"]
        
        # 2. Update Weather System
        weather_state = self.weather_sys.tick(time_state["phase"])
        
        # 3. Apply tech tree multipliers to resource regeneration rates
        faction_mods = self.cache.get_value(f"sim:faction:{self.faction_id}:modifiers", {})
        if faction_mods:
            base_rates = {"wood": 1.5, "iron": 0.2, "food": 2.0, "water": 5.0}
            for res_name, base_rate in base_rates.items():
                mult = faction_mods.get(f"{res_name}_multiplier", 1.0)
                self.resource_sys.regeneration_rates[res_name] = base_rate * mult
                
        # 4. Update Resource System
        resource_state = self.resource_sys.tick()
        
        # 5. Update Economy System based on stockpiles
        economy_state = self.economy_sys.tick(resource_state["resources"])
        
        # Build combined state
        combined_state = {
            "world_id": self.world_id,
            "tick": current_tick,
            "sim_time": time_state["sim_time"],
            "phase": time_state["phase"],
            "day": time_state["day"],
            "year": time_state["year"],
            "weather": weather_state["weather"],
            "temperature": weather_state["temperature"],
            "humidity": weather_state["humidity"],
            "wind_speed": weather_state["wind_speed"],
            "resources": resource_state["resources"],
            "prices": economy_state["prices"]
        }
        
        # 6. Cache hot state to Redis
        self.cache.set_world_state({
            "tick": current_tick,
            "sim_time": time_state["sim_time"],
            "phase": time_state["phase"],
            "weather": weather_state["weather"],
            "temperature": weather_state["temperature"]
        })
        self.cache.set_value("sim:world:resources", resource_state["resources"])
        self.cache.set_value("sim:world:prices", economy_state["prices"])
        
        # 7. Execute Faction Epoch Tick at set intervals
        civ_summary = None
        if current_tick % self.epoch_interval == 0:
            civ_summary = self.civ_coord.tick_epoch()
            
        # 8. Persist structured tick state to PostgreSQL
        self.db.save_tick(
            tick_id=current_tick,
            world_id=self.world_id,
            sim_time=time_state["sim_time"],
            weather=weather_state["weather"],
            temp=weather_state["temperature"],
            events=[civ_summary] if civ_summary else []
        )
        
        # Persist resource metrics
        for name, qty in resource_state["resources"].items():
            self.db.update_resource(
                world_id=self.world_id,
                resource_name=name,
                quantity=int(qty),
                regen_rate=self.resource_sys.regeneration_rates.get(name, 1.0)
            )
            
        # 9. Publish tick event over pub/sub
        self.cache.publish_event(f"world:tick:{self.world_id}", combined_state)
        
        logger.info(
            f"[Tick {current_tick}] Time: {time_state['sim_time']} | "
            f"Weather: {weather_state['weather']} ({weather_state['temperature']}°C) | "
            f"Econ Ledger: {economy_state['ledger_size']} TXs"
        )
        if civ_summary:
            logger.info(
                f"--- [Epoch complete] Treasury: {civ_summary['treasury']} gold | "
                f"Tech Level: {civ_summary['tech_level']} | Active Research: {civ_summary['active_research']} ---"
            )
        
        return combined_state

    def run_ticks(self, count: int) -> List[Dict[str, Any]]:
        """Utility to run a consecutive series of simulation ticks."""
        results = []
        for _ in range(count):
            results.append(self.tick())
        return results
