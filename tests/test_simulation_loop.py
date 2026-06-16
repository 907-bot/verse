import pytest
from unittest.mock import patch, MagicMock
from src.simulation.tick_coordinator import WorldTickCoordinator
from src.agent.graph import build_agent_graph

def test_tick_coordinator_execution():
    coordinator = WorldTickCoordinator(world_name="Universe Alpha Test")
    
    # Run 5 ticks sequentially
    results = coordinator.run_ticks(5)
    
    assert len(results) == 5
    assert results[0]["tick"] == 1
    assert results[4]["tick"] == 5
    
    # Confirm resources registered and updated
    res = coordinator.db.get_world_resources(coordinator.world_id)
    assert len(res) > 0
    
    # Time system should have advanced from 08:00
    assert results[4]["sim_time"] == "08:25"

@patch("src.agent.nodes.get_llm")
@patch("src.agent.nodes.get_embeddings")
@patch("src.agent.nodes.qdrant_mgr")
@patch("src.agent.nodes.neo4j_mgr")
def test_agent_graph_with_world_context(
    mock_neo4j_mgr,
    mock_qdrant_mgr,
    mock_get_embeddings,
    mock_get_llm
):
    # Setup mocks for Agent Nodes
    mock_llm = MagicMock()
    # Mock response for internal monologue and planning
    mock_llm.invoke.side_effect = [
        MagicMock(content="It is rainy and cold outside. I should gather some wood to build a fire."), # Reasoning Node response
        MagicMock(content='{"goals": [{"goal": "Build fire", "priority": 0.9}], "chosen_action": "gather_resource", "action_parameters": {"resource": "wood", "amount": 15.0}}') # Planning Node response
    ]
    mock_get_llm.return_value = mock_llm
    
    # Mock Embeddings
    mock_embed = MagicMock()
    mock_embed.embed_query.return_value = [0.1] * 768
    mock_get_embeddings.return_value = mock_embed
    
    # Setup state profile
    agent_state = {
        "agent_id": "test_agent_sim",
        "name": "Aldric",
        "personality": {
            "backstory": "Oakhaven Blacksmith.",
            "traits": {"courage": 0.8},
            "values": ["safety"],
            "fears": []
        },
        "incoming_event": {"event_type": "temperature_drop", "event_data": {"description": "Chilly wind blows."}},
        "world_context": {
            "world_id": "test_world_001",
            "tick": 12,
            "sim_time": "18:00",
            "phase": "Evening",
            "weather": "rainy",
            "temperature": 8.0,
            "resources": {"wood": 400.0, "iron": 50.0, "food": 100.0, "water": 500.0},
            "prices": {"wood": 12.0, "iron": 45.0, "food": 15.0, "water": 5.0}
        },
        "memories": [],
        "relationships": [],
        "reasoning": "",
        "goals": [],
        "action": {}
    }
    
    graph = build_agent_graph()
    
    # Execute cognitive graph cycle
    result = graph.invoke(agent_state)
    
    # Verify outputs
    assert result["action"]["type"] == "gather_resource"
    assert result["action"]["parameters"]["resource"] == "wood"
    assert result["action"]["parameters"]["amount"] == 15.0
    assert "wood" in result["reasoning"] or "rainy" in result["reasoning"]
