import argparse
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
FRAMES_DIR = os.path.join(ROOT_DIR, "frames_v2")
os.makedirs(FRAMES_DIR, exist_ok=True)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--engine", default="auto", choices=["auto", "eevee", "cycles"])
    p.add_argument("--res", default="1080p", choices=["720p", "1080p", "4k"])
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=0, help="0 = auto preset")
    p.add_argument("--test-frames", default="", help="Comma-separated frame numbers for quick preview")
    p.add_argument("--out-dir", default=FRAMES_DIR)
    return p.parse_args(argv)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def set_smooth_bezier(obj, overshoots=False):
    if not obj or not obj.animation_data or not obj.animation_data.action:
        return
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO" if overshoots else "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO" if overshoots else "AUTO_CLAMPED"


def set_shader_node_bezier(node_tree):
    if not node_tree or not node_tree.animation_data or not node_tree.animation_data.action:
        return
    for fc in node_tree.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def make_principled_mat(
    name,
    base_color=(0.1, 0.12, 0.16, 1.0),
    metallic=0.0,
    roughness=0.25,
    coat=0.0,
    emission_color=None,
    emission_strength=0.0,
    alpha=1.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission_color is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    return mat


def make_screen_mat(name, img_path, emission_strength=1.12, roughness=0.14, use_alpha=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35

    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path, check_existing=True)
    tex.extension = "CLIP"
    tex.interpolation = "Cubic"

    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if use_alpha and "Alpha" in bsdf.inputs:
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    return mat, bsdf


def make_dual_screen_mat(name, img_before, img_after, roughness=0.14):
    """Crossfade smoothly between pre-sync and synced UI textures via Mix node."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.30

    t1 = nodes.new("ShaderNodeTexImage")
    t1.image = bpy.data.images.load(img_before, check_existing=True)
    t1.extension = "CLIP"
    t1.interpolation = "Cubic"

    t2 = nodes.new("ShaderNodeTexImage")
    t2.image = bpy.data.images.load(img_after, check_existing=True)
    t2.extension = "CLIP"
    t2.interpolation = "Cubic"

    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["Factor"].default_value = 0.0

    links.new(t1.outputs["Color"], mix.inputs[6])
    links.new(t2.outputs["Color"], mix.inputs[7])
    links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.15
    return mat, mix, bsdf


def create_rounded_slab(name, width, height, depth, radius=0.08, segments=8, mat=None):
    """Create a precision rounded-rectangle slab facing -Y/+Y with bevel edges."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    hw, hh = width / 2.0, height / 2.0
    r = min(radius, hw * 0.45, hh * 0.45)

    corners = [
        (hw - r, hh - r, 0.0),
        (-hw + r, hh - r, math.pi * 0.5),
        (-hw + r, -hh + r, math.pi),
        (hw - r, -hh + r, math.pi * 1.5),
    ]
    pts = []
    for cx, cz, a0 in corners:
        for i in range(segments + 1):
            a = a0 + (math.pi * 0.5) * (i / segments)
            pts.append((cx + r * math.cos(a), -depth / 2.0, cz + r * math.sin(a)))

    front_verts = [bm.verts.new(p) for p in pts]
    face_front = bm.faces.new(front_verts)
    ret = bmesh.ops.extrude_face_region(bm, geom=[face_front])
    back_verts = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=back_verts, vec=(0.0, depth, 0.0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = min(depth * 0.24, 0.012)
    bev.segments = 3
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(32)
    for poly in mesh.polygons:
        poly.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


def create_screen_plane(name, width, height, mat, y_offset=0.0):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, y_offset, 0), rotation=(math.radians(90), 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (width, height, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    return obj


def make_parent_empty(name, loc=(0, 0, 0)):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    bpy.context.collection.objects.link(empty)
    empty.location = loc
    return empty


def attach(child, parent, local_loc=(0, 0, 0), local_rot=(0, 0, 0)):
    child.parent = parent
    child.matrix_parent_inverse.identity()
    child.location = local_loc
    child.rotation_euler = local_rot


def add_area_light(name, loc, rot_deg, energy, size, color):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    bpy.context.collection.objects.link(lobj)
    lobj.location = loc
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lobj


def detect_cycles_gpu():
    prefs = bpy.context.preferences.addons.get("cycles")
    if not prefs:
        return None
    cprefs = prefs.preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            cprefs.compute_device_type = backend
            cprefs.refresh_devices() if hasattr(cprefs, "refresh_devices") else cprefs.get_devices()
            gpus = [d for d in cprefs.devices if d.type == backend]
            if gpus:
                for d in cprefs.devices:
                    d.use = d.type == backend
                print(f"Cycles GPU enabled: {backend} -> {[d.name for d in gpus]}")
                return backend
        except Exception as exc:
            print(f"Backend {backend} check failed: {exc}")
            continue
    return None


def make_3d_arc_ring(name, major_r, tube_r, arc_frac=0.984, mat=None):
    """Build a crisp partial 3D torus arc representing 98.4% velocity gauge."""
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 24
    curve_data.bevel_depth = tube_r
    curve_data.bevel_resolution = 6
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("POLY")
    steps = 64
    spline.points.add(steps)
    for i in range(steps + 1):
        # Start at 12 o'clock and sweep clockwise
        ang = math.pi * 0.5 - (2 * math.pi * arc_frac) * (i / steps)
        spline.points[i].co = (major_r * math.cos(ang), 0.0, major_r * math.sin(ang), 1.0)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def make_rounded_card_widget(name, w, h, img_path, rim_color, depth=0.036):
    rig = make_parent_empty(name + "_Rig")
    mat_body = make_principled_mat(
        name + "_Titanium",
        base_color=(0.08, 0.11, 0.18, 1.0),
        metallic=0.88,
        roughness=0.22,
        coat=0.35,
        emission_color=rim_color,
        emission_strength=0.14,
    )
    body = create_rounded_slab(name + "_Body", w, h, depth, radius=0.065, segments=6, mat=mat_body)
    attach(body, rig, (0, depth / 2.0, 0))

    mat_face, bsdf_face = make_screen_mat(name + "_FaceMat", img_path, emission_strength=1.22, roughness=0.16)
    face = create_screen_plane(name + "_Face", w - 0.015, h - 0.015, mat_face)
    attach(face, rig, (0, -0.0025, 0))
    return rig, bsdf_face


def main():
    args = parse_args()
    timings = load_json(os.path.join(ROOT_DIR, "audio_timings.json"))
    layout = load_json(os.path.join(ASSETS_DIR, "ui_layout.json"))
    fps = args.fps
    duration = timings["duration"]
    total_frames = int(round(duration * fps))

    def F(sec):
        return max(1, min(total_frames, int(round(sec * fps)) + 1))

    ev = timings["events"]
    print(f"Building 30s PulseFlow Director's Cut: {total_frames} frames @ {fps}fps | res={args.res} | engine={args.engine}")

    # Fresh empty scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Resolution
    res_map = {"720p": (1280, 720), "1080p": (1920, 1080), "4k": (3840, 2160)}
    rx, ry = res_map[args.res]
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Engine auto-detection (Cycles GPU on Colab, EEVEE on CPU)
    chosen = args.engine
    gpu_backend = None
    if chosen in ("auto", "cycles"):
        gpu_backend = detect_cycles_gpu()
    if chosen == "auto":
        chosen = "cycles" if gpu_backend else "eevee"
        print(f"Auto-selected engine: {chosen} (backend={gpu_backend})")

    if chosen == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.device = "GPU" if gpu_backend else "CPU"
        scene.cycles.samples = args.samples or (32 if args.res != "4k" else 24)
        scene.cycles.use_denoising = True
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            scene.cycles.use_denoising = False
        if hasattr(scene.cycles, "denoising_use_gpu"):
            scene.cycles.denoising_use_gpu = False
        if hasattr(scene.cycles, "denoising_input_passes"):
            scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.025
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 3
        scene.cycles.use_persistent_data = True
        print(f"Cycles config: device={scene.cycles.device}, samples={scene.cycles.samples}, denoiser={scene.cycles.denoiser}")
    else:
        eng_items = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
        scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in eng_items else "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = args.samples or 4
        if hasattr(scene.eevee, "use_bloom"):
            scene.eevee.use_bloom = True
            scene.eevee.bloom_threshold = 0.85
            scene.eevee.bloom_intensity = 0.09
            scene.eevee.bloom_radius = 6.5
        if hasattr(scene.eevee, "use_ssr"):
            scene.eevee.use_ssr = False
        if hasattr(scene.eevee, "use_soft_shadows"):
            scene.eevee.use_soft_shadows = False

    # Color management
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.1

    # World — deep obsidian midnight studio
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.008, 0.012, 0.026, 1.0)
    bg.inputs["Strength"].default_value = 1.0

    # Studio deep obsidian infinity backdrop (seamless velvet ambient glow pools, zero horizon seam!)
    backdrop_mat, _ = make_screen_mat(
        "StudioBackdropMat",
        os.path.join(ASSETS_DIR, "studio_backdrop.png"),
        emission_strength=1.05,
        roughness=0.95,
    )
    backdrop = create_screen_plane("StudioBackdrop", 26.0, 14.6, backdrop_mat, y_offset=6.2)
    backdrop.location = (0.0, 6.2, -0.15)

    # ==================== ACT 1: CHAOS SPREADSHEETS ====================
    chaos_root = make_parent_empty("ChaosRoot")
    chaos_specs = [
        ("ui_chaos_1.png", (-1.18, -0.35, 0.56), (5, 10, -6), (-4.6, -1.6, 2.5)),
        ("ui_chaos_2.png", (1.22, -0.25, 0.62), (-4, -12, 7), (4.8, -1.4, 2.6)),
        ("ui_chaos_3.png", (-1.02, -0.72, -0.58), (-6, 7, 5), (-4.2, -1.8, -2.5)),
        ("ui_chaos_4.png", (1.08, -0.58, -0.52), (4, -8, -5), (4.4, -1.6, -2.3)),
    ]
    for i, (fname, pos, rot_d, exit_pos) in enumerate(chaos_specs):
        rig = make_parent_empty(f"ChaosSheet_{i}")
        attach(rig, chaos_root)
        mat_sh, _ = make_screen_mat(f"ChaosMat_{i}", os.path.join(ASSETS_DIR, fname), emission_strength=1.05, roughness=0.22)
        body = create_rounded_slab(
            f"ChaosBody_{i}", 1.88, 1.20, 0.025, radius=0.045, segments=5,
            mat=make_principled_mat(f"ChaosRim_{i}", (0.25, 0.08, 0.10, 1.0), metallic=0.6, roughness=0.3, emission_color=(0.95, 0.25, 0.25, 1.0), emission_strength=0.22),
        )
        attach(body, rig, (0, 0.015, 0))
        face = create_screen_plane(f"ChaosFace_{i}", 1.84, 1.16, mat_sh)
        attach(face, rig, (0, -0.002, 0))

        # Drifting chaotic bobbing then sharp sweep out
        r0 = tuple(math.radians(a) for a in rot_d)
        rig.location = pos
        rig.rotation_euler = r0
        rig.scale = (1.0, 1.0, 1.0)
        rig.keyframe_insert("location", frame=1)
        rig.keyframe_insert("rotation_euler", frame=1)
        rig.keyframe_insert("scale", frame=1)

        mid_f = F(ev["chaos_end"] * 0.5)
        rig.location = (pos[0] + (0.09 if i % 2 == 0 else -0.09), pos[1] - 0.18, pos[2] + (0.12 if i % 2 == 0 else -0.08))
        rig.rotation_euler = (r0[0] + math.radians(4), r0[1] - math.radians(6), r0[2] + math.radians(4))
        rig.keyframe_insert("location", frame=mid_f)
        rig.keyframe_insert("rotation_euler", frame=mid_f)

        rig.location = (pos[0] + (0.04 if i % 2 == 0 else -0.04), pos[1] - 0.30, pos[2] + 0.05)
        rig.scale = (1.0, 1.0, 1.0)
        rig.keyframe_insert("location", frame=F(ev["chaos_end"] - 0.1))
        rig.keyframe_insert("scale", frame=F(ev["chaos_end"] - 0.1))

        # Fly outward into dark fog cleanly!
        rig.location = exit_pos
        rig.rotation_euler = (r0[0] + math.radians(35), r0[1] + math.radians(45), r0[2] - math.radians(22))
        rig.scale = (0.05, 0.05, 0.05)
        rig.keyframe_insert("location", frame=F(ev["hero_reveal"] + 0.12))
        rig.keyframe_insert("rotation_euler", frame=F(ev["hero_reveal"] + 0.12))
        rig.keyframe_insert("scale", frame=F(ev["hero_reveal"] + 0.12))
        rig.scale = (0.0, 0.0, 0.0)
        rig.keyframe_insert("scale", frame=F(ev["hero_reveal"] + 0.20))
        set_smooth_bezier(rig)

    # ==================== ACT 2 & 3: HERO PRECISION DISPLAY ====================
    W, H = 3.84, 2.40
    display_rig = make_parent_empty("DisplayRig")

    titanium_mat = make_principled_mat("TitaniumChassis", (0.14, 0.17, 0.22, 1.0), metallic=0.94, roughness=0.20, coat=0.45)
    chassis = create_rounded_slab("DisplayChassis", W + 0.16, H + 0.16, 0.085, radius=0.095, segments=8, mat=titanium_mat)
    attach(chassis, display_rig, (0, 0.046, 0))

    # Ultra-slim anodized edge accent strip (subtle cyan rim)
    edge_mat = make_principled_mat("DisplayEdgeRim", (0.18, 0.24, 0.34, 1.0), metallic=0.85, roughness=0.22, emission_color=(0.22, 0.72, 0.98, 1.0), emission_strength=0.35)
    edge_rim = create_rounded_slab("DisplayEdge", W + 0.12, H + 0.12, 0.02, radius=0.082, segments=6, mat=edge_mat)
    attach(edge_rim, display_rig, (0, 0.008, 0))

    # Main dual-texture screen (smooth transition from before -> synced!)
    screen_mat, screen_mix, screen_bsdf = make_dual_screen_mat(
        "MainScreenDual",
        os.path.join(ASSETS_DIR, "ui_dashboard_before.png"),
        os.path.join(ASSETS_DIR, "ui_dashboard_synced.png"),
        roughness=0.14,
    )
    screen = create_screen_plane("MainScreen", W, H, screen_mat)
    attach(screen, display_rig, (0, -0.003, 0))

    # Animate UI screen swap cleanly AFTER click compression hits!
    mix_fac = screen_mix.inputs["Factor"]
    mix_fac.default_value = 0.0
    mix_fac.keyframe_insert("default_value", frame=F(ev["click_sync"] + 0.04))
    mix_fac.default_value = 1.0
    mix_fac.keyframe_insert("default_value", frame=F(ev["click_sync"] + 0.34))

    # Dim main screen slightly when 3D cards pop out, then re-brighten for Desktop+Mobile Ecosystem shot!
    em_in = screen_bsdf.inputs["Emission Strength"]
    em_in.default_value = 1.15
    em_in.keyframe_insert("default_value", frame=F(ev["cards_pop"] - 0.1))
    em_in.default_value = 0.58
    em_in.keyframe_insert("default_value", frame=F(ev["cards_pop"] + 0.75))
    em_in.default_value = 0.58
    em_in.keyframe_insert("default_value", frame=F(ev["phone_enter"] - 0.4))
    em_in.default_value = 1.12
    em_in.keyframe_insert("default_value", frame=F(ev["phone_enter"] + 0.85))
    em_in.default_value = 1.08
    em_in.keyframe_insert("default_value", frame=F(ev["outro_start"] - 0.5))
    em_in.default_value = 0.0
    em_in.keyframe_insert("default_value", frame=F(ev["outro_start"] + 0.55))
    set_shader_node_bezier(screen_mat.node_tree)

    # Convert layout (u, v) in [0..1] (top-left origin) -> exact local (x, z) on DisplayRig
    def uv_to_xz(u, v):
        return ((u - 0.5) * W, (0.5 - v) * H)

    kpi1_xz = uv_to_xz(*layout["kpi1"])
    kpi2_xz = uv_to_xz(*layout["kpi2"])
    kpi3_xz = uv_to_xz(*layout["kpi3"])
    sync_xz = uv_to_xz(*layout["sync_btn"])

    # DisplayRig Apple-style floating choreography
    display_rig.location = (0.0, 1.4, -0.55)
    display_rig.rotation_euler = (math.radians(22), math.radians(-26), math.radians(8))
    display_rig.scale = (0.001, 0.001, 0.001)
    display_rig.keyframe_insert("location", frame=1)
    display_rig.keyframe_insert("rotation_euler", frame=1)
    display_rig.keyframe_insert("scale", frame=1)
    display_rig.keyframe_insert("scale", frame=F(ev["chaos_end"] - 0.05))

    # Hero Reveal emergence
    display_rig.scale = (1.0, 1.0, 1.0)
    display_rig.location = (0.0, 0.0, 0.0)
    display_rig.rotation_euler = (math.radians(-4), math.radians(10), math.radians(0))
    display_rig.keyframe_insert("location", frame=F(ev["hero_reveal"] + 1.4))
    display_rig.keyframe_insert("rotation_euler", frame=F(ev["hero_reveal"] + 1.4))
    display_rig.keyframe_insert("scale", frame=F(ev["hero_reveal"] + 0.85))

    # Gentle settle straight-ish for mouse tour
    display_rig.rotation_euler = (math.radians(-2), math.radians(-4), math.radians(0))
    display_rig.keyframe_insert("rotation_euler", frame=F(ev["cursor_enter"]))

    display_rig.rotation_euler = (math.radians(-3), math.radians(3), math.radians(0))
    display_rig.keyframe_insert("rotation_euler", frame=F(ev["click_sync"]))

    # Recede gently when floating 3D widgets emerge
    display_rig.location = (0.0, 0.55, 0.02)
    display_rig.rotation_euler = (math.radians(-3), math.radians(-4), math.radians(0))
    display_rig.keyframe_insert("location", frame=F(ev["cards_pop"] + 1.0))
    display_rig.keyframe_insert("rotation_euler", frame=F(ev["cards_pop"] + 1.0))

    # Slide gracefully left when Companion Smartphone glides in!
    display_rig.location = (-0.62, 0.65, 0.04)
    display_rig.rotation_euler = (math.radians(-2), math.radians(11), math.radians(0))
    display_rig.keyframe_insert("location", frame=F(ev["phone_enter"] + 1.2))
    display_rig.keyframe_insert("rotation_euler", frame=F(ev["phone_enter"] + 1.2))

    # Drift smoothly away into darkness for Outro End Card
    display_rig.location = (-0.95, 2.2, 0.25)
    display_rig.scale = (0.25, 0.25, 0.25)
    display_rig.keyframe_insert("location", frame=F(ev["outro_start"] + 0.65))
    display_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 0.65))
    display_rig.scale = (0.0, 0.0, 0.0)
    display_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 0.85))
    set_smooth_bezier(display_rig)

    # ==================== SCULPTED 3D MOUSE CURSOR ====================
    cur_mesh = bpy.data.meshes.new("CursorMesh")
    cursor_obj = bpy.data.objects.new("MouseCursor", cur_mesh)
    bpy.context.collection.objects.link(cursor_obj)
    # macOS sleek arrow pointer (tip right at origin!)
    verts = [
        (0.000, 0.00, 0.000),
        (0.000, 0.00, -0.215),
        (0.056, 0.00, -0.162),
        (0.105, 0.00, -0.248),
        (0.145, 0.00, -0.226),
        (0.095, 0.00, -0.142),
        (0.164, 0.00, -0.132),
    ]
    cur_mesh.from_pydata(verts, [], [(0, 1, 2, 5, 6), (2, 3, 4, 5)])
    cur_mesh.update()
    cursor_obj.data.materials.append(
        make_principled_mat("CursorWhite", (0.98, 0.99, 1.0, 1.0), metallic=0.05, roughness=0.14, emission_color=(0.95, 0.98, 1.0, 1.0), emission_strength=0.95)
    )
    cursor_obj.data.materials.append(
        make_principled_mat("CursorBorder", (0.04, 0.06, 0.12, 1.0), metallic=0.2, roughness=0.35)
    )
    sol_cur = cursor_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol_cur.thickness = 0.024
    sol_cur.offset = 1.0
    sol_cur.material_offset = 1
    sol_cur.material_offset_rim = 1
    bev_cur = cursor_obj.modifiers.new("Bevel", "BEVEL")
    bev_cur.width = 0.004
    bev_cur.segments = 2
    attach(cursor_obj, display_rig)

    # Pixel-accurate smooth curved mouse glide choreography!
    cursor_obj.location = (2.15, -0.09, -1.25)
    cursor_obj.scale = (0.001, 0.001, 0.001)
    cursor_obj.keyframe_insert("location", frame=1)
    cursor_obj.keyframe_insert("scale", frame=1)
    cursor_obj.keyframe_insert("location", frame=F(ev["cursor_enter"] - 0.15))
    cursor_obj.keyframe_insert("scale", frame=F(ev["cursor_enter"] - 0.15))

    # Enter -> hover KPI 1
    cursor_obj.location = (kpi1_xz[0], -0.08, kpi1_xz[1])
    cursor_obj.scale = (1.0, 1.0, 1.0)
    cursor_obj.keyframe_insert("location", frame=F(ev["hover_kpi1"]))
    cursor_obj.keyframe_insert("scale", frame=F(ev["hover_kpi1"] - 0.5))

    # Smooth arc -> KPI 2
    cursor_obj.location = (kpi2_xz[0], -0.08, kpi2_xz[1])
    cursor_obj.keyframe_insert("location", frame=F(ev["hover_kpi2"]))

    # Quick graze KPI 3 -> glide down to One-Click Sync button!
    cursor_obj.location = (kpi3_xz[0], -0.08, kpi3_xz[1] - 0.05)
    cursor_obj.keyframe_insert("location", frame=F(ev["hover_kpi2"] + 0.65))

    cursor_obj.location = (sync_xz[0], -0.075, sync_xz[1])
    cursor_obj.scale = (1.02, 1.02, 1.02)
    cursor_obj.keyframe_insert("location", frame=F(ev["click_sync"] - 0.22))
    cursor_obj.keyframe_insert("scale", frame=F(ev["click_sync"] - 0.12))

    # Tactile click compression!
    cursor_obj.location = (sync_xz[0], -0.025, sync_xz[1])
    cursor_obj.scale = (0.82, 0.82, 0.82)
    cursor_obj.keyframe_insert("location", frame=F(ev["click_sync"]))
    cursor_obj.keyframe_insert("scale", frame=F(ev["click_sync"]))

    # Spring rebound
    cursor_obj.location = (sync_xz[0], -0.08, sync_xz[1])
    cursor_obj.scale = (1.0, 1.0, 1.0)
    cursor_obj.keyframe_insert("location", frame=F(ev["click_sync"] + 0.22))
    cursor_obj.keyframe_insert("scale", frame=F(ev["click_sync"] + 0.22))

    # Graceful exit off-screen right
    cursor_obj.location = (2.35, -0.18, -1.35)
    cursor_obj.scale = (0.001, 0.001, 0.001)
    cursor_obj.keyframe_insert("location", frame=F(ev["click_sync"] + 1.35))
    cursor_obj.keyframe_insert("scale", frame=F(ev["click_sync"] + 1.35))
    set_smooth_bezier(cursor_obj)

    # Double Concentric Haptic Ripple Rings at exact sync button center!
    for r_idx, (col, delay_s, max_s) in enumerate([
        ((0.22, 0.78, 1.0, 1.0), 0.0, 4.0),
        ((0.20, 0.90, 0.62, 1.0), 0.14, 5.4),
    ]):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.14, minor_radius=0.009,
            location=(0, 0, 0), rotation=(math.radians(90), 0, 0),
        )
        ring = bpy.context.active_object
        ring.name = f"ClickRipple_{r_idx}"
        ring.data.materials.append(make_principled_mat(f"RippleMat_{r_idx}", col, emission_color=col, emission_strength=4.2))
        attach(ring, display_rig, (sync_xz[0], -0.028 - r_idx * 0.006, sync_xz[1]))
        ring.scale = (0.001, 0.001, 0.001)
        ring.keyframe_insert("scale", frame=1)
        ring.keyframe_insert("scale", frame=F(ev["click_sync"] + delay_s - 0.02))
        ring.scale = (max_s, max_s, max_s)
        ring.keyframe_insert("scale", frame=F(ev["click_sync"] + delay_s + 0.62))
        ring.scale = (0.0, 0.0, 0.0)
        ring.keyframe_insert("scale", frame=F(ev["click_sync"] + delay_s + 0.70))
        set_smooth_bezier(ring)

    # ==================== ACT 4: 3 FLOATING 3D GLASS WIDGETS ====================
    cw, ch = 1.56, 0.936
    card_rev, _ = make_rounded_card_widget(
        "CardRevenue", cw, ch, os.path.join(ASSETS_DIR, "ui_card_revenue.png"), (0.22, 0.74, 0.97, 1.0)
    )
    card_team, _ = make_rounded_card_widget(
        "CardTeam", cw, ch, os.path.join(ASSETS_DIR, "ui_card_team.png"), (0.66, 0.33, 0.97, 1.0)
    )
    card_runway, _ = make_rounded_card_widget(
        "CardRunway", cw, ch, os.path.join(ASSETS_DIR, "ui_card_runway.png"), (0.20, 0.83, 0.60, 1.0)
    )

    # Real 3D Extruded Rising Bars directly on CardRevenue face (Jul -> Dec)!
    bar_heights = [0.06, 0.095, 0.12, 0.165, 0.215, 0.275]
    bar_colors = [
        (0.18, 0.54, 0.92, 1.0),
        (0.20, 0.62, 0.96, 1.0),
        (0.22, 0.72, 0.98, 1.0),
        (0.32, 0.64, 0.98, 1.0),
        (0.48, 0.45, 0.98, 1.0),
        (0.20, 0.85, 0.64, 1.0),
    ]
    base_z = -0.325
    for i, (bh, bc) in enumerate(zip(bar_heights, bar_colors)):
        bx = -0.56 + i * 0.224
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        bar = bpy.context.active_object
        bar.name = f"RevBar3D_{i}"
        # Keep pivot at bottom face in local Z by translating mesh vertices up 0.5
        for v in bar.data.vertices:
            v.co.z += 0.5
        bar.data.materials.append(make_principled_mat(f"BarMat_{i}", bc, metallic=0.35, roughness=0.18, emission_color=bc, emission_strength=0.92))
        attach(bar, card_rev, (bx, -0.028, base_z))
        # Grow upward in staggered wave!
        bar.scale = (0.115, 0.042, 0.001)
        bar.keyframe_insert("scale", frame=1)
        bar.keyframe_insert("scale", frame=F(ev["cards_pop"] + 0.35 + i * 0.09))
        bar.scale = (0.115, 0.042, bh)
        bar.keyframe_insert("scale", frame=F(ev["cards_pop"] + 0.95 + i * 0.09))
        set_smooth_bezier(bar, overshoots=True)

    # Real 3D Glowing Torus Progress Arc right on CardTeam right track!
    arc_mat = make_principled_mat("TeamArcMat", (0.64, 0.25, 1.0, 1.0), metallic=0.3, roughness=0.16, emission_color=(0.64, 0.25, 1.0, 1.0), emission_strength=1.15)
    arc_obj = make_3d_arc_ring("VelocityArc3D", major_r=0.238, tube_r=0.024, arc_frac=0.984, mat=arc_mat)
    attach(arc_obj, card_team, (0.402, -0.025, 0.0))
    arc_obj.scale = (0.001, 0.001, 0.001)
    arc_obj.keyframe_insert("scale", frame=1)
    arc_obj.keyframe_insert("scale", frame=F(ev["cards_pop"] + 0.5))
    arc_obj.scale = (1.0, 1.0, 1.0)
    arc_obj.keyframe_insert("scale", frame=F(ev["cards_pop"] + 1.15))
    set_smooth_bezier(arc_obj, overshoots=True)

    # Balanced triangular layout for the 3 floating widgets (ZERO overlap!)
    widget_layout = [
        (card_rev, ev["cards_pop"], (-1.42, -0.45, 0.50), (-3.8, 0.6, 1.4), (math.radians(-4), math.radians(-10), math.radians(0))),
        (card_team, ev["cards_pop"] + 0.26, (1.40, -0.42, 0.50), (3.8, 0.6, 1.4), (math.radians(-4), math.radians(9), math.radians(0))),
        (card_runway, ev["cards_pop"] + 0.52, (0.0, -0.56, -0.60), (0.0, 0.6, -2.5), (math.radians(-6), math.radians(-3), math.radians(0))),
    ]
    for rig, t0, p_show, p_exit, rot_rad in widget_layout:
        rig.location = (p_show[0] * 0.35, 0.35, p_show[2] * 0.35)
        rig.rotation_euler = rot_rad
        rig.scale = (0.001, 0.001, 0.001)
        rig.keyframe_insert("location", frame=1)
        rig.keyframe_insert("rotation_euler", frame=1)
        rig.keyframe_insert("scale", frame=1)
        rig.keyframe_insert("scale", frame=F(t0 - 0.05))

        # Pop out with crisp Apple spring overshoot!
        rig.location = p_show
        rig.scale = (1.03, 1.03, 1.03)
        rig.keyframe_insert("location", frame=F(t0 + 0.65))
        rig.keyframe_insert("scale", frame=F(t0 + 0.65))

        rig.scale = (1.0, 1.0, 1.0)
        rig.location = (p_show[0], p_show[1], p_show[2] + 0.04)
        rig.keyframe_insert("location", frame=F(t0 + 1.05))
        rig.keyframe_insert("scale", frame=F(t0 + 1.05))

        # Hold cleanly until phone_enter, then sweep gracefully away for uncluttered Ecosystem Hero Shot!
        rig.location = (p_show[0], p_show[1] - 0.05, p_show[2] + 0.06)
        rig.scale = (1.0, 1.0, 1.0)
        rig.keyframe_insert("location", frame=F(ev["phone_enter"] - 0.35))
        rig.keyframe_insert("scale", frame=F(ev["phone_enter"] - 0.35))

        rig.location = p_exit
        rig.scale = (0.001, 0.001, 0.001)
        rig.keyframe_insert("location", frame=F(ev["phone_enter"] + 0.55))
        rig.keyframe_insert("scale", frame=F(ev["phone_enter"] + 0.55))
        rig.scale = (0.0, 0.0, 0.0)
        rig.keyframe_insert("scale", frame=F(ev["phone_enter"] + 0.68))
        set_smooth_bezier(rig)

    # ==================== ACT 4b: COMPANION TITANIUM SMARTPHONE ====================
    phone_rig = make_parent_empty("PhoneRig")
    pw, ph, pd = 0.88, 1.90, 0.064
    phone_titanium = make_principled_mat("PhoneTitanium", (0.19, 0.21, 0.26, 1.0), metallic=0.96, roughness=0.18, coat=0.55)
    phone_body = create_rounded_slab("PhoneBody", pw + 0.046, ph + 0.046, pd, radius=0.125, segments=10, mat=phone_titanium)
    attach(phone_body, phone_rig, (0, pd / 2.0, 0))
    phone_screen_mat, _ = make_screen_mat("PhoneScreenMat", os.path.join(ASSETS_DIR, "ui_mobile_app.png"), emission_strength=1.12, roughness=0.10)
    phone_screen = create_screen_plane("PhoneScreen", pw, ph, phone_screen_mat)
    attach(phone_screen, phone_rig, (0, -0.0025, 0))

    phone_rig.location = (3.4, -0.65, -0.45)
    phone_rig.rotation_euler = (math.radians(8), math.radians(-38), math.radians(-10))
    phone_rig.scale = (0.001, 0.001, 0.001)
    phone_rig.keyframe_insert("location", frame=1)
    phone_rig.keyframe_insert("rotation_euler", frame=1)
    phone_rig.keyframe_insert("scale", frame=1)
    phone_rig.keyframe_insert("scale", frame=F(ev["phone_enter"] - 0.15))

    phone_rig.scale = (1.0, 1.0, 1.0)
    phone_rig.location = (1.76, -0.58, -0.04)
    phone_rig.rotation_euler = (math.radians(-3), math.radians(-14), math.radians(0))
    phone_rig.keyframe_insert("location", frame=F(ev["phone_enter"] + 1.15))
    phone_rig.keyframe_insert("rotation_euler", frame=F(ev["phone_enter"] + 1.15))
    phone_rig.keyframe_insert("scale", frame=F(ev["phone_enter"] + 0.45))

    phone_rig.location = (1.72, -0.62, 0.04)
    phone_rig.rotation_euler = (math.radians(-2), math.radians(-8), math.radians(0))
    phone_rig.keyframe_insert("location", frame=F(ev["outro_start"] - 0.35))
    phone_rig.keyframe_insert("rotation_euler", frame=F(ev["outro_start"] - 0.35))

    phone_rig.location = (3.2, 1.6, 0.25)
    phone_rig.scale = (0.001, 0.001, 0.001)
    phone_rig.keyframe_insert("location", frame=F(ev["outro_start"] + 0.65))
    phone_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 0.65))
    phone_rig.scale = (0.0, 0.0, 0.0)
    phone_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 0.80))
    set_smooth_bezier(phone_rig)

    # ==================== ACT 5: 3D LOGO SCULPTURE + END CARD ====================
    outro_rig = make_parent_empty("OutroRig")
    logo_group = make_parent_empty("LogoSculpture")
    attach(logo_group, outro_rig, (0, 0, 0.56))

    cyan_em = make_principled_mat("LogoCyan", (0.12, 0.62, 1.0, 1.0), metallic=0.85, roughness=0.14, emission_color=(0.10, 0.64, 1.0, 1.0), emission_strength=1.18)
    violet_em = make_principled_mat("LogoViolet", (0.58, 0.20, 1.0, 1.0), metallic=0.85, roughness=0.14, emission_color=(0.60, 0.22, 1.0, 1.0), emission_strength=1.18)
    core_em = make_principled_mat("LogoCore", (0.98, 0.99, 1.0, 1.0), metallic=0.2, roughness=0.08, emission_color=(0.95, 0.98, 1.0, 1.0), emission_strength=1.85)

    ring_a = make_3d_arc_ring("LogoArcA", major_r=0.38, tube_r=0.055, arc_frac=0.68, mat=cyan_em)
    attach(ring_a, logo_group, (-0.06, -0.02, 0.02), (math.radians(16), math.radians(-18), math.radians(20)))
    ring_b = make_3d_arc_ring("LogoArcB", major_r=0.38, tube_r=0.055, arc_frac=0.68, mat=violet_em)
    attach(ring_b, logo_group, (0.06, 0.02, -0.02), (math.radians(-16), math.radians(18), math.radians(200)))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.095, location=(0, 0, 0))
    core_orb = bpy.context.active_object
    core_orb.name = "LogoCoreOrb"
    core_orb.data.materials.append(core_em)
    attach(core_orb, logo_group, (0, 0, 0))

    # Crisp transparent InterDisplay endcard plane
    endcard_mat, _ = make_screen_mat("EndCardMat", os.path.join(ASSETS_DIR, "ui_endcard.png"), emission_strength=1.22, roughness=0.4, use_alpha=True)
    endcard_plane = create_screen_plane("EndCardText", 4.95, 2.78, endcard_mat)
    attach(endcard_plane, outro_rig, (0, 0.0, -0.18))

    outro_rig.location = (0, 0.65, -0.12)
    outro_rig.scale = (0.001, 0.001, 0.001)
    outro_rig.keyframe_insert("location", frame=1)
    outro_rig.keyframe_insert("scale", frame=1)
    outro_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 0.15))

    outro_rig.location = (0, -0.25, 0.0)
    outro_rig.scale = (1.0, 1.0, 1.0)
    outro_rig.keyframe_insert("location", frame=F(ev["outro_start"] + 1.05))
    outro_rig.keyframe_insert("scale", frame=F(ev["outro_start"] + 1.05))

    outro_rig.location = (0, -0.35, 0.04)
    outro_rig.keyframe_insert("location", frame=total_frames)
    set_smooth_bezier(outro_rig)

    # Logo gently spins smoothly into place & holds serene symmetry!
    logo_group.rotation_euler = (math.radians(24), math.radians(-110), math.radians(-30))
    logo_group.keyframe_insert("rotation_euler", frame=F(ev["outro_start"] + 0.15))
    logo_group.rotation_euler = (math.radians(0), math.radians(0), math.radians(0))
    logo_group.keyframe_insert("rotation_euler", frame=F(ev["outro_start"] + 1.75))
    logo_group.rotation_euler = (math.radians(4), math.radians(14), math.radians(0))
    logo_group.keyframe_insert("rotation_euler", frame=total_frames)
    set_smooth_bezier(logo_group)

    # ==================== STUDIO LIGHTING RIG ====================
    key = add_area_light("KeyLight", (-3.8, -4.6, 3.6), (56, 0, -34), energy=220, size=3.8, color=(0.94, 0.97, 1.0))
    # Liquid specular light sweep across titanium bezel during Hero Reveal!
    key.location = (-4.5, -4.2, 3.8)
    key.keyframe_insert("location", frame=F(ev["hero_reveal"]))
    key.location = (3.8, -4.2, 3.6)
    key.keyframe_insert("location", frame=F(ev["hero_reveal"] + 3.6))
    key.location = (-1.6, -4.6, 3.5)
    key.keyframe_insert("location", frame=total_frames)
    set_smooth_bezier(key)

    add_area_light("CyanRim", (-4.8, 1.4, 1.8), (74, 0, -108), energy=280, size=2.8, color=(0.20, 0.76, 1.0))
    add_area_light("VioletRim", (4.8, 1.5, 1.5), (74, 0, 108), energy=260, size=2.8, color=(0.66, 0.30, 1.0))
    add_area_light("TopFill", (0.0, -1.8, 5.0), (14, 0, 0), energy=110, size=4.6, color=(0.92, 0.96, 1.0))
    # Warm red-tint chaos key during Act 1, fades cleanly at Hero Reveal
    chaos_red = add_area_light("ChaosRedRim", (0.0, -3.2, 1.8), (68, 0, 0), energy=240, size=3.2, color=(1.0, 0.22, 0.25))
    chaos_red.data.energy = 260
    chaos_red.data.keyframe_insert("energy", frame=1)
    chaos_red.data.keyframe_insert("energy", frame=F(ev["chaos_end"] - 0.1))
    chaos_red.data.energy = 0.0
    chaos_red.data.keyframe_insert("energy", frame=F(ev["hero_reveal"] + 0.5))

    # ==================== CINEMATIC CAMERA + MOUSE-FOLLOW RIG ====================
    cam_target = make_parent_empty("CameraTarget")
    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = 40
    cam_data.dof.use_dof = (chosen == "cycles")
    cam_data.dof.focus_object = cam_target
    cam_data.dof.aperture_fstop = 4.0
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    track = cam_obj.constraints.new("TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam_keys = [
        # (time_sec, cam_loc, target_loc)
        (0.0, (-0.35, -6.25, 0.25), (0.0, -0.35, 0.04)),                                  # Act 1 Chaos wide
        (ev["chaos_end"] - 0.1, (0.35, -5.65, -0.05), (0.0, -0.45, 0.0)),                 # Chaos subtle push
        (ev["hero_reveal"] + 0.6, (-1.85, -3.75, 0.50), (-0.45, 0.0, 0.16)),              # Act 2 Macro reveal sweep
        (ev["hero_reveal"] + 2.5, (-0.42, -5.95, 0.34), (0.0, 0.0, 0.0)),                 # Full hero framing
        (ev["cursor_enter"], (0.05, -5.75, 0.25), (0.0, 0.0, 0.02)),                      # Ready for tour
        (ev["hover_kpi1"], (-0.48, -4.55, 0.65), (kpi1_xz[0], 0.0, kpi1_xz[1])),          # Follow cursor -> KPI 1
        (ev["hover_kpi2"], (0.48, -4.55, 0.62), (kpi2_xz[0], 0.0, kpi2_xz[1])),           # Follow cursor -> KPI 2
        (ev["click_sync"], (1.28, -4.15, -0.68), (sync_xz[0] - 0.12, 0.0, sync_xz[1] + 0.06)),  # Zoom -> One-Click Sync!
        (ev["cards_pop"] + 1.0, (0.28, -6.25, 0.36), (0.0, -0.22, 0.04)),                 # Act 4a Pull back for 3 widgets
        (ev["phone_enter"] - 0.2, (-0.36, -6.15, 0.30), (0.0, -0.20, 0.04)),              # Subtle orbit across 3D bars
        (ev["phone_enter"] + 1.35, (0.35, -6.35, 0.22), (0.08, -0.10, 0.02)),             # Act 4b Clean Display + Mobile Ecosystem!
        (ev["outro_start"] - 0.25, (-0.28, -6.45, 0.20), (0.14, -0.10, 0.0)),             # Pre-outro sweep
        (ev["outro_start"] + 1.25, (0.0, -5.45, 0.12), (0.0, -0.25, 0.05)),               # Act 5 Centered Apple End Card
        (duration, (0.0, -5.15, 0.12), (0.0, -0.25, 0.05)),                               # Gentle finale push-in
    ]
    for t_s, c_loc, t_loc in cam_keys:
        fr = F(t_s)
        cam_obj.location = c_loc
        cam_target.location = t_loc
        cam_obj.keyframe_insert("location", frame=fr)
        cam_target.keyframe_insert("location", frame=fr)
    set_smooth_bezier(cam_obj)
    set_smooth_bezier(cam_target)

    # Save reproducible .blend file
    blend_path = os.path.join(ROOT_DIR, "pulseflow_scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved {blend_path}")

    # Render
    if args.test_frames:
        for tok in args.test_frames.split(","):
            fnum = int(tok.strip())
            scene.frame_set(fnum)
            scene.render.filepath = os.path.join(args.out_dir, f"test_{fnum:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = os.path.join(args.out_dir, "frame_####.png")
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
