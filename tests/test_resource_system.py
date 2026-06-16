from src.simulation.resource_system import ResourceSystem

def test_resource_system():
    res_sys = ResourceSystem(start_resources={"wood": 100, "iron": 50})
    
    # Check initialized values
    state = res_sys.get_state()
    assert state["resources"]["wood"] == 100
    assert state["resources"]["iron"] == 50
    assert state["resources"]["food"] == 400 # Default fallback
    
    # Tick natural regeneration
    res_sys.tick()
    new_state = res_sys.get_state()
    assert new_state["resources"]["wood"] == 101.5 # 100 + 1.5 regen
    assert new_state["resources"]["iron"] == 50.2  # 50 + 0.2 regen

def test_resource_consumption():
    res_sys = ResourceSystem(start_resources={"wood": 50})
    
    # Consume within limit
    consumed = res_sys.consume("wood", 30)
    assert consumed == 30
    assert res_sys.resources["wood"] == 20
    
    # Consume over limit
    consumed = res_sys.consume("wood", 100)
    assert consumed == 20
    assert res_sys.resources["wood"] == 0

def test_resource_capacities():
    res_sys = ResourceSystem(start_resources={"wood": 999})
    res_sys.tick()
    # Regeneration shouldn't exceed max capacity (1000)
    assert res_sys.resources["wood"] == 1000.0
