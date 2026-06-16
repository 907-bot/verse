from src.civilization.tech_tree import TechnologyTree

def test_tech_tree_prerequisites():
    tree = TechnologyTree()
    
    # agriculture has no prerequisites
    assert tree.can_research("agriculture", []) is True
    # metallurgy requires agriculture and woodworking
    assert tree.can_research("metallurgy", []) is False
    assert tree.can_research("metallurgy", ["agriculture"]) is False
    assert tree.can_research("metallurgy", ["agriculture", "woodworking"]) is True
    # logistics requires metallurgy
    assert tree.can_research("logistics", ["agriculture", "woodworking"]) is False
    assert tree.can_research("logistics", ["agriculture", "woodworking", "metallurgy"]) is True

def test_research_points_accumulation():
    tree = TechnologyTree()
    
    # Add points (cost is 100)
    pts, unlocked = tree.add_research_points("agriculture", 0.0, 50.0)
    assert pts == 50.0
    assert unlocked is False
    
    pts, unlocked = tree.add_research_points("agriculture", 50.0, 60.0)
    assert pts == 110.0
    assert unlocked is True

def test_modifier_math():
    tree = TechnologyTree()
    
    # Base modifiers
    mods = tree.get_accumulated_modifiers([])
    assert mods["wood_multiplier"] == 1.0
    assert mods["food_multiplier"] == 1.0
    
    # Unlocking agriculture should apply food modifier (1.5x)
    mods = tree.get_accumulated_modifiers(["agriculture"])
    assert mods["food_multiplier"] == 1.5
    assert mods["wood_multiplier"] == 1.0
    
    # Stack multiple unlocks
    mods = tree.get_accumulated_modifiers(["agriculture", "woodworking", "metallurgy"])
    assert mods["food_multiplier"] == 1.5
    assert mods["wood_multiplier"] == 1.5
    assert mods["iron_multiplier"] == 2.0
