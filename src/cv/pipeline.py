import os
import re
import logging
import math
import random
from typing import Optional, Dict, Any
from src.database.postgres_client import PostgresSimulationManager

logger = logging.getLogger("CVWorldCapturePipeline")

class CVWorldCapturePipeline:
    def __init__(self, db_manager: Optional[PostgresSimulationManager] = None):
        self.db = db_manager or PostgresSimulationManager()
        # Create export directory if it doesn't exist
        os.makedirs("export", exist_ok=True)

    def start_reconstruction(self, capture_id: str, image_bytes_len: int, resolution: str, depth_algo: str) -> Dict[str, Any]:
        """Runs the computer vision depth estimation and point cloud reconstruction pipeline."""
        logger.info(f"Starting world capture reconstruction '{capture_id}' with {depth_algo}")

        # 1. Validation & Input Sanitization
        # Max file size limit: 10MB
        MAX_FILE_SIZE = 10 * 1024 * 1024
        if image_bytes_len <= 0 or image_bytes_len > MAX_FILE_SIZE:
            err_msg = f"Invalid image file size: {image_bytes_len} bytes. Limit is 10MB."
            logger.error(err_msg)
            self.db.save_world_capture(capture_id, "failed", resolution, depth_algo, 0, None)
            return {"status": "failed", "error": err_msg}

        # Resolution format check: e.g. "1920x1080"
        match = re.match(r"^(\d+)x(\d+)$", resolution)
        if not match:
            err_msg = f"Invalid resolution format '{resolution}'. Use WIDTHxHEIGHT."
            logger.error(err_msg)
            self.db.save_world_capture(capture_id, "failed", resolution, depth_algo, 0, None)
            return {"status": "failed", "error": err_msg}

        width, height = int(match.group(1)), int(match.group(2))
        if width <= 0 or height <= 0 or width > 8192 or height > 8192:
            err_msg = f"Resolution dimensions out of bounds: {width}x{height}."
            logger.error(err_msg)
            self.db.save_world_capture(capture_id, "failed", resolution, depth_algo, 0, None)
            return {"status": "failed", "error": err_msg}

        # Algorithm allowlist
        allowed_algos = ["depth_anything_v2", "midas", "zoedepth"]
        if depth_algo not in allowed_algos:
            err_msg = f"Unsupported depth estimation algorithm: '{depth_algo}'. Choose from {allowed_algos}."
            logger.error(err_msg)
            self.db.save_world_capture(capture_id, "failed", resolution, depth_algo, 0, None)
            return {"status": "failed", "error": err_msg}

        # Save initial status in database
        self.db.save_world_capture(capture_id, "processing", resolution, depth_algo, 0, None)

        try:
            # 2. Simulated Depth Estimation
            logger.info("Performing depth estimation...")
            # We generate simulated 3D coordinates representing a scanned room
            # Let's create a sphere/box point cloud with 1000 vertices
            points = []
            
            # Simple seed for deterministic test outputs
            random.seed(capture_id)
            
            # Generate points representing a scanned hemispherical room
            # Radius 5m, angle sweeps
            num_points = 1000
            for _ in range(num_points):
                # Spherical coordinates
                theta = random.uniform(0, 2 * math.pi)
                phi = random.uniform(0, math.pi / 2) # Upper hemisphere
                r = random.uniform(2.0, 5.0) # slightly uneven room walls
                
                x = r * math.sin(phi) * math.cos(theta)
                y = r * math.sin(phi) * math.sin(theta)
                z = r * math.cos(phi)
                
                # Colors: give the room some green/brown interior theme
                red = int(random.uniform(50, 150))
                green = int(random.uniform(100, 200))
                blue = int(random.uniform(30, 100))
                
                points.append((x, y, z, red, green, blue))

            # 3. Write standard PLY point cloud file
            filepath = f"export/{capture_id}.ply"
            logger.info(f"Writing point cloud PLY file to {filepath}")
            
            with open(filepath, "w") as f:
                f.write("ply\n")
                f.write("format ascii 1.0\n")
                f.write(f"element vertex {len(points)}\n")
                f.write("property float x\n")
                f.write("property float y\n")
                f.write("property float z\n")
                f.write("property uchar red\n")
                f.write("property uchar green\n")
                f.write("property uchar blue\n")
                f.write("end_header\n")
                for p in points:
                    f.write(f"{p[0]:.4f} {p[1]:.4f} {p[2]:.4f} {p[3]} {p[4]} {p[5]}\n")

            # 4. Save completed record in DB
            self.db.save_world_capture(capture_id, "completed", resolution, depth_algo, len(points), filepath)
            
            logger.info(f"World capture reconstruction complete. Generated {len(points)} splats.")
            return {
                "status": "completed",
                "capture_id": capture_id,
                "splats_count": len(points),
                "filepath": filepath
            }

        except Exception as e:
            err_msg = f"Reconstruction failed due to internal error: {e}"
            logger.exception(err_msg)
            self.db.save_world_capture(capture_id, "failed", resolution, depth_algo, 0, None)
            return {"status": "failed", "error": err_msg}
