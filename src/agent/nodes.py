import json
import logging
from typing import Dict, Any, List
from src.agent.state import AgentState
from src.agent.config import get_llm, get_embeddings
from src.database.qdrant_client import QdrantMemoryManager
from src.database.neo4j_client import Neo4jRelationshipManager
from src.database.redis_client import RedisSimulationCache
from src.database.postgres_client import PostgresSimulationManager
from src.narrative.emotion_tracker import EmotionTracker

# Setup logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AgentNodes")

# Clients initialization with fallback
try:
    qdrant_mgr = QdrantMemoryManager()
    qdrant_mgr.create_collection("agent_memories")
except Exception as e:
    logger.warning(f"Could not connect to Qdrant: {e}. Vector memories will be bypassed in dry runs.")
    qdrant_mgr = None

try:
    neo4j_mgr = Neo4jRelationshipManager()
except Exception as e:
    logger.warning(f"Could not connect to Neo4j: {e}. Relationship graph will be bypassed in dry runs.")
    neo4j_mgr = None

try:
    redis_cache = RedisSimulationCache()
except Exception as e:
    logger.warning(f"Could not connect to Redis: {e}. Environment caching fallback enabled.")
    redis_cache = None

try:
    postgres_db = PostgresSimulationManager()
except Exception as e:
    logger.warning(f"Could not connect to PostgreSQL: {e}. Structured persistence fallback enabled.")
    postgres_db = None

try:
    emotion_tracker = EmotionTracker()
except Exception as e:
    logger.warning(f"Could not initialise EmotionTracker: {e}.")
    emotion_tracker = None


def perception_node(state: AgentState) -> AgentState:
    """Layer 1: Filter and structure perceived environment events and retrieve real-time world/faction state."""
    event = state.get("incoming_event", {})
    logger.info(f"[{state['name']}] Perceiving event: {event.get('event_type')}")
    
    # Retrieve simulated environment context if not already provided
    if not state.get("world_context"):
        world_context = {}
        if redis_cache:
            try:
                world_context = redis_cache.get_world_state()
                resources = redis_cache.get_value("sim:world:resources", {})
                prices = redis_cache.get_value("sim:world:prices", {})
                world_context["resources"] = resources
                world_context["prices"] = prices
            except Exception as e:
                logger.error(f"Failed to fetch world state from Redis in perception_node: {e}")
                
        # Fill default placeholders if database is empty/mock
        if not world_context.get("sim_time"):
            world_context.update({
                "tick": 0,
                "sim_time": "08:00",
                "phase": "Morning",
                "weather": "sunny",
                "temperature": 20.0,
                "resources": {"wood": 500, "iron": 100, "food": 400, "water": 1000},
                "prices": {"wood": 10.0, "iron": 45.0, "food": 15.0, "water": 5.0}
            })
            
        # Get faction data
        faction_id = state.get("personality", {}).get("faction_id", "oakhaven_alliance")
        if redis_cache:
            try:
                world_context["faction"] = {
                    "faction_id": faction_id,
                    "name": redis_cache.get_value(f"sim:faction:{faction_id}:name", "Oakhaven Alliance"),
                    "treasury": redis_cache.get_value(f"sim:faction:{faction_id}:treasury", 1000),
                    "tech_level": redis_cache.get_value(f"sim:faction:{faction_id}:tech_level", 1),
                    "unlocked_techs": redis_cache.get_value(f"sim:faction:{faction_id}:unlocked_techs", []),
                    "laws": redis_cache.get_value(f"sim:faction:{faction_id}:laws", {"tax_rate": 0.10, "prioritize": "agriculture"})
                }
            except Exception as e:
                logger.error(f"Failed to fetch faction state from Redis in perception_node: {e}")
                
        if "faction" not in world_context:
            world_context["faction"] = {
                "faction_id": faction_id,
                "name": "Oakhaven Alliance",
                "treasury": 1000,
                "tech_level": 1,
                "unlocked_techs": [],
                "laws": {"tax_rate": 0.10, "prioritize": "agriculture"}
            }
            
        state["world_context"] = world_context

    # Pull current emotion state for this agent
    agent_id = state["agent_id"]
    if emotion_tracker:
        try:
            state["emotions"] = emotion_tracker.get_emotions(agent_id)
        except Exception as e:
            logger.error(f"Failed to fetch emotion state: {e}")
            state.setdefault("emotions", {k: 0.5 for k in ["joy", "fear", "anger", "sadness", "trust"]})
    else:
        state.setdefault("emotions", {k: 0.5 for k in ["joy", "fear", "anger", "sadness", "trust"]})

    # Update emotions based on incoming event type
    event_type = state.get("incoming_event", {}).get("event_type")
    if emotion_tracker and event_type:
        try:
            state["emotions"] = emotion_tracker.update_emotions(agent_id, event_type=event_type)
        except Exception as e:
            logger.error(f"Failed to update event emotions: {e}")

    state.setdefault("biography", None)
    return state


def memory_node(state: AgentState) -> AgentState:
    """Layer 2: Query Vector DB and Graph DB for contextual recall."""
    agent_id = state["agent_id"]
    event = state.get("incoming_event", {})
    event_description = f"{event.get('event_type')}: {json.dumps(event.get('event_data', {}))}"
    
    # 1. Fetch from Vector Memory (Qdrant)
    recalled_memories = []
    if qdrant_mgr:
        try:
            embeddings_client = get_embeddings()
            query_vector = embeddings_client.embed_query(event_description)
            recalled = qdrant_mgr.search_memories(
                collection_name="agent_memories",
                agent_id=agent_id,
                query_vector=query_vector,
                limit=3
            )
            recalled_memories = [r["content"] for r in recalled]
            logger.info(f"[{state['name']}] Recalled {len(recalled_memories)} vector memories.")
        except Exception as e:
            logger.error(f"Error querying vector database: {e}")
            
    # 2. Fetch from Social Relationship Graph (Neo4j)
    recalled_relations = []
    if neo4j_mgr:
        try:
            relations = neo4j_mgr.get_agent_relationships(agent_id)
            for r in relations:
                target_name = r["target"].get("name", "Unknown")
                rel_type = r["relationship"]
                props = r["properties"]
                recalled_relations.append(f"Relationship with {target_name}: {rel_type} (properties: {props})")
            logger.info(f"[{state['name']}] Recalled {len(recalled_relations)} relationships.")
        except Exception as e:
            logger.error(f"Error querying graph database: {e}")
            
    state["memories"] = recalled_memories
    state["relationships"] = recalled_relations
    return state


def reasoning_node(state: AgentState) -> AgentState:
    """Layer 3: Cognitive reasoning using LLM (Internal Monologue)."""
    llm = get_llm()
    
    # Construct details
    personality = state.get("personality", {})
    backstory = personality.get("backstory", "An entity in the virtual universe.")
    traits = personality.get("traits", {})
    fears = personality.get("fears", [])
    values = personality.get("values", [])
    
    memories_str = "\n".join([f"- {m}" for m in state["memories"]]) if state["memories"] else "None"
    relations_str = "\n".join([f"- {r}" for r in state["relationships"]]) if state["relationships"] else "None"
    goals_str = "\n".join([f"- {g['goal']} (Priority: {g['priority']})" for g in state.get("goals", [])]) if state.get("goals") else "None"
    
    # Environment and Faction integration
    world_ctx = state.get("world_context", {})
    faction_ctx = world_ctx.get("faction", {})
    env_str = (
        f"Simulated Time: {world_ctx.get('sim_time', '08:00')} ({world_ctx.get('phase', 'Morning')})\n"
        f"Weather: {world_ctx.get('weather', 'sunny')} ({world_ctx.get('temperature', 20.0)}°C)\n"
        f"Available Stockpiles: {json.dumps(world_ctx.get('resources', {}))}\n"
        f"Market Commodity Prices: {json.dumps(world_ctx.get('prices', {}))}\n"
        f"Your Faction: {faction_ctx.get('name', 'Independent')}\n"
        f"Faction Treasury: {faction_ctx.get('treasury', 0)} gold | Tech Level: {faction_ctx.get('tech_level', 1)}\n"
        f"Completed Technologies: {json.dumps(faction_ctx.get('unlocked_techs', []))}\n"
        f"Current Faction Laws: {json.dumps(faction_ctx.get('laws', {}))}"
    )
    
    event = state.get("incoming_event", {})
    event_str = f"Type: {event.get('event_type')}\nData: {json.dumps(event.get('event_data', {}))}"

    # Build emotion summary string for prompt
    emotions = state.get("emotions", {})
    if emotion_tracker and state.get("agent_id"):
        try:
            emotion_summary = emotion_tracker.get_emotion_summary(state["agent_id"])
        except Exception:
            emotion_summary = ", ".join(f"{k}={v:.2f}" for k, v in emotions.items()) if emotions else "neutral"
    else:
        emotion_summary = ", ".join(f"{k}={v:.2f}" for k, v in emotions.items()) if emotions else "neutral"

    prompt = f"""You are {state['name']}. Write your internal monologue (first-person reasoning) in response to the event.

Your Background:
{backstory}

Your Personality Traits: {json.dumps(traits)}
Your Core Values: {json.dumps(values)}
Your Deepest Fears: {json.dumps(fears)}

Your Active Goals:
{goals_str}

Your Current Environment:
{env_str}

Your Emotional State: {emotion_summary}

Your Past Memories:
{memories_str}

Your Social Relationships:
{relations_str}

Incoming Event:
{event_str}

Write a short internal monologue explaining how you feel about this event, what memory it triggers, and what strategy you should adopt. Respond only with your thoughts. Keep it under 4 sentences. Do NOT write "{state['name']}:" or "Internal monologue:" before your response. Write in the first person ("I")."""
    
    try:
        response = llm.invoke(prompt)
        state["reasoning"] = response.content.strip()
        logger.info(f"[{state['name']}] Internal Monologue: {state['reasoning']}")
    except Exception as e:
        logger.error(f"LLM execution failed in reasoning: {e}")
        state["reasoning"] = "I must stay alert and react cautiously."
        
    return state


def planning_node(state: AgentState) -> AgentState:
    """Layer 4: Goal setting and target action selection."""
    llm = get_llm()
    
    goals_str = "\n".join([f"- {g['goal']} (Priority: {g['priority']})" for g in state.get("goals", [])]) if state.get("goals") else "None"
    
    prompt = f"""You are {state['name']}. Based on your current goals and internal monologue, output your decisions in JSON.

Current Goals:
{goals_str}

Internal Monologue:
{state['reasoning']}

Decide on:
1. Your updated goals (you can add new goals, remove met goals, or adjust priorities between 0.0 and 1.0).
2. The immediate next action you will execute. The action must be one of:
   - 'speak' (talk to someone nearby)
   - 'move' (walk towards a direction or coordinate)
   - 'use_item' (use an item from inventory)
   - 'gather_resource' (gather wood, food, water, or mine iron from environment)
   - 'flee' (run away from threat)
   - 'idle' (wait or observe)
3. Action parameters (e.g., coordinates to move to, text message to speak, item to use, resource name/amount to gather).

Return ONLY a valid JSON object. Do not include markdown code block syntax (like ```json).
JSON Structure:
{{
  "goals": [
    {{"goal": "description of goal", "priority": 0.8}}
  ],
  "chosen_action": "action_name",
  "action_parameters": {{
    "speech": "text to say (only if action is speak)",
    "direction": [x, y, z],
    "item_id": "id",
    "resource": "wood / iron / food / water (only if action is gather_resource)",
    "amount": 10.0
  }}
}}"""
    
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        # Strip markdown if LLM output included it
        if content.startswith("```json"):
            content = content.replace("```json", "", 1)
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        decision = json.loads(content)
        state["goals"] = decision.get("goals", state.get("goals", []))
        state["action"] = {
            "type": decision.get("chosen_action", "idle"),
            "parameters": decision.get("action_parameters", {})
        }
        logger.info(f"[{state['name']}] Decided Action: {state['action']['type']} with parameters: {state['action']['parameters']}")
    except Exception as e:
        logger.error(f"Failed to generate JSON plan: {e}. Falling back to default idle plan.")
        state["action"] = {"type": "idle", "parameters": {}}
        
    return state


def action_node(state: AgentState) -> AgentState:
    """Layer 5: Execute action, update world resource state, and store results as new episodic memory."""
    agent_id = state["agent_id"]
    event = state.get("incoming_event", {})
    action = state.get("action", {})
    reasoning = state.get("reasoning", "")
    
    # 1. Update resource stockpiles in simulation if gather action is executed
    gather_msg = ""
    if action.get("type") == "gather_resource":
        params = action.get("parameters", {})
        resource_name = params.get("resource", "wood")
        amount = params.get("amount", 10.0)
        
        # Ensure input validation on resource name to prevent injection/bad state
        if resource_name in ["wood", "iron", "food", "water"]:
            try:
                # Retrieve current stockpile from Redis
                if redis_cache:
                    resources = redis_cache.get_value("sim:world:resources", {})
                    if resources:
                        current_qty = resources.get(resource_name, 0.0)
                        actual_gathered = min(current_qty, amount)
                        resources[resource_name] = round(current_qty - actual_gathered, 2)
                        redis_cache.set_value("sim:world:resources", resources)
                        gather_msg = f" Successfully gathered {actual_gathered} units of {resource_name}."
                        
                        # Also sync back to PostgreSQL using secure parameterized query
                        world_id = state.get("world_context", {}).get("world_id") or "world_alpha"
                        if postgres_db:
                            postgres_db.update_resource(
                                world_id=world_id,
                                resource_name=resource_name,
                                quantity=int(resources[resource_name]),
                                regen_rate=1.5 if resource_name == "wood" else 2.0
                            )
            except Exception as e:
                logger.error(f"Failed to execute gather resource action on simulation DBs: {e}")
    
    # Formulate memory text to store in Vector DB
    memory_text = f"Event: {event.get('event_type')}. Internal Monologue: {reasoning}. Action executed: {action.get('type')} with payload {json.dumps(action.get('parameters', {}))}.{gather_msg}"
    
    # 2. Upsert memory to Vector DB (Qdrant)
    if qdrant_mgr:
        try:
            embeddings_client = get_embeddings()
            vector = embeddings_client.embed_query(memory_text)
            
            # Determine emotional tone and importance based on reasoning/action
            importance = 0.5
            if "flee" in action.get("type", ""):
                importance = 0.8
                emotional_tone = "fear"
            elif "attack" in action.get("type", ""):
                importance = 0.7
                emotional_tone = "anger"
            else:
                emotional_tone = "neutral"
                
            qdrant_mgr.upsert_memory(
                collection_name="agent_memories",
                agent_id=agent_id,
                memory_text=memory_text,
                vector=vector,
                memory_type="episodic",
                importance=importance,
                emotional_tone=emotional_tone
            )
            logger.info(f"[{state['name']}] Logged new episodic memory to Qdrant.")
        except Exception as e:
            logger.error(f"Failed to save memory to vector DB: {e}")

    # 3. Update emotion vector based on executed action
    if emotion_tracker:
        try:
            updated_emotions = emotion_tracker.update_emotions(
                agent_id,
                action_type=action.get("type", "idle")
            )
            state["emotions"] = updated_emotions
        except Exception as e:
            logger.error(f"Failed to update emotion state after action: {e}")

    return state
