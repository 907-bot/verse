import pytest
from unittest.mock import patch, MagicMock
from src.simulation.tick_coordinator import WorldTickCoordinator
from src.civilization.civ_coordinator import CivilizationCoordinator

@patch("src.civilization.civ_agent.get_llm")
def test_civilization_simulation_integration(mock_get_llm):
    # Mock LLM cabinet replies to choose woodworking and set 20% tax
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [
        # Epoch 1
        MagicMock(content='{"chosen_tech": "woodworking", "reasoning": "Scientific woodworking is needed."}'),
        MagicMock(content='{"tax_rate": 0.20, "laws": {"prioritize": "agriculture", "frugal_mode": false}, "reasoning": "Increasing tax."}'),
        # Epoch 2
        MagicMock(content='{"chosen_tech": "woodworking", "reasoning": "Keep researching woodworking."}'),
        MagicMock(content='{"tax_rate": 0.20, "laws": {"prioritize": "agriculture", "frugal_mode": false}, "reasoning": "Stable tax."}')
    ]
    mock_get_llm.return_value = mock_llm
    
    # Initialize coordinator with epoch every 2 ticks for fast testing
    coordinator = WorldTickCoordinator(world_name="Civ Test World", epoch_interval=2)
    
    # Reset faction treasury and progress to test advancement
    coordinator.civ_coord.db.save_faction(
        faction_id=coordinator.faction_id,
        name="Oakhaven Alliance",
        treasury=100,
        active_research="woodworking",
        tech_level=1,
        laws={"tax_rate": 0.10}
    )
    coordinator.civ_coord.db.update_tech_progress(coordinator.faction_id, "woodworking", 80.0) # 80/100 points
    
    # Run 1 tick - no epoch (since tick=1, interval=2)
    state_1 = coordinator.tick()
    assert state_1["tick"] == 1
    
    # Base wood regeneration should be normal (1.5)
    assert coordinator.resource_sys.regeneration_rates["wood"] == 1.5
    
    # Run 2nd tick - triggers epoch
    # Woodworking completes: +25 research points -> 105/100 -> unlocks woodworking!
    # Unlocking woodworking applies a 1.5x wood_multiplier to resource generation
    state_2 = coordinator.tick()
    assert state_2["tick"] == 2
    
    # Verify tech completed and modifiers synced to cache
    unlocked = coordinator.civ_coord.get_unlocked_technologies()
    assert "woodworking" in unlocked
    
    # Run 3rd tick - technology modifier (wood_multiplier = 1.5x) should now be applied!
    state_3 = coordinator.tick()
    # 1.5 base * 1.5 multiplier = 2.25
    assert coordinator.resource_sys.regeneration_rates["wood"] == 2.25
