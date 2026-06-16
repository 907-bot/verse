import random
from typing import Dict, Any

class WeatherSystem:
    """Simulates dynamic weather states and parameters (temperature, humidity, wind) over time."""
    
    def __init__(self, start_weather: str = "sunny", base_temp: float = 20.0):
        self.current_weather = start_weather
        self.base_temperature = base_temp
        self.temperature = base_temp
        self.humidity = 0.4
        self.wind_speed = 5.0
        
        # Weather transition probabilities: state_from -> {state_to: probability}
        self.transitions = {
            "sunny": {"sunny": 0.80, "cloudy": 0.15, "rainy": 0.05, "stormy": 0.00},
            "cloudy": {"sunny": 0.30, "cloudy": 0.50, "rainy": 0.15, "stormy": 0.05},
            "rainy": {"sunny": 0.10, "cloudy": 0.30, "rainy": 0.50, "stormy": 0.10},
            "stormy": {"sunny": 0.00, "cloudy": 0.20, "rainy": 0.40, "stormy": 0.40}
        }
        
        # Temperature/humidity modifier offsets based on weather
        self.weather_modifiers = {
            "sunny": {"temp": 4.0, "humidity": -0.15, "wind": 2.0},
            "cloudy": {"temp": -1.0, "humidity": 0.10, "wind": 5.0},
            "rainy": {"temp": -4.0, "humidity": 0.40, "wind": 10.0},
            "stormy": {"temp": -7.0, "humidity": 0.50, "wind": 25.0}
        }

    def tick(self, time_phase: str, force_transition: bool = False) -> Dict[str, Any]:
        """Optionally transitions weather and updates ambient factors like temperature."""
        # Only transition weather occasionally to avoid rapid cycling
        if force_transition or random.random() < 0.10:
            self._transition_weather()
            
        self._update_parameters(time_phase)
        return self.get_state()

    def _transition_weather(self):
        """Selects the next weather state based on transition probability distributions."""
        options = self.transitions.get(self.current_weather, self.transitions["sunny"])
        rand = random.random()
        cumulative = 0.0
        
        for state, prob in options.items():
            cumulative += prob
            if rand <= cumulative:
                self.current_weather = state
                break

    def _update_parameters(self, time_phase: str):
        """Calculates temperature, humidity, and wind based on time of day and weather."""
        # Diurnal base temperature adjustments
        phase_offsets = {
            "Morning": 0.0,
            "Afternoon": 5.0,
            "Evening": -2.0,
            "Night": -8.0
        }
        
        phase_offset = phase_offsets.get(time_phase, 0.0)
        mods = self.weather_modifiers.get(self.current_weather, self.weather_modifiers["sunny"])
        
        # Base calculation with small random noise
        noise_temp = random.uniform(-0.5, 0.5)
        self.temperature = self.base_temperature + phase_offset + mods["temp"] + noise_temp
        
        noise_humidity = random.uniform(-0.02, 0.02)
        self.humidity = max(0.0, min(1.0, 0.5 + mods["humidity"] + noise_humidity))
        
        noise_wind = random.uniform(-1.0, 1.0)
        self.wind_speed = max(0.0, mods["wind"] + noise_wind)

    def get_state(self) -> Dict[str, Any]:
        return {
            "weather": self.current_weather,
            "temperature": round(self.temperature, 2),
            "humidity": round(self.humidity, 2),
            "wind_speed": round(self.wind_speed, 2)
        }
