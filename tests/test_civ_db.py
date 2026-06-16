from src.database.postgres_client import PostgresSimulationManager

def test_postgres_faction_mock():
    db = PostgresSimulationManager()
    assert db.is_mock is True
    
    faction_id = "test_fac"
    # Save faction
    success = db.save_faction(
        faction_id=faction_id,
        name="Test Faction",
        treasury=500,
        active_research="woodworking",
        tech_level=2,
        laws={"tax_rate": 0.15}
    )
    assert success is True
    
    # Retrieve faction
    fac = db.get_faction(faction_id)
    assert fac is not None
    assert fac["name"] == "Test Faction"
    assert fac["treasury"] == 500
    assert fac["laws"]["tax_rate"] == 0.15
    
    # Save city
    success = db.save_city(
        city_id="test_city",
        faction_id=faction_id,
        name="Test City",
        population=100,
        resources={"wood": 20}
    )
    assert success is True
    
    # Retrieve city
    city = db.get_city("test_city")
    assert city is not None
    assert city["faction_id"] == faction_id
    assert city["population"] == 100
    
    # Tech progress
    success = db.update_tech_progress(faction_id, "woodworking", 45.0)
    assert success is True
    
    prog = db.get_faction_tech_progress(faction_id)
    assert len(prog) == 1
    assert prog[0]["tech_id"] == "woodworking"
    assert prog[0]["research_points"] == 45.0
