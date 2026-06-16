from typing import Dict, Any, List, Optional

class Technology:
    def __init__(self, tech_id: str, name: str, cost: float, prerequisites: List[str], modifiers: Dict[str, float]):
        self.tech_id = tech_id
        self.name = name
        self.cost = cost
        self.prerequisites = prerequisites
        self.modifiers = modifiers  # e.g., {"wood_multiplier": 1.5, "tax_bonus": 0.05}

class TechnologyTree:
    """Manages technology definition definitions, faction unlock states, and modifiers."""
    
    def __init__(self):
        # Setup technology map
        self.technologies = {
            "agriculture": Technology(
                tech_id="agriculture",
                name="Advanced Agriculture",
                cost=100.0,
                prerequisites=[],
                modifiers={"food_multiplier": 1.5}
            ),
            "woodworking": Technology(
                tech_id="woodworking",
                name="Scientific Woodworking",
                cost=100.0,
                prerequisites=[],
                modifiers={"wood_multiplier": 1.5}
            ),
            "metallurgy": Technology(
                tech_id="metallurgy",
                name="Iron Metallurgy",
                cost=250.0,
                prerequisites=["agriculture", "woodworking"],
                modifiers={"iron_multiplier": 2.0}
            ),
            "logistics": Technology(
                tech_id="logistics",
                name="Urban Logistics",
                cost=500.0,
                prerequisites=["metallurgy"],
                modifiers={"market_tax_discount": 0.5, "water_multiplier": 1.5}
            )
        }

    def can_research(self, tech_id: str, unlocked_techs: List[str]) -> bool:
        """Determines if a faction has unlocked all prerequisites for a technology."""
        if tech_id not in self.technologies:
            return False
        tech = self.technologies[tech_id]
        if tech_id in unlocked_techs:
            return False # Already unlocked
        return all(prereq in unlocked_techs for prereq in tech.prerequisites)

    def add_research_points(
        self, 
        tech_id: str, 
        current_points: float, 
        points_to_add: float
    ) -> tuple[float, bool]:
        """Adds research points. Returns the new points count and whether it unlocked."""
        if tech_id not in self.technologies:
            return current_points, False
            
        tech = self.technologies[tech_id]
        new_points = current_points + points_to_add
        unlocked = new_points >= tech.cost
        
        return round(new_points, 2), unlocked

    def get_accumulated_modifiers(self, unlocked_techs: List[str]) -> Dict[str, float]:
        """Aggregates active production multipliers and modifiers from all unlocked techs."""
        base_modifiers = {
            "wood_multiplier": 1.0,
            "iron_multiplier": 1.0,
            "food_multiplier": 1.0,
            "water_multiplier": 1.0,
            "market_tax_discount": 0.0
        }
        
        for tech_id in unlocked_techs:
            if tech_id in self.technologies:
                mods = self.technologies[tech_id].modifiers
                for key, val in mods.items():
                    if key in base_modifiers:
                        # Multipliers stack multiplicatively or additively based on type
                        if key.endswith("multiplier"):
                            base_modifiers[key] *= val
                        else:
                            base_modifiers[key] += val
                            
        # Round final values
        for key in base_modifiers:
            base_modifiers[key] = round(base_modifiers[key], 2)
            
        return base_modifiers
