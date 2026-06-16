import pytest
from unittest.mock import MagicMock, patch
from src.agent.graph import build_agent_graph
from src.agent.state import AgentState

# Setup default agent state profile for testing
TEST_PROFILE = {
    "agent_id": "test_agent_007",
    "name": "James",
    "personality": {
        "backstory": "A top intelligence officer.",
        "traits": {"courage": 0.9, "loyalty": 0.95},
        "values": ["truth", "country"],
        "fears": ["failure"]
    },
    "incoming_event": {
        "event_type": "security_breach",
        "event_data": {"description": "Alarms sounding in Section C"}
    },
    "memories": [],
    "relationships": [],
    "reasoning": "",
    "goals": [{"goal": "Protect the base", "priority": 0.9}],
    "action": {}
}

@patch("src.agent.nodes.get_llm")
@patch("src.agent.nodes.get_embeddings")
@patch("src.agent.nodes.qdrant_mgr")
@patch("src.agent.nodes.neo4j_mgr")
def test_agent_graph_execution(
    mock_neo4j_mgr,
    mock_qdrant_mgr,
    mock_get_embeddings,
    mock_get_llm
):
    """Verifies the LangGraph 5-layer workflow runs successfully and updates the AgentState."""
    
    # 1. Mock LLM Response for Reasoning Node
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [
        MagicMock(content="I hear the alarms. I must investigate immediately and secure the documents."), # Reasoning call
        MagicMock(content='{"goals": [{"goal": "Investigate Section C", "priority": 0.9}], "chosen_action": "move", "action_parameters": {"direction": [10.0, 0.0, 5.0]}}') # Planning call
    ]
    mock_get_llm.return_return_value = mock_llm
    mock_get_llm.return_value = mock_llm
    
    # 2. Mock Embeddings response for Qdrant client
    mock_embed = MagicMock()
    mock_embed.embed_query.return_value = [0.1] * 768
    mock_get_embeddings.return_value = mock_embed
    
    # 3. Mock databases search/get relationship calls
    mock_qdrant_mgr.search_memories.return_value = [
        {"content": "Completed basic firearms training in Section C.", "score": 0.85}
    ]
    mock_neo4j_mgr.get_agent_relationships.return_value = [
        {"relationship": "WORKS_AT", "properties": {"since": "2024"}, "target": {"name": "Security Center"}}
    ]
    
    # Build the graph
    graph = build_agent_graph()
    
    # Invoke the graph
    result = graph.invoke(TEST_PROFILE)
    
    # Assertions
    assert result["agent_id"] == "test_agent_007"
    assert len(result["memories"]) > 0
    assert "Completed basic firearms training" in result["memories"][0]
    assert len(result["relationships"]) > 0
    assert "Security Center" in result["relationships"][0]
    assert result["reasoning"] == "I hear the alarms. I must investigate immediately and secure the documents."
    assert result["action"]["type"] == "move"
    assert result["action"]["parameters"]["direction"] == [10.0, 0.0, 5.0]
    assert result["goals"][0]["goal"] == "Investigate Section C"
