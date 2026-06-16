import os
import json
import uuid
import logging
import subprocess
from typing import Dict, Any, List

logger = logging.getLogger("BlenderPipeline")

ALLOWED_ASSET_TYPES = ["building", "character"]
ALLOWED_STYLES = ["medieval", "cyberpunk", "alien"]


class BlenderAssetPipeline:
    """
    Coordinates programmatic asset generation tasks by calling Blender headlessly.
    """

    def __init__(self, blender_path: str = "/Applications/Blender.app/Contents/MacOS/blender"):
        self.blender_path = blender_path
        self.generator_script = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "generators",
            "mesh_generator.py"
        )

    def validate_inputs(self, asset_type: str, style: str, seed: int, parameters: Dict[str, Any]):
        """Validates inputs against strict allow-lists and formats to prevent injection."""
        if asset_type not in ALLOWED_ASSET_TYPES:
            raise ValueError(f"Invalid asset_type '{asset_type}'. Allowed: {ALLOWED_ASSET_TYPES}")
        
        if style not in ALLOWED_STYLES:
            raise ValueError(f"Invalid style '{style}'. Allowed: {ALLOWED_STYLES}")
        
        if not isinstance(seed, int):
            raise ValueError("Seed must be an integer.")

        # Validate nested parameters securely
        if not isinstance(parameters, dict):
            raise ValueError("Parameters must be a dictionary.")

        # Height validation
        if "height_floors" in parameters:
            floors = parameters["height_floors"]
            if not isinstance(floors, int) or not (1 <= floors <= 5):
                raise ValueError("height_floors must be an integer between 1 and 5.")

        # Dimension validation
        for dim in ["width", "length", "height"]:
            if dim in parameters:
                val = parameters[dim]
                if not isinstance(val, (int, float)) or not (0.5 <= val <= 10.0):
                    raise ValueError(f"{dim} must be a float between 0.5 and 10.0.")

        # Faction color validation (expect list of 3 floats between 0.0 and 1.0)
        if "faction_color" in parameters:
            color = parameters["faction_color"]
            if not isinstance(color, list) or len(color) != 3 or not all(isinstance(c, (int, float)) and 0.0 <= c <= 1.0 for c in color):
                raise ValueError("faction_color must be a list of 3 RGB float values between 0.0 and 1.0.")

    def generate_asset(
        self,
        asset_type: str,
        style: str,
        seed: int,
        parameters: Dict[str, Any],
        export_dir: str = "export"
    ) -> Dict[str, Any]:
        """
        Triggers the headless Blender python script via subprocess to generate a 3D model.
        Returns asset metadata and file path.
        """
        # 1. Validate inputs to prevent injection attacks
        self.validate_inputs(asset_type, style, seed, parameters)

        # 2. Setup export directory securely (ensure no relative path escapes)
        abs_export_dir = os.path.abspath(export_dir)
        os.makedirs(abs_export_dir, exist_ok=True)

        # Generate unique file identifier
        asset_id = str(uuid.uuid4())
        filename = f"{asset_type}_{style}_{asset_id}.glb"
        output_filepath = os.path.join(abs_export_dir, filename)

        logger.info(f"Triggering Blender generation: type={asset_type}, style={style}, seed={seed}")

        # 3. Form subprocess argument list safely (no shell=True)
        cmd = [
            self.blender_path,
            "--background",
            "--python", self.generator_script,
            "--",
            "--type", asset_type,
            "--style", style,
            "--seed", str(seed),
            "--output", output_filepath,
            "--params", json.dumps(parameters)
        ]

        try:
            # Run the process with a strict timeout of 15 seconds to prevent hung jobs
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False
            )

            # Debug logs for troubleshooting
            logger.debug(f"Blender STDOUT:\n{result.stdout}")
            if result.stderr:
                logger.warning(f"Blender STDERR:\n{result.stderr}")

            if result.returncode != 0:
                raise RuntimeError(f"Blender process exited with code {result.returncode}. Error: {result.stderr}")

            if not os.path.exists(output_filepath) or os.path.getsize(output_filepath) == 0:
                raise RuntimeError(f"Blender process reported success but GLB output file was not created or is empty.")

            file_size = os.path.getsize(output_filepath)
            logger.info(f"Successfully generated asset at {output_filepath} (size: {file_size} bytes)")

            return {
                "id": asset_id,
                "asset_type": asset_type,
                "style": style,
                "seed": seed,
                "filepath": output_filepath,
                "filename": filename,
                "size_bytes": file_size,
                "parameters": parameters
            }

        except subprocess.TimeoutExpired as e:
            logger.error(f"Blender asset generation timed out: {e}")
            raise TimeoutError("Blender generation process timed out (exceeded 15s).")
        except Exception as e:
            logger.error(f"Failed to execute asset generation pipeline: {e}")
            raise
