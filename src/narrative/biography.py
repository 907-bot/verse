import json
import logging
from typing import Dict, Any, Optional, List
from src.agent.config import get_llm
from src.database.postgres_client import PostgresSimulationManager
from src.database.redis_client import RedisSimulationCache

logger = logging.getLogger("BiographyEngine")

_CACHE_KEY = "sim:agent:{agent_id}:biography"


class BiographyEngine:
    """
    Generates and persists rich first-person NPC biographies using the LLM.
    Biographies are synthesised from personality, top memories, relationships,
    and emotional history — making each NPC feel like a living character.
    """

    def __init__(self):
        self.db    = PostgresSimulationManager()
        self.cache = RedisSimulationCache()

    # --- Cache helpers ---

    def _cache_key(self, agent_id: str) -> str:
        return _CACHE_KEY.format(agent_id=agent_id)

    def _cache_get(self, agent_id: str) -> Optional[str]:
        val = self.cache.get_value(self._cache_key(agent_id))
        return val if isinstance(val, str) and val else None

    def _cache_set(self, agent_id: str, text: str) -> None:
        self.cache.set_value(self._cache_key(agent_id), text)

    # --- Core API ---

    def get_biography(self, agent_id: str) -> Optional[str]:
        """Returns a cached biography (Redis first, Postgres fallback)."""
        cached = self._cache_get(agent_id)
        if cached:
            return cached
        from_db = self.db.get_biography(agent_id)
        if from_db:
            self._cache_set(agent_id, from_db)
        return from_db

    def save_biography(self, agent_id: str, text: str) -> None:
        """Persists biography to both Postgres and Redis."""
        self.db.save_biography(agent_id, text)
        self._cache_set(agent_id, text)

    def generate_biography(
        self,
        agent_id: str,
        name: str,
        personality: Dict[str, Any],
        memories: List[str],
        relationships: List[str],
        emotions: Dict[str, float],
        goals: List[Dict[str, Any]],
        force_regenerate: bool = False,
    ) -> str:
        """
        Generates a rich 3-paragraph first-person biography using the LLM.
        Returns the existing biography if one exists unless force_regenerate=True.
        Falls back to a minimal templated biography if the LLM is unavailable.
        """
        if not force_regenerate:
            existing = self.get_biography(agent_id)
            if existing:
                return existing

        backstory   = personality.get("backstory", "An entity in the virtual universe.")
        traits      = personality.get("traits", {})
        values      = personality.get("values", [])
        fears       = personality.get("fears", [])
        goals_text  = "\n".join(f"- {g['goal']} (priority {g.get('priority', 0.5)})" for g in goals) or "None"
        mem_text    = "\n".join(f"- {m}" for m in memories[:5]) or "None"
        rel_text    = "\n".join(f"- {r}" for r in relationships[:5]) or "None"
        emotion_str = ", ".join(f"{k}={v:.2f}" for k, v in emotions.items())

        prompt = f"""You are writing a rich, immersive, first-person biography for a virtual character named {name}.
Draw from their history, personality, memories, relationships, and current emotional state.

Character Background:
{backstory}

Personality Traits: {json.dumps(traits)}
Core Values: {json.dumps(values)}
Deepest Fears: {json.dumps(fears)}

Active Goals:
{goals_text}

Key Memories (most significant events):
{mem_text}

Social Relationships:
{rel_text}

Current Emotional State: {emotion_str}

Write exactly 3 paragraphs in the FIRST PERSON (as {name} speaking):
1. Who I am and where I came from.
2. What I have experienced and how it has shaped me.
3. What I want, what I fear, and what drives me forward.

Write in vivid, literary prose. Do NOT include section headers or numbering. Start directly with the text."""

        try:
            llm = get_llm()
            response = llm.invoke(prompt)
            biography = response.content.strip()
            logger.info(f"[BiographyEngine] Generated biography for {name} ({agent_id})")
        except Exception as e:
            logger.error(f"[BiographyEngine] LLM call failed: {e}. Using fallback biography.")
            biography = (
                f"I am {name}. {backstory} "
                f"My values are shaped by what I hold dear: {', '.join(values) if values else 'survival and purpose'}. "
                f"I carry forward into each day with determination, seeking to fulfil my goals and protect those I trust."
            )

        self.save_biography(agent_id, biography)
        return biography
