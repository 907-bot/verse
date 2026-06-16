import logging
from typing import Dict, Any, List
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache

logger = logging.getLogger("GestureProcessor")

class GestureProcessor:
    def __init__(self, db_manager: PostgresSimulationManager = None, cache: RedisSimulationCache = None):
        self.db = db_manager or PostgresSimulationManager()
        self.cache = cache or RedisSimulationCache()
        self.portals_spawned = 0

    def process_gesture(self, session_id: str, gesture_type: str) -> Dict[str, Any]:
        """Maps hand tracking gestures to simulation logic and returns state updates."""
        gesture_type = gesture_type.lower()
        logger.info(f"Processing gesture '{gesture_type}' for session '{session_id}'")

        if gesture_type == "wrist_twist":
            self.portals_spawned += 1
            logger.info(f"Portal opened via wrist twist. Total portals spawned: {self.portals_spawned}")
            return {
                "status": "ok",
                "gesture": "wrist_twist",
                "action": "open_portal",
                "portals_spawned": self.portals_spawned,
                "message": "A spatial portal has been opened in the simulation."
            }

        elif gesture_type == "hand_raise":
            # Summon active NPCs (queries and logs)
            npcs = []
            if self.db.is_mock:
                mock_agents = self.db._mock_db.get("agent_states", [])
                for agent in mock_agents:
                    state = agent.get("state_json", {})
                    npcs.append({
                        "agent_id": agent.get("agent_id"),
                        "name": state.get("name", "Unknown NPC")
                    })
            else:
                query = "SELECT agent_id, state_json FROM agent_states;"
                try:
                    import psycopg2
                    from psycopg2.extras import RealDictCursor
                    with self.db.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                        cursor.execute(query)
                        rows = cursor.fetchall()
                        for row in rows:
                            state = row["state_json"]
                            if isinstance(state, str):
                                import json
                                state = json.loads(state)
                            npcs.append({
                                "agent_id": row["agent_id"],
                                "name": state.get("name", "Unknown NPC")
                            })
                except Exception as e:
                    logger.error(f"Failed to query active agents for summoning: {e}")

            npc_names = [npc["name"] for npc in npcs]
            logger.info(f"Summoned active NPCs: {npc_names}")
            return {
                "status": "ok",
                "gesture": "hand_raise",
                "action": "summon_npcs",
                "summoned_count": len(npcs),
                "npcs": npcs,
                "message": f"Summoned active NPCs to coordinates: {', '.join(npc_names)}"
            }

        elif gesture_type == "double_tap":
            # Pause/unpause world simulation
            # Toggle 'sim:world:paused' in cache
            is_paused = self.cache.get_value("sim:world:paused", False)
            if isinstance(is_paused, str):
                is_paused = is_paused.lower() == "true"
            new_paused_state = not is_paused
            self.cache.set_value("sim:world:paused", new_paused_state)
            
            state_str = "paused" if new_paused_state else "unpaused"
            logger.info(f"Simulation has been {state_str} via double tap.")
            return {
                "status": "ok",
                "gesture": "double_tap",
                "action": "toggle_pause",
                "paused": new_paused_state,
                "message": f"World simulation has been {state_str}."
            }

        elif gesture_type == "circle_motion":
            # Trigger a dynamic resource generation boost
            # Fetch modifiers, apply boost (e.g. 5x multipliers for wood, iron, food, water)
            faction_id = "oakhaven_alliance"
            modifiers = self.cache.get_value(f"sim:faction:{faction_id}:modifiers", {})
            if not isinstance(modifiers, dict):
                modifiers = {}
            
            # Boost the multipliers
            boost_mult = 5.0
            modifiers["wood_multiplier"] = modifiers.get("wood_multiplier", 1.0) * boost_mult
            modifiers["iron_multiplier"] = modifiers.get("iron_multiplier", 1.0) * boost_mult
            modifiers["food_multiplier"] = modifiers.get("food_multiplier", 1.0) * boost_mult
            modifiers["water_multiplier"] = modifiers.get("water_multiplier", 1.0) * boost_mult
            
            self.cache.set_value(f"sim:faction:{faction_id}:modifiers", modifiers)
            logger.info(f"Resource generation boost triggered via circle motion. Modifiers: {modifiers}")
            return {
                "status": "ok",
                "gesture": "circle_motion",
                "action": "resource_boost",
                "modifiers": modifiers,
                "message": "Resource regeneration rates boosted by 5x."
            }

        else:
            logger.warning(f"Unrecognized gesture type: {gesture_type}")
            return {
                "status": "error",
                "message": f"Unrecognized gesture type '{gesture_type}'"
            }
