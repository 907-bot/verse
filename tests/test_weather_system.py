from src.simulation.weather_system import WeatherSystem

def test_weather_defaults():
    weather_sys = WeatherSystem(start_weather="sunny", base_temp=20.0)
    state = weather_sys.get_state()
    
    assert state["weather"] == "sunny"
    # Temperature should initialize close to base
    assert 15.0 < state["temperature"] < 25.0

def test_weather_transitions():
    weather_sys = WeatherSystem(start_weather="rainy")
    
    # Force state update calculations on ticks
    for _ in range(50):
        state = weather_sys.tick("Afternoon")
        # Ensure values stay in bounds
        assert 0.0 <= state["humidity"] <= 1.0
        assert state["wind_speed"] >= 0.0
        
    # Check that it supports transitions properly
    weather_sys.current_weather = "stormy"
    weather_sys._transition_weather()
    # Should stay stormy or change to cloudy or rainy (as stormy has 0% chance to go straight to sunny)
    assert weather_sys.current_weather in ["stormy", "cloudy", "rainy"]
