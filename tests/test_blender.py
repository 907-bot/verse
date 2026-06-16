import os
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from src.api.app import app
from src.blender.pipeline import BlenderAssetPipeline
from src.database.postgres_client import PostgresSimulationManager

client = TestClient(app)


def test_pipeline_input_validation():
    pipeline = BlenderAssetPipeline()

    # Invalid asset type
    with pytest.raises(ValueError, match="Invalid asset_type"):
        pipeline.validate_inputs("vehicle", "medieval", 42, {})

    # Invalid style
    with pytest.raises(ValueError, match="Invalid style"):
        pipeline.validate_inputs("building", "steampunk", 42, {})

    # Invalid seed
    with pytest.raises(ValueError, match="Seed must be an integer"):
        pipeline.validate_inputs("building", "medieval", "not-an-int", {})

    # Invalid height_floors
    with pytest.raises(ValueError, match="height_floors must be an integer"):
        pipeline.validate_inputs("building", "medieval", 42, {"height_floors": 6})

    with pytest.raises(ValueError, match="height_floors must be an integer"):
        pipeline.validate_inputs("building", "medieval", 42, {"height_floors": 0})

    # Invalid dimensions
    with pytest.raises(ValueError, match="width must be a float"):
        pipeline.validate_inputs("building", "medieval", 42, {"width": 0.1})

    with pytest.raises(ValueError, match="length must be a float"):
        pipeline.validate_inputs("building", "medieval", 42, {"length": 15.0})

    # Invalid faction color
    with pytest.raises(ValueError, match="faction_color must be a list"):
        pipeline.validate_inputs("building", "medieval", 42, {"faction_color": [1.5, 0.5]})

    with pytest.raises(ValueError, match="faction_color must be a list"):
        pipeline.validate_inputs("building", "medieval", 42, {"faction_color": [1.0, 0.5, 2.0]})


def test_pipeline_headless_generation_integration():
    """End-to-end integration test calling the actual Blender installation on this system."""
    pipeline = BlenderAssetPipeline()
    export_dir = "export_test_run"

    try:
        res = pipeline.generate_asset(
            asset_type="building",
            style="medieval",
            seed=42,
            parameters={"height_floors": 2, "width": 1.5, "length": 1.5, "faction_color": [0.1, 0.8, 0.1]},
            export_dir=export_dir
        )

        assert res["asset_type"] == "building"
        assert res["style"] == "medieval"
        assert res["seed"] == 42
        assert os.path.exists(res["filepath"])
        assert res["size_bytes"] > 0
        assert res["filename"].endswith(".glb")

    finally:
        # Cleanup generated test file
        if "res" in locals() and os.path.exists(res["filepath"]):
            os.remove(res["filepath"])
        if os.path.exists(export_dir):
            try:
                os.rmdir(export_dir)
            except Exception:
                pass


def test_api_generate_and_get_assets():
    # 1. Test POST /blender/generate with valid parameters
    payload = {
        "asset_type": "character",
        "style": "cyberpunk",
        "seed": 99,
        "parameters": {
            "height": 1.9,
            "weight": 1.2,
            "faction_color": [0.0, 0.0, 1.0]
        }
    }
    response = client.post("/blender/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["asset_type"] == "character"
    assert data["style"] == "cyberpunk"
    assert "file_url" in data
    assert data["file_url"].startswith("/export/character_cyberpunk_")

    # Confirm the generated GLB is downloadable over the StaticFiles mount
    file_url = data["file_url"]
    download_res = client.get(file_url)
    assert download_res.status_code == 200
    assert len(download_res.content) > 0

    # 2. Test GET /blender/assets
    history_res = client.get("/blender/assets")
    assert history_res.status_code == 200
    history_data = history_res.json()
    assert history_data["status"] == "ok"
    assert len(history_data["assets"]) >= 1

    # Clean up generated asset file
    filename = file_url.split("/")[-1]
    local_path = os.path.join("export", filename)
    if os.path.exists(local_path):
        os.remove(local_path)


def test_api_generate_validation_failures():
    # Invalid type
    response = client.post("/blender/generate", json={
        "asset_type": "spaceship",
        "style": "cyberpunk"
    })
    assert response.status_code == 400

    # Invalid parameter dimensions
    response = client.post("/blender/generate", json={
        "asset_type": "building",
        "style": "alien",
        "parameters": {
            "width": 99.0
        }
    })
    assert response.status_code == 400
