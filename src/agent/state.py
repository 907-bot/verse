from typing import TypedDict, List, Dict, Any, Optional

class AgentState(TypedDict):
    """Represents the cognitive state of an agent within the LangGraph pipeline."""
    agent_id: str
    name: str
    personality: Dict[str, Any]
    incoming_event: Dict[str, Any]
    world_context: Dict[str, Any]  # Real-time environment parameters (time, weather, resources, etc.)
    memories: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]]
    reasoning: str
    goals: List[Dict[str, Any]]
    action: Dict[str, Any]
    biography: Optional[str]       # Persistent LLM-generated narrative biography
    emotions: Dict[str, float]     # Emotional state vector: joy, fear, anger, sadness, trust
