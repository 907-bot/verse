from typing import Dict, Any, Optional

class ResourceSystem:
    """Manages natural resources (wood, iron, food, water) with natural replenishment and extraction mechanics."""
    
    def __init__(self, start_resources: Optional[Dict[str, int]] = None):
        self.resources = {
            "wood": 500,
            "iron": 100,
            "food": 400,
            "water": 1000
        }
        if start_resources:
            self.resources.update(start_resources)
            
        self.max_capacities = {
            "wood": 1000,
            "iron": 300,
            "food": 800,
            "water": 2000
        }
        
        self.regeneration_rates = {
            "wood": 1.5,
            "iron": 0.2,
            "food": 2.0,
            "water": 5.0
        }

    def tick(self) -> Dict[str, Any]:
        """Regenerates resources based on their rates, up to their maximum capacity limits."""
        for res, regen in self.regeneration_rates.items():
            current = self.resources.get(res, 0)
            capacity = self.max_capacities.get(res, 100)
            # Regenerate resources but clamp to max capacity
            new_amount = min(capacity, current + regen)
            self.resources[res] = round(new_amount, 2)
            
        return self.get_state()

    def consume(self, resource_name: str, amount: float) -> float:
        """Attempts to consume an amount of resource. Returns the actual amount consumed."""
        if resource_name not in self.resources:
            return 0.0
            
        current = self.resources[resource_name]
        actual_consumed = min(current, amount)
        self.resources[resource_name] = round(current - actual_consumed, 2)
        return actual_consumed

    def add(self, resource_name: str, amount: float):
        """Adds a resource quantity manually (e.g. from production), clamped to max capacity."""
        if resource_name in self.resources:
            capacity = self.max_capacities.get(resource_name, 1000)
            self.resources[resource_name] = round(
                min(capacity, self.resources[resource_name] + amount), 2
            )

    def get_state(self) -> Dict[str, Any]:
        return {
            "resources": self.resources.copy()
        }
