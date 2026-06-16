import uuid
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.agent.state import AgentState
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache
from src.narrative.biography import BiographyEngine
from src.narrative.emotion_tracker import EmotionTracker

logger = logging.getLogger("API.Agents")
router = APIRouter(prefix="/agent", tags=["Agents"])


# ── Request / Response Models ────────────────────────────────────────────────

class SpawnAgentRequest(BaseModel):
    name: str
    personality: Dict[str, Any] = {
        "backstory": "An inhabitant of the virtual world.",
        "traits": {"brave": 0.6, "curious": 0.8},
        "values": ["survival", "knowledge"],
        "fears": ["isolation"],
        "faction_id": "oakhaven_alliance"
    }
    goals: list = [{"goal": "Explore the surrounding area", "priority": 0.7}]


class InjectEventRequest(BaseModel):
    event_type: str
    event_data: Dict[str, Any] = {}


# ── Shared clients ────────────────────────────────────────────────────────────

def _db() -> PostgresSimulationManager:
    return PostgresSimulationManager()

def _cache() -> RedisSimulationCache:
    return RedisSimulationCache()


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/spawn", summary="Spawn a new NPC agent")
def spawn_agent(req: SpawnAgentRequest):
    """
    Creates a new agent with the given personality and persists it to Postgres.
    Returns the generated agent_id.
    """
    agent_id = str(uuid.uuid4())
    initial_state: Dict[str, Any] = {
        "agent_id":      agent_id,
        "name":          req.name,
        "personality":   req.personality,
        "incoming_event": {},
        "world_context": {},
        "memories":      [],
        "relationships": [],
        "reasoning":     "",
        "goals":         req.goals,
        "action":        {},
        "biography":     None,
        "emotions":      {k: 0.5 for k in ["joy", "fear", "anger", "sadness", "trust"]}
    }
    try:
        db = _db()
        db.save_agent_state(agent_id, initial_state)

        # Seed Neo4j node if available
        try:
            from src.database.neo4j_client import Neo4jRelationshipManager
            neo4j = Neo4jRelationshipManager()
            faction_id = req.personality.get("faction_id", "independent")
            neo4j.create_agent_node(agent_id, req.name, faction=faction_id)
        except Exception:
            pass  # Neo4j optional

        logger.info(f"[API] Spawned agent '{req.name}' with id={agent_id}")
        return {"status": "ok", "agent_id": agent_id, "name": req.name}
    except Exception as e:
        logger.error(f"Failed to spawn agent: {e}")
        raise HTTPException(status_code=500, detail=f"Could not spawn agent: {e}")


@router.get("/{agent_id}/state", summary="Get agent cognitive state")
def get_agent_state(agent_id: str):
    """Retrieves the full persisted cognitive state snapshot for an agent."""
    try:
        db    = _db()
        state = db.get_agent_state(agent_id)
        if state is None:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")
        return {"status": "ok", "state": state}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get agent state: {e}")
        raise HTTPException(status_code=500, detail=f"Could not retrieve agent state: {e}")


@router.post("/{agent_id}/event", summary="Inject event into agent cognitive cycle")
def inject_event(agent_id: str, req: InjectEventRequest):
    """
    Injects an event into the agent's LangGraph cognitive pipeline
    (perception → memory → reasoning → planning → action).
    Returns the resulting reasoning monologue and chosen action.
    """
    try:
        db    = _db()
        saved = db.get_agent_state(agent_id)
        if saved is None:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")

        # Import graph lazily to avoid circular init at module load
        from src.agent.graph import build_agent_graph
        graph = build_agent_graph()

        # Rebuild state with the new event
        state: AgentState = {**saved}  # type: ignore[misc]
        state["agent_id"]      = agent_id
        state["incoming_event"] = {"event_type": req.event_type, "event_data": req.event_data}
        state.setdefault("memories",      [])
        state.setdefault("relationships", [])
        state.setdefault("reasoning",     "")
        state.setdefault("world_context", {})
        state.setdefault("emotions",      {k: 0.5 for k in ["joy","fear","anger","sadness","trust"]})
        state.setdefault("biography",     None)

        result = graph.invoke(state)

        # Persist updated state
        db.save_agent_state(agent_id, dict(result))

        return {
            "status":    "ok",
            "agent_id":  agent_id,
            "reasoning": result.get("reasoning", ""),
            "action":    result.get("action", {}),
            "emotions":  result.get("emotions", {}),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to run cognitive cycle for agent '{agent_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Cognitive cycle failed: {e}")


@router.get("/{agent_id}/biography", summary="Get or generate NPC biography")
def get_biography(agent_id: str, regenerate: bool = False):
    """
    Returns the agent's narrative biography. Generates one via LLM if it
    does not yet exist or if `?regenerate=true` is passed.
    """
    try:
        db    = _db()
        saved = db.get_agent_state(agent_id)
        if saved is None:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")

        engine = BiographyEngine()
        tracker = EmotionTracker()

        biography = engine.generate_biography(
            agent_id         = agent_id,
            name             = saved.get("name", "Unknown"),
            personality      = saved.get("personality", {}),
            memories         = saved.get("memories", []),
            relationships    = saved.get("relationships", []),
            emotions         = tracker.get_emotions(agent_id),
            goals            = saved.get("goals", []),
            force_regenerate = regenerate,
        )
        return {"status": "ok", "agent_id": agent_id, "biography": biography}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to generate biography for '{agent_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Biography generation failed: {e}")


@router.get("/{agent_id}/memories", summary="Get top recalled episodic memories")
def get_memories(agent_id: str, limit: int = 5):
    """Returns the top-N episodic memories recalled from Qdrant for this agent."""
    try:
        from src.database.qdrant_client import QdrantMemoryManager
        from src.agent.config import get_embeddings

        qdrant = QdrantMemoryManager()
        embeddings_client = get_embeddings()
        query_vector = embeddings_client.embed_query(f"memories of agent {agent_id}")
        memories = qdrant.search_memories(
            collection_name="agent_memories",
            agent_id=agent_id,
            query_vector=query_vector,
            limit=limit
        )
        return {"status": "ok", "agent_id": agent_id, "memories": memories}
    except Exception as e:
        logger.error(f"Failed to query memories for '{agent_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Memory query failed: {e}")
