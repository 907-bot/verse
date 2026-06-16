import logging
from typing import Dict, Optional
from src.database.redis_client import RedisSimulationCache
from src.database.postgres_client import PostgresSimulationManager

logger = logging.getLogger("EmotionTracker")

# Canonical emotion dimensions
EMOTION_KEYS = ["joy", "fear", "anger", "sadness", "trust"]

# Default deltas applied when specific action types fire
ACTION_EMOTION_DELTAS: Dict[str, Dict[str, float]] = {
    "flee":            {"fear": +0.25, "joy": -0.10},
    "gather_resource": {"joy": +0.10, "trust": +0.05},
    "speak":           {"trust": +0.15, "joy": +0.05},
    "move":            {"fear": -0.05},
    "use_item":        {"joy": +0.05},
    "idle":            {"sadness": +0.05},
}

# Emotion deltas triggered by incoming event types
EVENT_EMOTION_DELTAS: Dict[str, Dict[str, float]] = {
    "threat_detected":   {"fear": +0.30, "anger": +0.10},
    "resource_scarce":   {"sadness": +0.15, "anger": +0.10},
    "ally_arrived":      {"joy": +0.20, "trust": +0.15},
    "enemy_spotted":     {"fear": +0.20, "anger": +0.20},
    "trade_success":     {"joy": +0.15, "trust": +0.10},
    "weather_storm":     {"fear": +0.10, "sadness": +0.05},
    "tech_unlocked":     {"joy": +0.25, "trust": +0.10},
}

_DECAY_RATE = 0.05  # Per-tick emotional decay back toward neutral (0.5)
_NEUTRAL    = 0.5
_MIN        = 0.0
_MAX        = 1.0


class EmotionTracker:
    """
    Tracks an NPC's emotional state as a normalised 5-dimension vector.
    State is cached in Redis and snapshotted to Postgres.
    """

    def __init__(self):
        self.cache = RedisSimulationCache()
        self.db    = PostgresSimulationManager()

    # --- Internal helpers ---

    def _clamp(self, val: float) -> float:
        return round(max(_MIN, min(_MAX, val)), 3)

    def _default_emotions(self) -> Dict[str, float]:
        return {k: _NEUTRAL for k in EMOTION_KEYS}

    def _cache_key(self, agent_id: str) -> str:
        return f"sim:agent:{agent_id}:emotions"

    # --- Public API ---

    def get_emotions(self, agent_id: str) -> Dict[str, float]:
        """Returns the current emotion vector, defaulting to neutral if not found."""
        cached = self.cache.get_value(self._cache_key(agent_id))
        if isinstance(cached, dict):
            # Ensure all keys present (backward compat)
            base = self._default_emotions()
            base.update(cached)
            return base
        return self._default_emotions()

    def save_emotions(self, agent_id: str, emotions: Dict[str, float]) -> None:
        """Persists emotion vector to Redis (hot) and Postgres (snapshot)."""
        self.cache.set_value(self._cache_key(agent_id), emotions)
        # Reuse agent_states table to snapshot emotion alongside state
        # (lightweight — avoids a dedicated table)
        existing = self.db.get_agent_state(agent_id) or {}
        existing["emotions"] = emotions
        self.db.save_agent_state(agent_id, existing)

    def update_emotions(
        self,
        agent_id: str,
        event_type: Optional[str] = None,
        action_type: Optional[str] = None,
        custom_delta: Optional[Dict[str, float]] = None
    ) -> Dict[str, float]:
        """
        Applies deltas from an event and/or action to the agent's emotion vector,
        decays all dimensions slightly toward neutral, then saves.
        Returns the updated emotion vector.
        """
        emotions = self.get_emotions(agent_id)

        # Apply event delta
        if event_type and event_type in EVENT_EMOTION_DELTAS:
            for dim, delta in EVENT_EMOTION_DELTAS[event_type].items():
                emotions[dim] = self._clamp(emotions[dim] + delta)

        # Apply action delta
        if action_type and action_type in ACTION_EMOTION_DELTAS:
            for dim, delta in ACTION_EMOTION_DELTAS[action_type].items():
                emotions[dim] = self._clamp(emotions[dim] + delta)

        # Apply custom delta if provided
        if custom_delta:
            for dim, delta in custom_delta.items():
                if dim in emotions:
                    emotions[dim] = self._clamp(emotions[dim] + delta)

        # Decay all dims toward neutral
        for dim in EMOTION_KEYS:
            diff = _NEUTRAL - emotions[dim]
            emotions[dim] = self._clamp(emotions[dim] + diff * _DECAY_RATE)

        self.save_emotions(agent_id, emotions)
        logger.debug(f"[EmotionTracker] {agent_id} emotions → {emotions}")
        return emotions

    def get_emotion_summary(self, agent_id: str) -> str:
        """Returns a short human-readable summary string for use in LLM prompts."""
        emotions = self.get_emotions(agent_id)
        dominant = max(emotions, key=lambda k: abs(emotions[k] - _NEUTRAL))
        dominant_val = emotions[dominant]
        parts = [f"{k}={v:.2f}" for k, v in emotions.items()]
        intensity = "strongly" if abs(dominant_val - _NEUTRAL) > 0.3 else "mildly"
        return f"[{', '.join(parts)}] (feeling {intensity} {dominant})"
