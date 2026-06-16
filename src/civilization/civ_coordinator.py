import logging
from typing import Dict, Any, List, Optional
from src.civilization.tech_tree import TechnologyTree
from src.civilization.civ_agent import CivilizationCabinet
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache
from src.database.neo4j_client import Neo4jRelationshipManager

logger = logging.getLogger("CivCoordinator")

class CivilizationCoordinator:
    """Orchestrates Faction Cabinet decision cycles, technology trees, and data persistence/cache syncing."""
    
    def __init__(self, faction_id: str = "oakhaven_alliance", faction_name: str = "Oakhaven Alliance"):
        self.faction_id = faction_id
        self.faction_name = faction_name
        
        # Sub-systems
        self.tech_tree = TechnologyTree()
        self.cabinet = CivilizationCabinet(faction_id, faction_name)
        
        # Databases
        self.db = PostgresSimulationManager()
        self.cache = RedisSimulationCache()
        
        try:
            self.neo4j_db = Neo4jRelationshipManager()
        except Exception:
            self.neo4j_db = None
            
        self._initialize_faction()

    def _initialize_faction(self):
        """Initializes faction database tables and graph nodes if not present."""
        # Setup Postgres
        existing = self.db.get_faction(self.faction_id)
        if not existing:
            self.db.save_faction(
                faction_id=self.faction_id,
                name=self.faction_name,
                treasury=1000,
                active_research="agriculture",
                tech_level=1,
                laws={"prioritize": "agriculture", "tax_rate": 0.10}
            )
            self.db.save_city(
                city_id="city_oakhaven",
                faction_id=self.faction_id,
                name="Oakhaven",
                population=250,
                resources={"wood": 100, "food": 200}
            )
            self.db.update_tech_progress(self.faction_id, "agriculture", 0.0)
            self.db.update_tech_progress(self.faction_id, "woodworking", 0.0)
            
        # Setup Neo4j
        if self.neo4j_db:
            try:
                self.neo4j_db.create_faction_node(self.faction_id, self.faction_name)
            except Exception as e:
                logger.warning(f"Failed to write Faction to Neo4j graph: {e}")
                
        # Sync initial state to cache
        self.sync_to_cache()

    def get_unlocked_technologies(self) -> List[str]:
        """Queries Postgres to identify all completed research items for this faction."""
        progress = self.db.get_faction_tech_progress(self.faction_id)
        unlocked = []
        for p in progress:
            tech_id = p["tech_id"]
            points = p["research_points"]
            # Retrieve tech details to check cost
            tech = self.tech_tree.technologies.get(tech_id)
            if tech and points >= tech.cost:
                unlocked.append(tech_id)
        return unlocked

    def sync_to_cache(self):
        """Saves current faction stats to Redis cache for NPC nodes to reference."""
        faction = self.db.get_faction(self.faction_id)
        if faction:
            unlocked = self.get_unlocked_technologies()
            modifiers = self.tech_tree.get_accumulated_modifiers(unlocked)
            
            self.cache.set_value(f"sim:faction:{self.faction_id}:name", faction["name"])
            self.cache.set_value(f"sim:faction:{self.faction_id}:treasury", faction["treasury"])
            self.cache.set_value(f"sim:faction:{self.faction_id}:tech_level", faction["tech_level"])
            self.cache.set_value(f"sim:faction:{self.faction_id}:unlocked_techs", unlocked)
            self.cache.set_value(f"sim:faction:{self.faction_id}:laws", faction["laws"])
            self.cache.set_value(f"sim:faction:{self.faction_id}:modifiers", modifiers)

    def tick_epoch(self) -> Dict[str, Any]:
        """Executes one macro faction epoch tick (e.g. daily/weekly decision cycle)."""
        logger.info(f"--- Running Civilization Epoch Tick for '{self.faction_name}' ---")
        
        faction = self.db.get_faction(self.faction_id)
        if not faction:
            return {}
            
        unlocked_techs = self.get_unlocked_technologies()
        
        # 1. Fetch related stats
        city_oakhaven = self.db.get_city("city_oakhaven") or {
            "population": 250, "resources": {"wood": 100, "food": 200}
        }
        
        current_state = {
            "treasury": faction["treasury"],
            "tech_level": faction["tech_level"],
            "unlocked_techs": unlocked_techs,
            "laws": faction["laws"],
            "cities": [city_oakhaven]
        }
        
        # 2. Execute Science Cabinet
        # Get research options (techs where prerequisites are met and not unlocked)
        options = [
            t_id for t_id in self.tech_tree.technologies 
            if self.tech_tree.can_research(t_id, unlocked_techs)
        ]
        
        science_decision = self.cabinet.execute_science_council(current_state, options)
        chosen_tech = science_decision.get("chosen_tech")
        
        # Apply research points tick contribution (e.g. +25 points per epoch)
        if chosen_tech:
            # Get current research points
            all_progress = self.db.get_faction_tech_progress(self.faction_id)
            current_points = 0.0
            for p in all_progress:
                if p["tech_id"] == chosen_tech:
                    current_points = p["research_points"]
                    
            new_points, newly_unlocked = self.tech_tree.add_research_points(
                chosen_tech, current_points, 25.0
            )
            self.db.update_tech_progress(self.faction_id, chosen_tech, new_points)
            
            if newly_unlocked:
                logger.info(f"[CIV UPGRADE] '{self.faction_name}' unlocked technology: {chosen_tech}!")
                unlocked_techs.append(chosen_tech)
                new_tech_level = len(unlocked_techs) + 1
                faction["tech_level"] = new_tech_level
                # Automatically reset active research to None or choose next
                chosen_tech = None

        # 3. Execute Government Cabinet
        gov_decision = self.cabinet.execute_government_council(current_state)
        tax_rate = gov_decision.get("tax_rate", 0.10)
        laws = gov_decision.get("laws", {"prioritize": "agriculture"})
        laws["tax_rate"] = tax_rate
        
        # Simulate tax collection: add tax gold to treasury based on city populations
        collected_taxes = int(city_oakhaven["population"] * tax_rate * 5)
        new_treasury = faction["treasury"] + collected_taxes
        
        # 4. Save choices back to database
        self.db.save_faction(
            faction_id=self.faction_id,
            name=self.faction_name,
            treasury=new_treasury,
            active_research=chosen_tech,
            tech_level=faction["tech_level"],
            laws=laws
        )
        
        # 5. Sync to Cache
        self.sync_to_cache()
        
        epoch_summary = {
            "faction_id": self.faction_id,
            "treasury": new_treasury,
            "active_research": chosen_tech,
            "tech_level": faction["tech_level"],
            "unlocked_techs": unlocked_techs,
            "laws": laws,
            "collected_taxes": collected_taxes
        }
        
        self.cache.publish_event(f"faction:epoch:{self.faction_id}", epoch_summary)
        return epoch_summary
