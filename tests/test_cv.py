import os
import pytest
from fastapi.testclient import TestClient
from src.api.app import app
from src.database.postgres_client import PostgresSimulationManager
from src.cv.pipeline import CVWorldCapturePipeline

client = TestClient(app)

def test_pipeline_validation_and_reconstruction():
    db = PostgresSimulationManager()
    assert db.is_mock is True
    
    pipeline = CVWorldCapturePipeline(db_manager=db)
    
    # 1. Validation - file size too large
    res_large = pipeline.start_reconstruction(
        capture_id="large-test",
        image_bytes_len=20 * 1024 * 1024, # 20MB
        resolution="1920x1080",
        depth_algo="depth_anything_v2"
    )
    assert res_large["status"] == "failed"
    assert "Invalid image file size" in res_large["error"]
    
    # 2. Validation - invalid resolution format
    res_res_format = pipeline.start_reconstruction(
        capture_id="res-format-test",
        image_bytes_len=1024 * 1024,
        resolution="invalid_res",
        depth_algo="depth_anything_v2"
    )
    assert res_res_format["status"] == "failed"
    assert "Invalid resolution format" in res_res_format["error"]
    
    # 3. Validation - resolution out of bounds
    res_res_bounds = pipeline.start_reconstruction(
        capture_id="res-bounds-test",
        image_bytes_len=1024 * 1024,
        resolution="99999x99999",
        depth_algo="depth_anything_v2"
    )
    assert res_res_bounds["status"] == "failed"
    assert "Resolution dimensions out of bounds" in res_res_bounds["error"]
    
    # 4. Validation - unsupported algorithm
    res_algo = pipeline.start_reconstruction(
        capture_id="algo-test",
        image_bytes_len=1024 * 1024,
        resolution="1920x1080",
        depth_algo="unsupported_algo"
    )
    assert res_algo["status"] == "failed"
    assert "Unsupported depth estimation algorithm" in res_algo["error"]
    
    # 5. Success case
    cap_id = "success-test"
    res_success = pipeline.start_reconstruction(
        capture_id=cap_id,
        image_bytes_len=2 * 1024 * 1024, # 2MB
        resolution="1280x720",
        depth_algo="depth_anything_v2"
    )
    assert res_success["status"] == "completed"
    assert res_success["splats_count"] == 1000
    filepath = res_success["filepath"]
    assert filepath == f"export/{cap_id}.ply"
    assert os.path.exists(filepath)
    
    # Read file and verify PLY headers
    with open(filepath, "r") as f:
        header = [f.readline().strip() for _ in range(9)]
        assert header[0] == "ply"
        assert header[1] == "format ascii 1.0"
        assert header[2] == "element vertex 1000"
        assert header[3] == "property float x"
        assert header[4] == "property float y"
        assert header[5] == "property float z"
        assert header[6] == "property uchar red"
        assert header[7] == "property uchar green"
        assert header[8] == "property uchar blue"
    
    # Clean up file
    if os.path.exists(filepath):
        os.remove(filepath)

def test_api_cv_endpoints():
    # 1. POST /cv/capture/start (success)
    payload = {
        "image_bytes_len": 5 * 1024 * 1024,
        "resolution": "1920x1080",
        "depth_algo": "zoedepth"
    }
    resp = client.post("/cv/capture/start", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "capture_id" in data
    assert data["splats_count"] == 1000
    filepath = data["filepath"]
    assert os.path.exists(filepath)
    
    capture_id = data["capture_id"]
    
    # 2. GET /cv/capture/{capture_id}
    resp_get = client.get(f"/cv/capture/{capture_id}")
    assert resp_get.status_code == 200
    get_data = resp_get.json()
    assert get_data["status"] == "ok"
    assert get_data["capture"]["capture_id"] == capture_id
    assert get_data["capture"]["status"] == "completed"
    assert get_data["capture"]["resolution"] == "1920x1080"
    assert get_data["capture"]["depth_algo"] == "zoedepth"
    assert get_data["capture"]["splats_count"] == 1000
    
    # 3. GET /cv/capture/list
    resp_list = client.get("/cv/capture/list")
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert list_data["status"] == "ok"
    # Ensure our capture is in the list
    ids = [cap["capture_id"] for cap in list_data["captures"]]
    assert capture_id in ids
    
    # 4. GET /cv/capture/{capture_id} (not found)
    resp_not_found = client.get("/cv/capture/non-existent-id")
    assert resp_not_found.status_code == 404
    
    # Clean up file
    if os.path.exists(filepath):
        os.remove(filepath)
