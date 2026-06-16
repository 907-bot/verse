from src.simulation.time_system import TimeSystem

def test_time_system_ticks():
    time_sys = TimeSystem(start_hour=8, minutes_per_tick=5)
    
    # Verify initial state
    state = time_sys.get_state()
    assert state["tick"] == 0
    assert state["sim_time"] == "08:00"
    assert state["phase"] == "Morning"
    
    # Tick 1 (advances 5 minutes)
    state = time_sys.tick()
    assert state["tick"] == 1
    assert state["sim_time"] == "08:05"
    assert state["phase"] == "Morning"
    
    # Run enough ticks to cross hour boundaries
    for _ in range(11): # 55 minutes -> total 60 mins -> 09:00 AM
        time_sys.tick()
        
    state = time_sys.get_state()
    assert state["sim_time"] == "09:00"
    assert state["phase"] == "Morning"

def test_time_phases():
    # Test Afternoon transition (12:00)
    time_sys = TimeSystem(start_hour=11, minutes_per_tick=60)
    state = time_sys.tick()
    assert state["sim_time"] == "12:00"
    assert state["phase"] == "Afternoon"
    
    # Test Evening transition (18:00)
    for _ in range(6):
        time_sys.tick()
    state = time_sys.get_state()
    assert state["sim_time"] == "18:00"
    assert state["phase"] == "Evening"
    
    # Test Night transition (22:00)
    for _ in range(4):
        time_sys.tick()
    state = time_sys.get_state()
    assert state["sim_time"] == "22:00"
    assert state["phase"] == "Night"
