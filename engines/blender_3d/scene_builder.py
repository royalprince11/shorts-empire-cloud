"""
V27.1 Headless Blender 5.3.1 High-Craft 3D Studio Builder (Zero Blocky Cubes, Zero Text Overlap)
Templates:
  1. 3d_nasa_globe     -> 4K NASA Blue Marble + Bump Relief Earth + Glowing 3D Corridor Arc
  2. 3d_silicon_chip   -> High-Detail 3D AI Processor/GPU Die on Glowing Gold-Trace PCB (Tech/AI)
  3. 3d_glass_monolith -> Sleek Obsidian & Gold Sculpted Studio Pillars with Real Reflections (Finance/General)
"""
import json
import math
import os
import sys
import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender -b --python scene_builder.py -- <spec.json> <frames_dir>")
    idx = argv.index("--")
    return argv[idx + 1], argv[idx + 2]


def make_mat(name, color, metallic=0.25, roughness=0.25, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    if hasattr(mat, "use_nodes"):
        try:
            mat.use_nodes = True
        except Exception:
            pass
    nt = getattr(mat, "node_tree", None)
    bsdf = nt.nodes.get("Principled BSDF") if nt else None
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = float(metallic)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = float(roughness)
        if emission is not None and emission_strength > 0:
            ek = "Emission Color" if "Emission Color" in bsdf.inputs else ("Emission" if "Emission" in bsdf.inputs else None)
            if ek:
                bsdf.inputs[ek].default_value = (*emission, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    return mat


def setup_studio(frames_dir, width=540, height=960, num_frames=54, fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    avail = [it.identifier for it in scene.render.bl_rna.properties["engine"].enum_items]
    chosen = next((c for c in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES") if c in avail), avail[0])
    scene.render.engine = chosen

    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 10
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = False
    if chosen == "CYCLES" and hasattr(scene, "cycles"):
        scene.cycles.samples = 10
        if hasattr(scene.cycles, "use_denoising"):
            scene.cycles.use_denoising = True

    scene.frame_start = 1
    scene.frame_end = num_frames
    scene.render.fps = fps
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 94
    scene.render.filepath = os.path.join(frames_dir, "frame_")

    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if hasattr(world, "use_nodes"):
        try:
            world.use_nodes = True
        except Exception:
            pass
    if getattr(world, "node_tree", None):
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.014, 0.024, 0.052, 1.0)
            bg.inputs[1].default_value = 1.0

    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_area("KeyLight", (4.5, -5.8, 6.4), (50, 0, 35), 1400, 5.2, (1.0, 0.97, 0.93))
    add_area("RimCyan", (-5.4, 4.2, 5.0), (62, 0, -135), 1050, 4.4, (0.20, 0.78, 1.0))
    add_area("RimGold", (5.2, 3.8, 4.2), (66, 0, 145), 900, 3.8, (1.0, 0.80, 0.22))

    bpy.ops.mesh.primitive_plane_add(size=32, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.data.materials.append(make_mat("FloorMat", (0.018, 0.032, 0.065), metallic=0.72, roughness=0.20))

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 1.6))
    target = bpy.context.active_object
    target.name = "CamTarget"

    cd = bpy.data.cameras.new("MainCam")
    cd.lens = 42
    cam = bpy.data.objects.new("MainCam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    tr = cam.constraints.new(type="TRACK_TO")
    tr.target = target
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    return scene, cam, target


def animate_camera_glide(cam, target, num_frames, r_start=7.8, r_end=6.4, z_start=3.6, z_end=2.5, deg_start=-22, deg_end=22, target_z=1.5):
    """Smooth continuous forward crane glide (NEVER reverses or shrinks!)."""
    target.location = (0, 0, target_z)
    for f in range(1, num_frames + 1, max(1, num_frames // 6)):
        t = (f - 1) / max(1, num_frames - 1)
        ang = math.radians(deg_start + (deg_end - deg_start) * t)
        r = r_start + (r_end - r_start) * t
        z = z_start + (z_end - z_start) * t
        cam.location = (r * math.sin(ang), -r * math.cos(ang), z)
        cam.keyframe_insert(data_path="location", frame=f)
    ang_e = math.radians(deg_end)
    cam.location = (r_end * math.sin(ang_e), -r_end * math.cos(ang_e), z_end)
    cam.keyframe_insert(data_path="location", frame=num_frames)


def build_nasa_globe(spec, cam, target, num_frames):
    day_tex = spec.get("earth_day_tex") or ""
    bump_tex = spec.get("earth_bump_tex") or ""

    earth_mat = bpy.data.materials.new("NasaEarthMat")
    earth_mat.use_nodes = True
    nt = earth_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = 0.48
        bsdf.inputs["Metallic"].default_value = 0.08
        if day_tex and os.path.isfile(day_tex):
            t_day = nt.nodes.new("ShaderNodeTexImage")
            t_day.image = bpy.data.images.load(day_tex)
            nt.links.new(t_day.outputs["Color"], bsdf.inputs["Base Color"])
            ek = "Emission Color" if "Emission Color" in bsdf.inputs else None
            if ek:
                nt.links.new(t_day.outputs["Color"], bsdf.inputs[ek])
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = 0.36
        else:
            bsdf.inputs["Base Color"].default_value = (0.06, 0.24, 0.52, 1.0)
        if bump_tex and os.path.isfile(bump_tex):
            try:
                t_b = nt.nodes.new("ShaderNodeTexImage")
                t_b.image = bpy.data.images.load(bump_tex)
                t_b.image.colorspace_settings.name = "Non-Color"
                bn = nt.nodes.new("ShaderNodeBump")
                bn.inputs["Strength"].default_value = 0.40
                bn.inputs["Distance"].default_value = 0.06
                nt.links.new(t_b.outputs["Color"], bn.inputs["Height"])
                nt.links.new(bn.outputs["Normal"], bsdf.inputs["Normal"])
            except Exception:
                pass

    gold_glow = make_mat("ArcGold", (1.0, 0.84, 0.16), metallic=0.25, roughness=0.15, emission=(1.0, 0.84, 0.16), emission_strength=2.6)
    cyan_glow = make_mat("ArcCyan", (0.20, 0.82, 1.0), metallic=0.25, roughness=0.15, emission=(0.20, 0.82, 1.0), emission_strength=2.2)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 2.35))
    globe_root = bpy.context.active_object

    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.72, location=(0, 0, 0))
    sphere = bpy.context.active_object
    sphere.parent = globe_root
    bpy.ops.object.shade_smooth()
    sphere.data.materials.append(earth_mat)

    def latlon_vec(lat_deg, lon_deg, r=1.73):
        phi = math.radians(90.0 - float(lat_deg))
        az = math.radians(float(lon_deg) + 90.0)
        return Vector((r * math.sin(phi) * math.cos(az), r * math.sin(phi) * math.sin(az), r * math.cos(phi)))

    origin_ll = spec.get("origin_ll") or [28.61, 77.21]
    dest_ll = spec.get("dest_ll") or [35.69, 139.69]
    p1 = latlon_vec(origin_ll[0], origin_ll[1], 1.73)
    p2 = latlon_vec(dest_ll[0], dest_ll[1], 1.73)

    for idx, p in enumerate((p1, p2)):
        bpy.ops.mesh.primitive_cone_add(radius1=0.09, radius2=0.015, depth=0.45, location=p * 1.12)
        pin = bpy.context.active_object
        pin.rotation_euler = p.to_track_quat("Z", "Y").to_euler()
        pin.parent = globe_root
        pin.data.materials.append(gold_glow if idx == 0 else cyan_glow)

    mid = ((p1 + p2) * 0.5)
    if mid.length < 0.05:
        mid = Vector((0, 0, 1))
    mid = mid.normalized() * 2.58
    cd = bpy.data.curves.new("GlobalArc", type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.04
    sp = cd.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for bp, co in zip(sp.bezier_points, (p1, mid, p2)):
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    ao = bpy.data.objects.new("GlobalArcObj", cd)
    bpy.context.collection.objects.link(ao)
    ao.parent = globe_root
    ao.data.materials.append(gold_glow)

    mid_lon = (float(origin_ll[1]) + float(dest_ll[1])) / 2.0
    if abs(float(origin_ll[1]) - float(dest_ll[1])) > 180:
        mid_lon += 180.0
    z_focus = -math.radians(mid_lon + 180.0)
    globe_root.rotation_euler = (math.radians(14), 0, z_focus - 0.28)
    globe_root.keyframe_insert("rotation_euler", frame=1)
    globe_root.rotation_euler = (math.radians(14), 0, z_focus + 0.34)
    globe_root.keyframe_insert("rotation_euler", frame=num_frames)

    animate_camera_glide(cam, target, num_frames, r_start=6.8, r_end=5.7, z_start=2.8, z_end=2.4, deg_start=-12, deg_end=14, target_z=2.35)


def build_silicon_chip(spec, cam, target, num_frames):
    """High-Detail 3D AI GPU / Silicon Processor on Illuminated PCB Circuit Board (Zero text overlap!)."""
    pcb_mat = make_mat("PcbBoard", (0.015, 0.065, 0.055), metallic=0.35, roughness=0.32)
    substrate_mat = make_mat("ChipSub", (0.04, 0.055, 0.085), metallic=0.65, roughness=0.22)
    die_mat = make_mat("SiliconDie", (0.12, 0.16, 0.24), metallic=0.92, roughness=0.10)
    gold_mat = make_mat("GoldTrace", (1.0, 0.78, 0.14), metallic=0.95, roughness=0.14, emission=(1.0, 0.76, 0.12), emission_strength=0.95)
    neon_green = make_mat("NeonTrace", (0.18, 0.95, 0.52), metallic=0.4, roughness=0.15, emission=(0.18, 0.95, 0.52), emission_strength=2.2)
    cyan_pulse = make_mat("CyanTrace", (0.18, 0.78, 1.0), metallic=0.4, roughness=0.15, emission=(0.18, 0.78, 1.0), emission_strength=2.0)

    # Dark Motherboard PCB Base
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.12))
    pcb = bpy.context.active_object
    pcb.scale = (7.2, 7.2, 0.24)
    pcb.data.materials.append(pcb_mat)

    # Central Processor Substrate Package (Beveled)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.36))
    sub = bpy.context.active_object
    sub.scale = (2.8, 2.8, 0.24)
    sub.data.materials.append(substrate_mat)
    b1 = sub.modifiers.new(name="Bevel", type="BEVEL")
    b1.width = 0.06
    b1.segments = 2

    # Raised Mirror Silicon GPU Die in Center + Glowing Core Border
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.56))
    die = bpy.context.active_object
    die.scale = (1.45, 1.45, 0.16)
    die.data.materials.append(die_mat)
    b2 = die.modifiers.new(name="Bevel", type="BEVEL")
    b2.width = 0.03
    b2.segments = 2

    # 8 HBM Memory Stacks Flanking the GPU Die (Authentic AI Accelerator Layout!)
    for sx in (-1.05, 1.05):
        for sy in (-0.78, -0.26, 0.26, 0.78):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 0.52))
            hbm = bpy.context.active_object
            hbm.scale = (0.36, 0.38, 0.12)
            hbm.data.materials.append(gold_mat)

    # Radiant Gold & Neon Data Bus Traces Radiating Outward on all 4 Sides
    for idx in range(-4, 5):
        off = idx * 0.28
        mat_t = neon_green if (idx % 2 == 0) else cyan_pulse
        # +X and -X traces
        for sign in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sign * 2.35, off, 0.255))
            tr = bpy.context.active_object
            tr.scale = (1.9, 0.045, 0.03)
            tr.data.materials.append(mat_t)
            # +Y and -Y traces
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(off, sign * 2.35, 0.255))
            tr2 = bpy.context.active_object
            tr2.scale = (0.045, 1.9, 0.03)
            tr2.data.materials.append(gold_mat if idx % 3 == 0 else mat_t)

    # Floating Animated Holographic Data Packets Rising from GPU Core
    for k in range(6):
        ang = math.radians(k * 60)
        rx, ry = 0.55 * math.cos(ang), 0.55 * math.sin(ang)
        bpy.ops.mesh.primitive_cube_add(size=0.14, location=(rx, ry, 0.9 + (k % 3) * 0.4))
        pkt = bpy.context.active_object
        pkt.data.materials.append(neon_green if k % 2 == 0 else gold_mat)
        z0 = 0.85 + (k % 3) * 0.35
        pkt.location = (rx, ry, z0)
        pkt.keyframe_insert("location", frame=1)
        pkt.location = (rx * 1.15, ry * 1.15, z0 + 1.35)
        pkt.keyframe_insert("location", frame=num_frames)
        pkt.rotation_euler = (0, 0, 0)
        pkt.keyframe_insert("rotation_euler", frame=1)
        pkt.rotation_euler = (math.radians(45), math.radians(45), math.radians(180))
        pkt.keyframe_insert("rotation_euler", frame=num_frames)

    # Dramatic Isometric Close-Up Drone Orbit over the Silicon GPU!
    animate_camera_glide(cam, target, num_frames, r_start=5.9, r_end=4.3, z_start=4.4, z_end=2.7, deg_start=-36, deg_end=24, target_z=0.55)


def build_glass_monolith(spec, cam, target, num_frames):
    """Sleek Sculpted Obsidian & Gold Financial / Architectural 3D Skyline (Zero text clutter!)."""
    obsidian = make_mat("Obsidian", (0.04, 0.06, 0.11), metallic=0.82, roughness=0.16)
    gold_edge = make_mat("GoldEdge", (1.0, 0.80, 0.16), metallic=0.92, roughness=0.14, emission=(1.0, 0.78, 0.12), emission_strength=1.4)
    cyan_edge = make_mat("CyanEdge", (0.18, 0.76, 1.0), metallic=0.75, roughness=0.18, emission=(0.18, 0.76, 1.0), emission_strength=1.2)

    # Stepped circular architectural amphitheater
    for r, h, z in ((3.6, 0.14, 0.07), (2.7, 0.14, 0.21), (1.8, 0.14, 0.35)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=h, location=(0, 0, z))
        bpy.context.active_object.data.materials.append(obsidian)
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.022, location=(0, 0, z + h / 2.0))
        bpy.context.active_object.data.materials.append(gold_edge if r < 2.0 else cyan_edge)

    # Ascending spiral of sleek obsidian & gold growth monoliths (always visible from frame 1!)
    heights = [1.1, 1.55, 2.05, 2.65, 3.35]
    for i, h in enumerate(heights):
        x = (i - 2) * 0.92
        y = abs(i - 2) * 0.35
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, 0.35 + h / 2.0))
        col = bpy.context.active_object
        col.scale = (0.58, 0.58, h)
        col.data.materials.append(gold_edge if i == 4 else obsidian)
        bv = col.modifiers.new(name="Bevel", type="BEVEL")
        bv.width = 0.05
        bv.segments = 2

        # Glowing top crown cap
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, 0.35 + h + 0.05))
        cap = bpy.context.active_object
        cap.scale = (0.60, 0.60, 0.08)
        cap.data.materials.append(gold_edge if i >= 3 else cyan_edge)

    animate_camera_glide(cam, target, num_frames, r_start=7.4, r_end=5.8, z_start=3.3, z_end=2.4, deg_start=-26, deg_end=24, target_z=1.75)



def build_ecosystem_flow(spec, cam, target, num_frames):
    """Universal 3-Station 3D Isometric Pipeline: Node 1 -> Glowing Conduit -> Node 2 -> Conduit -> Node 3!"""
    obsidian = make_mat("EcoObsidian", (0.045, 0.068, 0.12), metallic=0.82, roughness=0.18)
    gold_glow = make_mat("EcoGold", (1.0, 0.80, 0.14), metallic=0.88, roughness=0.15, emission=(1.0, 0.78, 0.14), emission_strength=1.9)
    cyan_glow = make_mat("EcoCyan", (0.18, 0.78, 1.0), metallic=0.75, roughness=0.18, emission=(0.18, 0.78, 1.0), emission_strength=1.8)
    neon_glow = make_mat("EcoNeon", (0.16, 0.96, 0.56), metallic=0.65, roughness=0.16, emission=(0.16, 0.96, 0.56), emission_strength=2.2)

    stations = [
        (-2.85, 0.65, 1.15, gold_glow),   # Node 1: Capital / Catalyst
        (0.0,   0.0,  1.65, cyan_glow),   # Node 2: Build / Infrastructure
        (2.85, -0.65, 2.20, neon_glow),   # Node 3: Compute / Outcome
    ]

    for idx, (sx, sy, sh, mat_accent) in enumerate(stations):
        # Hexagonal heavy base pad + glowing rim
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=1.08, depth=0.22, location=(sx, sy, 0.11))
        bpy.context.active_object.data.materials.append(obsidian)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.08, minor_radius=0.032, location=(sx, sy, 0.23))
        bpy.context.active_object.data.materials.append(mat_accent)

        # Sculpted main tower / hardware core per station
        if idx == 0:
            # Stacked capital / energy discs rotating slowly
            for k in range(3):
                bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.62 - k * 0.08, depth=0.18, location=(sx, sy, 0.42 + k * 0.30))
                bpy.context.active_object.data.materials.append(gold_glow if k == 2 else obsidian)
        elif idx == 1:
            # Industrial Twin Data-Center Architecture Blocks with glowing bands
            for ox in (-0.34, 0.34):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx + ox, sy, 0.22 + sh / 2.0))
                tw = bpy.context.active_object
                tw.scale = (0.52, 0.72, sh)
                tw.data.materials.append(obsidian)
                bv = tw.modifiers.new(name="Bevel", type="BEVEL")
                bv.width = 0.04
                bv.segments = 2
            for band_z in (0.65, 1.15, 1.65):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, band_z))
                bd = bpy.context.active_object
                bd.scale = (1.28, 0.78, 0.05)
                bd.data.materials.append(cyan_glow)
        else:
            # Raised AI Compute Super-Core + Orbiting Halo Ring
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 0.22 + 0.75))
            base_c = bpy.context.active_object
            base_c.scale = (0.95, 0.95, 1.50)
            base_c.data.materials.append(obsidian)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.46, location=(sx, sy, 2.25))
            orb = bpy.context.active_object
            orb.data.materials.append(neon_glow)
            bpy.ops.mesh.primitive_torus_add(major_radius=0.82, minor_radius=0.032, location=(sx, sy, 2.25), rotation=(math.radians(64), 0, 0))
            hl = bpy.context.active_object
            hl.data.materials.append(cyan_glow)
            hl.rotation_euler = (math.radians(64), 0, 0)
            hl.keyframe_insert("rotation_euler", frame=1)
            hl.rotation_euler = (math.radians(64), 0, math.radians(180))
            hl.keyframe_insert("rotation_euler", frame=num_frames)

    # 3D Glowing Conduits + Animated Energy Pulses Traveling Node 1 -> Node 2 -> Node 3!
    segs = [
        (Vector((-2.85, 0.65, 0.55)), Vector((0.0, 0.0, 0.95)), gold_glow, 1, num_frames // 2),
        (Vector((0.0, 0.0, 0.95)), Vector((2.85, -0.65, 1.55)), cyan_glow, num_frames // 3, num_frames),
    ]
    for p_start, p_end, mat_c, f_s, f_e in segs:
        mid = (p_start + p_end) * 0.5 + Vector((0, 0, 0.55))
        cd = bpy.data.curves.new("FlowPipe", type="CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.05
        sp = cd.splines.new("BEZIER")
        sp.bezier_points.add(2)
        for bp, co in zip(sp.bezier_points, (p_start, mid, p_end)):
            bp.co = co
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"
        po = bpy.data.objects.new("FlowPipeObj", cd)
        bpy.context.collection.objects.link(po)
        po.data.materials.append(mat_c)

        # Animated energy orb riding smoothly along the Bezier conduit!
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.14, location=p_start)
        pulse = bpy.context.active_object
        pulse.data.materials.append(neon_glow)
        for k in range(7):
            u = k / 6.0
            pos = ((1 - u) ** 2) * p_start + 2 * (1 - u) * u * mid + (u ** 2) * p_end
            fr = max(1, min(num_frames, int(f_s + (f_e - f_s) * u)))
            pulse.location = pos
            pulse.keyframe_insert("location", frame=fr)

    # Sweeping Camera Fly-Along from Node 1 -> Node 2 -> Node 3!
    for k in range(7):
        t = k / 6.0
        fr = max(1, min(num_frames, int(1 + (num_frames - 1) * t)))
        tx = -2.2 + 4.4 * t
        ty = 0.45 - 0.90 * t
        target.location = (tx, ty, 1.25)
        target.keyframe_insert("location", frame=fr)
        cam.location = (tx - 1.6 + 2.2 * t, -6.4 + 0.9 * t, 3.85 - 0.85 * t)
        cam.keyframe_insert("location", frame=fr)


def build_datacenter_cluster(spec, cam, target, num_frames):
    """High-Craft 3D AI Supercomputer Server Corridor Tracking Shot (Liquid-Cooled Racks + Pulsing Arrays)."""
    rack_mat = make_mat("RackMetal", (0.035, 0.048, 0.075), metallic=0.86, roughness=0.22)
    cyan_led = make_mat("RackCyan", (0.16, 0.80, 1.0), metallic=0.3, roughness=0.15, emission=(0.16, 0.80, 1.0), emission_strength=2.5)
    gold_led = make_mat("RackGold", (1.0, 0.78, 0.14), metallic=0.3, roughness=0.15, emission=(1.0, 0.78, 0.14), emission_strength=2.2)
    neon_led = make_mat("RackNeon", (0.14, 0.95, 0.52), metallic=0.3, roughness=0.15, emission=(0.14, 0.95, 0.52), emission_strength=2.2)

    # Reflective dark glass aisle floor strip
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 4.0, 0.04))
    aisle = bpy.context.active_object
    aisle.scale = (2.6, 16.0, 0.08)
    aisle.data.materials.append(make_mat("AisleGlass", (0.015, 0.035, 0.068), metallic=0.90, roughness=0.08))

    # Glowing floor guide rails
    for sx in (-1.22, 1.22):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 4.0, 0.09))
        rl = bpy.context.active_object
        rl.scale = (0.05, 16.0, 0.03)
        rl.data.materials.append(cyan_led)

    # Twin rows of 6 high-density AI liquid-cooled GPU server racks
    for row_i in range(6):
        y = -1.5 + row_i * 2.15
        for side in (-1, 1):
            x = side * 2.05
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, 1.65))
            cab = bpy.context.active_object
            cab.scale = (1.35, 1.75, 3.25)
            cab.data.materials.append(rack_mat)
            bv = cab.modifiers.new(name="Bevel", type="BEVEL")
            bv.width = 0.04
            bv.segments = 2

            # Glowing GPU blade strips facing the aisle
            face_x = x - side * 0.69
            for slot_k in range(6):
                z = 0.45 + slot_k * 0.46
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(face_x, y, z))
                st = bpy.context.active_object
                st.scale = (0.04, 1.38, 0.08)
                st.data.materials.append(neon_led if (row_i + slot_k) % 4 == 0 else (gold_led if slot_k == 5 else cyan_led))

        # Overhead illuminated cooling & power bridge arch
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y, 3.45))
        arch = bpy.context.active_object
        arch.scale = (3.4, 0.14, 0.08)
        arch.data.materials.append(cyan_led if row_i % 2 == 0 else gold_led)

    # Smooth Cinematic Dolly Forward Down the AI Supercomputer Aisle!
    target.location = (0, 9.5, 1.65)
    target.keyframe_insert("location", frame=1)
    target.location = (0, 12.5, 1.55)
    target.keyframe_insert("location", frame=num_frames)

    cam.location = (0.0, -4.6, 1.45)
    cam.keyframe_insert("location", frame=1)
    cam.location = (0.18, 2.2, 1.62)
    cam.keyframe_insert("location", frame=num_frames)


def main():
    spec_path, frames_dir = parse_args()
    os.makedirs(frames_dir, exist_ok=True)
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    num_frames = int(spec.get("frames") or 54)
    w = int(spec.get("width") or 540)
    h = int(spec.get("height") or 960)
    tmpl = str(spec.get("template") or "3d_glass_monolith").strip().lower()

    scene, cam, target = setup_studio(frames_dir, width=w, height=h, num_frames=num_frames, fps=30)
    if tmpl in ("3d_nasa_globe", "3d_relief_globe"):
        build_nasa_globe(spec, cam, target, num_frames)
    elif tmpl in ("3d_silicon_chip", "3d_tech_chip"):
        build_silicon_chip(spec, cam, target, num_frames)
    elif tmpl in ("3d_ecosystem_flow", "3d_mechanism", "3d_pipeline"):
        build_ecosystem_flow(spec, cam, target, num_frames)
    elif tmpl in ("3d_datacenter_cluster", "3d_server_hall", "3d_supercomputer"):
        build_datacenter_cluster(spec, cam, target, num_frames)
    else:
        build_glass_monolith(spec, cam, target, num_frames)

    bpy.ops.render.render(animation=True)
    print(f"[Blender3D V27.1 DONE] template={tmpl} frames={num_frames}")


if __name__ == "__main__":
    main()
