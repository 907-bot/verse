from typing import Dict, Any

class TimeSystem:
    """Simulates a day/night cycle with minutes, hours, days, years, and diurnal phases."""
    
    def __init__(self, start_hour: int = 8, minutes_per_tick: int = 5):
        self.tick_count = 0
        self.minute = 0
        self.hour = start_hour
        self.day = 1
        self.year = 1
        self.minutes_per_tick = minutes_per_tick

    def tick(self) -> Dict[str, Any]:
        """Advances the simulated clock by one tick."""
        self.tick_count += 1
        self.minute += self.minutes_per_tick
        
        if self.minute >= 60:
            self.hour += self.minute // 60
            self.minute = self.minute % 60
            
        if self.hour >= 24:
            self.day += self.hour // 24
            self.hour = self.hour % 24
            
        if self.day > 365:
            self.year += self.day // 365
            self.day = ((self.day - 1) % 365) + 1
            
        return self.get_state()

    def get_phase(self) -> str:
        """Determines the current phase of the day based on the hour."""
        if 6 <= self.hour < 12:
            return "Morning"
        elif 12 <= self.hour < 18:
            return "Afternoon"
        elif 18 <= self.hour < 22:
            return "Evening"
        else:
            return "Night"

    def get_time_string(self) -> str:
        """Returns the current simulated time formatted as HH:MM."""
        return f"{self.hour:02d}:{self.minute:02d}"

    def get_state(self) -> Dict[str, Any]:
        """Returns the full state of the time system."""
        return {
            "tick": self.tick_count,
            "sim_time": self.get_time_string(),
            "phase": self.get_phase(),
            "day": self.day,
            "year": self.year
        }
