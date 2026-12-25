import bpy
import math
import os
import sys
from mathutils import Vector

ASSETS_DIR = "/home/antigravity/pulseflow-promo/assets"
FRAMES_DIR = "/home/antigravity/pulseflow-promo/frames"
os.makedirs(FRAMES_DIR, exist_ok=True)

# Clear scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Render settings (EEVEE, 1280x720, 24fps, 360 frames = 15s)
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 360

scene.eevee.taa_render_samples = 2
scene.eevee.use_bloom = True
scene.eevee.bloom_threshold = 0.85
scene.eevee.bloom_intensity = 0.10
scene.eevee.use_ssr = False
scene.eevee.use_soft_shadows = False

scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
scene.view_settings.look = 'None'

# World background (deep obsidian studio)
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.012, 0.016, 0.032, 1.0)
bg.inputs["Strength"].default_value = 1.0

def make_principled_mat(name, base_color=(0.1, 0.1, 0.1, 1.0), metallic=0.0, roughness=0.3, emission_color=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission_color is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat

def make_screen_mat(name, image_path, emission_strength=1.15, roughness=0.12):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.6

    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path)
    tex.extension = 'CLIP'

    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat

def set_smooth_bezier(obj):
    if obj.animation_data and obj.animation_data.action:
        for fcurve in obj.animation_data.action.fcurves:
            for kp in fcurve.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'

# Studio Floor
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1.65))
floor = bpy.context.active_object
floor.name = "StudioFloor"
floor.data.materials.append(make_principled_mat("FloorMat", base_color=(0.015, 0.02, 0.038, 1.0), metallic=0.15, roughness=0.22))

# Hero Display Parent Empty (allows smooth Apple-style float & tilt)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
display_rig = bpy.context.active_object
display_rig.name = "DisplayRig"

# Screen dimensions: 16:10 aspect (3.2m x 2.0m)
W, H = 3.2, 2.0

# Titanium Bezel Frame
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.04, 0))
bezel = bpy.context.active_object
bezel.name = "TitaniumBezel"
bezel.scale = (W + 0.14, 0.07, H + 0.14)
bpy.ops.object.transform_apply(scale=True)
bev = bezel.modifiers.new(name="Bevel", type='BEVEL')
bev.width = 0.028
bev.segments = 4
bpy.ops.object.shade_smooth()
bezel.data.materials.append(make_principled_mat("TitaniumMat", base_color=(0.14, 0.16, 0.20, 1.0), metallic=0.92, roughness=0.22))
bezel.parent = display_rig

# Main UI Screen Plane (facing -Y)
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.002, 0), rotation=(math.radians(90), 0, 0))
screen = bpy.context.active_object
screen.name = "MainScreen"
screen.scale = (W, H, 1.0)
bpy.ops.object.transform_apply(scale=True)
screen.data.materials.append(make_screen_mat("MainScreenMat", os.path.join(ASSETS_DIR, "ui_main_dashboard.png"), emission_strength=1.15))
screen.parent = display_rig

# Floating 3D KPI Card 1 (Revenue) - pops out on click
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-0.72, -0.02, 0.18), rotation=(math.radians(90), 0, 0))
card_rev = bpy.context.active_object
card_rev.name = "CardRevenue"
card_rev.scale = (1.32, 0.78, 1.0)
bpy.ops.object.transform_apply(scale=True)
card_rev.data.materials.append(make_screen_mat("CardRevMat", os.path.join(ASSETS_DIR, "ui_card_revenue.png"), emission_strength=1.25))
card_rev.data.materials.append(make_principled_mat("CardBackMat", base_color=(0.08, 0.12, 0.22, 1.0), metallic=0.6, roughness=0.2))
sol_c1 = card_rev.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_c1.thickness = 0.025
sol_c1.offset = 1.0
sol_c1.material_offset = 1
sol_c1.material_offset_rim = 1
card_rev.parent = display_rig

# Floating 3D KPI Card 2 (Team Velocity) - pops out on click
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.75, -0.02, -0.15), rotation=(math.radians(90), 0, 0))
card_team = bpy.context.active_object
card_team.name = "CardTeam"
card_team.scale = (1.32, 0.78, 1.0)
bpy.ops.object.transform_apply(scale=True)
card_team.data.materials.append(make_screen_mat("CardTeamMat", os.path.join(ASSETS_DIR, "ui_card_team.png"), emission_strength=1.25))
card_team.data.materials.append(make_principled_mat("CardBackMat2", base_color=(0.08, 0.12, 0.22, 1.0), metallic=0.6, roughness=0.2))
sol_c2 = card_team.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_c2.thickness = 0.025
sol_c2.offset = 1.0
sol_c2.material_offset = 1
sol_c2.material_offset_rim = 1
card_team.parent = display_rig

# Sculpted 3D Mouse Cursor (sleek arrow pointer)
cursor_mesh = bpy.data.meshes.new("CursorMesh")
cursor_obj = bpy.data.objects.new("MouseCursor", cursor_mesh)
bpy.context.collection.objects.link(cursor_obj)

# Arrow vertices in XZ plane (tip at origin (0,0,0)), extruded slightly in Y
verts = [
    (0.00, 0.00, 0.00),     # 0: tip
    (0.00, 0.00, -0.16),    # 1: left edge bottom
    (0.045, 0.00, -0.12),   # 2: inner left notch
    (0.085, 0.00, -0.185),  # 3: tail left
    (0.115, 0.00, -0.168),  # 4: tail right
    (0.075, 0.00, -0.105),  # 5: inner right notch
    (0.125, 0.00, -0.100),  # 6: right wing
]
faces = [(0, 1, 2, 5, 6), (2, 3, 4, 5)]
cursor_mesh.from_pydata(verts, [], faces)
cursor_mesh.update()

solid = cursor_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid.thickness = 0.016
solid.offset = 0.0
bev_cur = cursor_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_cur.width = 0.003
bev_cur.segments = 2
cursor_obj.data.materials.append(make_principled_mat("CursorMat", base_color=(0.98, 0.99, 1.0, 1.0), metallic=0.1, roughness=0.15, emission_color=(0.85, 0.95, 1.0, 1.0), emission_strength=0.6))
cursor_obj.parent = display_rig

# Click Ripple Ring (expands at "One-Click Sync" button)
# Button center on screen: x = +1.03, z = -0.76
bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.008, location=(1.03, -0.025, -0.76), rotation=(math.radians(90), 0, 0))
ripple = bpy.context.active_object
ripple.name = "ClickRipple"
ripple.data.materials.append(make_principled_mat("RippleMat", base_color=(0.22, 0.74, 0.97, 1.0), emission_color=(0.22, 0.74, 0.97, 1.0), emission_strength=3.5))
ripple.parent = display_rig

# Decorative subtle glowing studio spheres in background
for idx, (loc, rad, col) in enumerate([
    ((-2.8, 2.5, 1.2), 0.35, (0.22, 0.74, 0.97, 1.0)),
    ((2.9, 2.8, -0.6), 0.45, (0.66, 0.33, 0.97, 1.0)),
]):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=rad, location=loc)
    orb = bpy.context.active_object
    orb.name = f"AccentOrb_{idx}"
    orb.data.materials.append(make_principled_mat(f"OrbMat_{idx}", base_color=col, metallic=0.2, roughness=0.1, emission_color=col, emission_strength=1.4))

# Studio 3-Point + Rim Area Lighting
def add_area_light(name, loc, rot_deg, energy, size, color):
    ldata = bpy.data.lights.new(name=name, type='AREA')
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    bpy.context.collection.objects.link(lobj)
    lobj.location = loc
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lobj

add_area_light("KeyLight", (-2.5, -4.5, 3.2), (62, 0, -28), energy=180, size=3.5, color=(0.95, 0.97, 1.0))
add_area_light("CyanRim", (-4.0, 1.2, 1.5), (75, 0, -110), energy=220, size=2.5, color=(0.22, 0.74, 0.97))
add_area_light("PurpleRim", (4.0, 1.2, 1.2), (75, 0, 110), energy=220, size=2.5, color=(0.66, 0.33, 0.97))
add_area_light("TopSoft", (0.0, -1.5, 4.5), (15, 0, 0), energy=100, size=4.0, color=(0.9, 0.94, 1.0))

# Camera + CameraTarget (for smooth mouse-following tracking)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
cam_target = bpy.context.active_object
cam_target.name = "CameraTarget"

cam_data = bpy.data.cameras.new("MainCamera")
cam_data.lens = 38
cam_data.dof.use_dof = False
cam_obj = bpy.data.objects.new("MainCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)
scene.camera = cam_obj

track = cam_obj.constraints.new(type='TRACK_TO')
track.target = cam_target
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'

# ==================== ANIMATION KEYFRAMES ====================

# 1. DisplayRig subtle Apple-style reveal & floating tilt
display_rig.location = (0, 0.4, -0.3)
display_rig.rotation_euler = (math.radians(18), math.radians(-28), math.radians(8))
display_rig.keyframe_insert(data_path="location", frame=1)
display_rig.keyframe_insert(data_path="rotation_euler", frame=1)

display_rig.location = (0, 0, 0)
display_rig.rotation_euler = (math.radians(-4), math.radians(4), math.radians(0))
display_rig.keyframe_insert(data_path="location", frame=70)
display_rig.keyframe_insert(data_path="rotation_euler", frame=70)

display_rig.rotation_euler = (math.radians(-2), math.radians(-6), math.radians(0))
display_rig.keyframe_insert(data_path="rotation_euler", frame=200)

display_rig.location = (0, 0, 0.04)
display_rig.rotation_euler = (math.radians(-5), math.radians(8), math.radians(0))
display_rig.keyframe_insert(data_path="location", frame=360)
display_rig.keyframe_insert(data_path="rotation_euler", frame=360)
set_smooth_bezier(display_rig)

# 2. 3D Mouse Cursor path (glides smoothly across UI & clicks "One-Click Sync")
# Start off-screen bottom-right
cursor_obj.location = (1.9, -0.08, -1.2)
cursor_obj.scale = (0.01, 0.01, 0.01)
cursor_obj.keyframe_insert(data_path="location", frame=55)
cursor_obj.keyframe_insert(data_path="scale", frame=55)

# Enter & hover over KPI 1 (Monthly Revenue)
cursor_obj.location = (-0.52, -0.07, 0.58)
cursor_obj.scale = (1.0, 1.0, 1.0)
cursor_obj.keyframe_insert(data_path="location", frame=85)
cursor_obj.keyframe_insert(data_path="scale", frame=85)

# Glide across KPI 2 & 3
cursor_obj.location = (0.35, -0.07, 0.55)
cursor_obj.keyframe_insert(data_path="location", frame=115)

# Glide down to "One-Click Sync >" button (x=1.03, z=-0.76)
cursor_obj.location = (1.03, -0.07, -0.76)
cursor_obj.keyframe_insert(data_path="location", frame=155)
cursor_obj.keyframe_insert(data_path="scale", frame=162)

# Click down!
cursor_obj.location = (1.03, -0.025, -0.76)
cursor_obj.scale = (0.85, 0.85, 0.85)
cursor_obj.keyframe_insert(data_path="location", frame=168)
cursor_obj.keyframe_insert(data_path="scale", frame=168)

# Release click
cursor_obj.location = (1.03, -0.07, -0.76)
cursor_obj.scale = (1.0, 1.0, 1.0)
cursor_obj.keyframe_insert(data_path="location", frame=176)
cursor_obj.keyframe_insert(data_path="scale", frame=176)

# Drift gracefully aside so floating cards shine
cursor_obj.location = (1.38, -0.14, -0.45)
cursor_obj.keyframe_insert(data_path="location", frame=240)

cursor_obj.location = (1.85, -0.14, -0.95)
cursor_obj.scale = (0.01, 0.01, 0.01)
cursor_obj.keyframe_insert(data_path="location", frame=300)
cursor_obj.keyframe_insert(data_path="scale", frame=300)
set_smooth_bezier(cursor_obj)

# 3. Click Ripple animation
ripple.scale = (0.01, 0.01, 0.01)
ripple.keyframe_insert(data_path="scale", frame=166)
ripple.scale = (2.8, 2.8, 2.8)
ripple.keyframe_insert(data_path="scale", frame=192)
ripple.scale = (0.001, 0.001, 0.001)
ripple.keyframe_insert(data_path="scale", frame=198)
set_smooth_bezier(ripple)

# 4. Floating 3D KPI Cards pop out after click (frame 170 -> 210)
card_rev.location = (-0.72, 0.01, 0.18)
card_rev.scale = (0.01, 0.01, 0.01)
card_rev.keyframe_insert(data_path="location", frame=168)
card_rev.keyframe_insert(data_path="scale", frame=168)

card_rev.location = (-0.78, -0.36, 0.22)
card_rev.scale = (1.05, 1.05, 1.05)
card_rev.keyframe_insert(data_path="location", frame=205)
card_rev.keyframe_insert(data_path="scale", frame=205)

card_rev.location = (-0.76, -0.32, 0.20)
card_rev.scale = (1.0, 1.0, 1.0)
card_rev.keyframe_insert(data_path="location", frame=230)
card_rev.keyframe_insert(data_path="scale", frame=230)

card_rev.location = (-0.76, -0.35, 0.24)
card_rev.keyframe_insert(data_path="location", frame=360)
set_smooth_bezier(card_rev)

card_team.location = (0.75, 0.01, -0.15)
card_team.scale = (0.01, 0.01, 0.01)
card_team.keyframe_insert(data_path="location", frame=174)
card_team.keyframe_insert(data_path="scale", frame=174)

card_team.location = (0.80, -0.44, -0.16)
card_team.scale = (1.05, 1.05, 1.05)
card_team.keyframe_insert(data_path="location", frame=212)
card_team.keyframe_insert(data_path="scale", frame=212)

card_team.location = (0.78, -0.38, -0.14)
card_team.scale = (1.0, 1.0, 1.0)
card_team.keyframe_insert(data_path="location", frame=238)
card_team.keyframe_insert(data_path="scale", frame=238)

card_team.location = (0.78, -0.40, -0.10)
card_team.keyframe_insert(data_path="location", frame=360)
set_smooth_bezier(card_team)

# 5. Camera + CameraTarget (smooth Apple-style macro reveal -> mouse follow -> hero orbit)
cam_obj.location = (-2.2, -2.8, -0.4)
cam_target.location = (-0.5, 0.0, -0.15)
cam_obj.keyframe_insert(data_path="location", frame=1)
cam_target.keyframe_insert(data_path="location", frame=1)

# Hero pull-back
cam_obj.location = (-0.5, -5.2, 0.45)
cam_target.location = (-0.1, 0.0, 0.15)
cam_obj.keyframe_insert(data_path="location", frame=75)
cam_target.keyframe_insert(data_path="location", frame=75)

# Follow mouse across KPIs
cam_obj.location = (0.3, -4.4, 0.35)
cam_target.location = (0.25, 0.0, 0.30)
cam_obj.keyframe_insert(data_path="location", frame=115)
cam_target.keyframe_insert(data_path="location", frame=115)

# Follow mouse down to One-Click Sync button (zoom in slightly!)
cam_obj.location = (1.1, -3.7, -0.45)
cam_target.location = (0.85, -0.05, -0.60)
cam_obj.keyframe_insert(data_path="location", frame=168)
cam_target.keyframe_insert(data_path="location", frame=168)

# Pull back & orbit as 3D cards pop out
cam_obj.location = (1.1, -5.3, 0.35)
cam_target.location = (0.0, -0.2, 0.05)
cam_obj.keyframe_insert(data_path="location", frame=245)
cam_target.keyframe_insert(data_path="location", frame=245)

# Sweeping final hero angle
cam_obj.location = (-1.1, -5.5, 0.42)
cam_target.location = (0.0, -0.2, 0.02)
cam_obj.keyframe_insert(data_path="location", frame=360)
cam_target.keyframe_insert(data_path="location", frame=360)

set_smooth_bezier(cam_obj)
set_smooth_bezier(cam_target)

# Save .blend file for reproducibility
bpy.ops.wm.save_as_mainfile(filepath="/home/antigravity/pulseflow-promo/pulseflow_scene.blend")

# Render (supports --test-frame N to test a single frame quickly)
if "--test-frame" in sys.argv:
    idx = sys.argv.index("--test-frame")
    fnum = int(sys.argv[idx + 1])
    scene.frame_set(fnum)
    scene.render.filepath = os.path.join(FRAMES_DIR, f"test_{fnum:04d}.png")
    bpy.ops.render.render(write_still=True)
else:
    scene.render.filepath = os.path.join(FRAMES_DIR, "frame_####.png")
    bpy.ops.render.render(animation=True)
