from unittest.mock import patch, MagicMock
from src.civilization.civ_agent import CivilizationCabinet

@patch("src.civilization.civ_agent.get_llm")
def test_cabinet_agent_planning(mock_get_llm):
    cabinet = CivilizationCabinet("test_fac", "Test Faction")
    
    # 1. Setup mock LLM responses for councils
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [
        # Science council response
        MagicMock(content='{"chosen_tech": "agriculture", "reasoning": "We need to boost food yield."}'),
        # Government council response
        MagicMock(content='{"tax_rate": 0.12, "laws": {"prioritize": "security", "frugal_mode": true}, "reasoning": "Prioritizing guard defense."}')
    ]
    mock_get_llm.return_value = mock_llm
    
    # Science agent execution
    state = {"treasury": 100, "tech_level": 1, "unlocked_techs": []}
    res_sci = cabinet.execute_science_council(state, ["agriculture", "woodworking"])
    assert res_sci["chosen_tech"] == "agriculture"
    assert "food" in res_sci["reasoning"]
    
    # Government agent execution
    res_gov = cabinet.execute_government_council(state)
    assert res_gov["tax_rate"] == 0.12
    assert res_gov["laws"]["prioritize"] == "security"

@patch("src.civilization.civ_agent.get_llm")
def test_cabinet_agent_fallbacks(mock_get_llm):
    # Force LLM calls to raise an exception to test the fallback handlers
    mock_get_llm.side_effect = Exception("Ollama connection failed")
    
    # Execute cabinet agents without mocks
    cabinet = CivilizationCabinet("test_fac", "Test Faction")
    
    # Run science council (fails and falls back)
    res_sci = cabinet.execute_science_council({}, ["woodworking"])
    assert res_sci["chosen_tech"] == "woodworking"
    
    # Run government council (fails and falls back)
    res_gov = cabinet.execute_government_council({})
    assert res_gov["tax_rate"] == 0.10
    assert res_gov["laws"]["prioritize"] == "agriculture"
