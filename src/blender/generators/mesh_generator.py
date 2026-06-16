import os
import sys
import json
import argparse
import random

# ── Parse arguments passed to Blender ────────────────────────────────────────
# The arguments after the double-dash "--" are user arguments for our script.
try:
    argv = sys.argv
    if "--" in argv:
        args_idx = argv.index("--")
        script_args = argv[args_idx + 1:]
    else:
        script_args = []
except Exception:
    script_args = []

parser = argparse.ArgumentParser(description="Procedural 3D Asset Generator inside head-less Blender")
parser.add_argument("--type", type=str, required=True, help="Asset type (building or character)")
parser.add_argument("--style", type=str, required=True, help="Style theme (medieval, cyberpunk, alien)")
parser.add_argument("--seed", type=int, default=42, help="RNG seed")
parser.add_argument("--output", type=str, required=True, help="Output GLB filepath")
parser.add_argument("--params", type=str, default="{}", help="Extra parameters JSON string")

parsed = parser.parse_args(script_args)

# Setup randomness
random.seed(parsed.seed)
params = json.loads(parsed.params)

# ── Initialize Blender environment ───────────────────────────────────────────
import bpy

# Clean up default scene (Camera, Lamp, Cube)
if bpy.context.scene:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)


# ── Material helpers ──────────────────────────────────────────────────────────
def create_styled_material(name, color_rgba, roughness=0.5, metallic=0.0, emission_rgba=None):
    """Creates a Principled BSDF material with specified styling options."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Get active Principled BSDF node
    principled = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if principled:
        principled.inputs['Base Color'].default_value = color_rgba
        principled.inputs['Roughness'].default_value = roughness
        principled.inputs['Metallic'].default_value = metallic
        
        # If emission color is supplied, connect/set emission parameters
        if emission_rgba and 'Emission Color' in principled.inputs:
            principled.inputs['Emission Color'].default_value = emission_rgba
            if 'Emission Strength' in principled.inputs:
                principled.inputs['Emission Strength'].default_value = 2.0
    return mat


# Get faction color or default to something suitable
faction_color = params.get("faction_color", [0.7, 0.7, 0.7])
if len(faction_color) == 3:
    faction_color.append(1.0) # Add Alpha channel
faction_color = tuple(faction_color)

# Setup theme-specific materials
if parsed.style == "medieval":
    # Medieval: Stone, Wood, and Faction banner flags
    primary_mat = create_styled_material("Stone", (0.3, 0.3, 0.32, 1.0), roughness=0.8)
    secondary_mat = create_styled_material("Wood", (0.25, 0.15, 0.08, 1.0), roughness=0.7)
    trim_mat = create_styled_material("GoldTrim", (0.85, 0.65, 0.15, 1.0), roughness=0.3, metallic=0.9)
    accent_mat = create_styled_material("BannerColor", faction_color, roughness=0.6)
elif parsed.style == "cyberpunk":
    # Cyberpunk: Dark metals, neon accents
    primary_mat = create_styled_material("DarkMetal", (0.1, 0.1, 0.12, 1.0), roughness=0.3, metallic=0.9)
    secondary_mat = create_styled_material("Chrome", (0.8, 0.8, 0.85, 1.0), roughness=0.1, metallic=1.0)
    trim_mat = create_styled_material("NeonBlue", (0.0, 0.8, 1.0, 1.0), roughness=0.2, emission_rgba=(0.0, 0.8, 1.0, 1.0))
    accent_mat = create_styled_material("NeonFaction", faction_color, roughness=0.2, emission_rgba=faction_color)
else: # alien
    # Alien: Organic, shiny, glowing scales
    primary_mat = create_styled_material("Carapace", (0.05, 0.2, 0.15, 1.0), roughness=0.2, metallic=0.3)
    secondary_mat = create_styled_material("BioLuminescent", (0.6, 0.1, 0.7, 1.0), roughness=0.4, emission_rgba=(0.6, 0.1, 0.7, 1.0))
    trim_mat = create_styled_material("OrganicTendril", (0.3, 0.7, 0.5, 1.0), roughness=0.9)
    accent_mat = create_styled_material("AlienAccents", faction_color, roughness=0.4, metallic=0.7)


# ── Procedural Building logic ─────────────────────────────────────────────────
def generate_building():
    height_floors = params.get("height_floors", 2)
    width = params.get("width", 2.0)
    length = params.get("length", 2.0)

    # 1. Foundation Slab
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
    foundation = bpy.context.active_object
    foundation.name = "Foundation"
    foundation.scale = (width * 1.1, length * 1.1, 0.1)
    foundation.data.materials.append(primary_mat)

    # 2. Add Floors
    for floor in range(height_floors):
        # Room Floor elevation
        z_floor = 0.1 + floor * 1.2
        # Wall paneling
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z_floor + 0.6))
        room = bpy.context.active_object
        room.name = f"Floor_{floor}"
        room.scale = (width, length, 1.2)
        room.data.materials.append(primary_mat)

        # Decorative floor trim ring
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z_floor + 0.05))
        trim = bpy.context.active_object
        trim.name = f"FloorTrim_{floor}"
        trim.scale = (width * 1.04, length * 1.04, 0.1)
        trim.data.materials.append(secondary_mat)

        # Add small window protrusions on front/back
        for y_offset in [-length * 0.48, length * 0.48]:
            bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, y_offset, z_floor + 0.6))
            window = bpy.context.active_object
            window.name = f"Window_{floor}_{'F' if y_offset < 0 else 'B'}"
            window.scale = (1.5, 0.2, 2.0)
            window.data.materials.append(trim_mat)

    # 3. Add Roof based on Style
    z_roof = 0.1 + height_floors * 1.2
    if parsed.style == "medieval":
        # Pyramidal / Sloped Roof
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=width * 0.75, depth=1.0, location=(0, 0, z_roof + 0.5))
        roof = bpy.context.active_object
        roof.name = "MedievalRoof"
        # Rotate cone by 45 degrees to align with square walls
        roof.rotation_euler = (0, 0, 0.785398) # ~45 degrees in radians
        roof.data.materials.append(accent_mat)
        
        # Add a banner flagpole
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.8, location=(0, 0, z_roof + 1.2))
        pole = bpy.context.active_object
        pole.name = "Flagpole"
        pole.data.materials.append(secondary_mat)
        
    elif parsed.style == "cyberpunk":
        # Flat roof landing pad
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z_roof + 0.05))
        pad = bpy.context.active_object
        pad.name = "LandingPad"
        pad.scale = (width * 1.05, length * 1.05, 0.1)
        pad.data.materials.append(secondary_mat)

        # Add neon corner beacon towers
        for x in [-width * 0.48, width * 0.48]:
            for y in [-length * 0.48, length * 0.48]:
                bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=0.4, location=(x, y, z_roof + 0.2))
                beacon = bpy.context.active_object
                beacon.name = "NeonBeacon"
                beacon.data.materials.append(accent_mat)
                
    else: # alien
        # Organic Dome structure
        bpy.ops.mesh.primitive_uv_sphere_add(radius=width * 0.65, location=(0, 0, z_roof))
        dome = bpy.context.active_object
        dome.name = "AlienDome"
        dome.scale = (1.0, 1.0, 0.6) # Squashed dome
        dome.data.materials.append(accent_mat)

        # Add organic tendrils emerging from top
        bpy.ops.mesh.primitive_torus_add(align='WORLD', location=(0, 0, z_roof + 0.4), major_radius=width * 0.3, minor_radius=0.05)
        ring = bpy.context.active_object
        ring.name = "TendrilRing"
        ring.data.materials.append(secondary_mat)


# ── Procedural Character logic ────────────────────────────────────────────────
def generate_character():
    height = params.get("height", 1.8)
    weight = params.get("weight", 1.0)

    # 1. Main Torso
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, height * 0.55))
    torso = bpy.context.active_object
    torso.name = "Torso"
    torso.scale = (0.5 * weight, 0.3 * weight, height * 0.4)
    torso.data.materials.append(primary_mat)

    # Torso chest plate armor (accent)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.16 * weight, height * 0.6))
    chest = bpy.context.active_object
    chest.name = "ChestArmor"
    chest.scale = (0.4 * weight, 0.05 * weight, height * 0.2)
    chest.data.materials.append(accent_mat)

    # 2. Head
    head_z = height * 0.82
    if parsed.style == "alien":
        # Alien head: elongated sphere
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.18, location=(0, 0, head_z))
        head = bpy.context.active_object
        head.scale = (1.0, 1.6, 0.8)
    elif parsed.style == "cyberpunk":
        # Cyberpunk head: metallic blocky visor helmet
        bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 0, head_z))
        head = bpy.context.active_object
        head.scale = (1.0, 1.1, 1.0)
    else: # medieval
        # Medieval: spherical helmet
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(0, 0, head_z))
        head = bpy.context.active_object

    head.name = "Head"
    head.data.materials.append(secondary_mat)

    # Visor / Eyes
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.15 * weight, head_z + 0.02))
    eyes = bpy.context.active_object
    eyes.name = "Visor"
    eyes.scale = (0.24, 0.05, 0.06)
    eyes.data.materials.append(trim_mat)

    # 3. Limbs (Limiting to basic columns representing legs and arms)
    # Left & Right Legs
    for x_offset in [-0.2 * weight, 0.2 * weight]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07 * weight, depth=height * 0.4, location=(x_offset, 0, height * 0.2))
        leg = bpy.context.active_object
        leg.name = f"Leg_{'L' if x_offset < 0 else 'R'}"
        leg.data.materials.append(primary_mat)

    # Left & Right Arms
    for x_offset in [-0.32 * weight, 0.32 * weight]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05 * weight, depth=height * 0.36, location=(x_offset, 0, height * 0.54))
        arm = bpy.context.active_object
        arm.name = f"Arm_{'L' if x_offset < 0 else 'R'}"
        # Rotate arms slightly to make it pose-like
        arm.rotation_euler = (0, 0.15 if x_offset < 0 else -0.15, 0)
        arm.data.materials.append(secondary_mat)


# ── Run Generator ─────────────────────────────────────────────────────────────
if parsed.type == "building":
    generate_building()
elif parsed.type == "character":
    generate_character()

# ── Export to GLB ─────────────────────────────────────────────────────────────
# Ensure all objects in the scene are selected
bpy.ops.object.select_all(action='SELECT')

# Verify destination folder exists
os.makedirs(os.path.dirname(os.path.abspath(parsed.output)), exist_ok=True)

# Export
bpy.ops.export_scene.gltf(
    filepath=parsed.output,
    export_format='GLB',
    use_selection=True
)

print(f"Mesh generated successfully: {parsed.output}")
sys.exit(0)
