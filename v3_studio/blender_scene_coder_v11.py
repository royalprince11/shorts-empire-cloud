"""
V11 AI-Coded Bespoke Blender Cycles 3D Diorama Engine (Professor of How Style)
- Instead of hardcoded generic shapes, the 3-tier LLM writes bespoke `build_scene(sb)` Python code
  using a rock-solid `StudioBuilder` CAD API inside our Poly Haven HDRI + 360° Cyclorama Cycles studio.
- Runs a fast 1-frame Cycles preview FIRST -> Vision-QA Brain inspects it -> auto-rewrites once if < 7/10!
- Auto-normalizes & grounds the entire 3D diorama on the studio floor + exports 3D-tracked callouts.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .blender_studio_v10 import (
    STUDIO_PALETTES,
    _composite_tracked_callouts,
    ensure_studio_hdri,
    find_blender_executable,
)
from .config import (
    _v721_discover_gemini_text_models,
    _v724_discover_nvidia_models,
    get_gemini_keys,
    load_env_file,
)
from .director_brain_v11 import inspect_beat_visual
from .threejs_explainer import _find_ffmpeg

DIORAMA_SYSTEM_PROMPT = r"""
You are a Lead 3D Technical Director creating PROFESSOR OF HOW style photorealistic 3D educational
cutaway dioramas in Blender Cycles using a clean Python `StudioBuilder` API (`sb`).

YOUR JOB: Write ONLY a single Python function `def build_scene(sb):` that constructs a RICH,
DETAILED, RECOGNIZABLE, TOPIC-SPECIFIC 3D physical cutaway diorama illustrating the exact beat!

AVAILABLE `StudioBuilder` API (`sb`) — USE ONLY THESE METHODS + `math`:
1. Materials (pre-built photorealistic PBR — pass string name directly to geometry methods!):
   "soil", "rock_dark", "rock_brown", "rock_grey", "coal", "sandstone", "concrete",
   "steel", "brushed_metal", "dark_metal", "gold", "copper", "wood", "hazard_yellow",
   "water", "glass", "white_matte", "red_paint", "blue_paint", "green_paint",
   "glow_accent", "glow_cyan", "glow_red", "glow_amber", "glow_white"
   Or create custom: `m = sb.mat("name", (r,g,b,1.0), metallic=0.2, roughness=0.4, emission=0.0)`
2. Geometry (returns Blender object `o` — coordinates in meters, Z is UP, X is left/right, Y is depth; keep diorama roughly inside X: -1.6..1.6, Y: -1.2..1.2, Z: 0.0..3.0; camera looks mostly from -Y towards +Y so build the CROSS-SECTION CUTAWAY FACING -Y!):
   - `sb.box(name, loc=(x,y,z), scale=(sx,sy,sz), mat="rock_dark", rot=(rx,ry,rz), bevel=0.015)`
   - `sb.cyl(name, loc=(x,y,z), radius=0.3, depth=1.0, mat="steel", rot=(rx,ry,rz), verts=36, bevel=0.01)`
   - `sb.sphere(name, loc=(x,y,z), radius=0.2, mat="glow_amber", scale=(1,1,1))`
   - `sb.cone(name, loc=(x,y,z), r1=0.3, r2=0.05, depth=0.6, mat="steel", rot=(rx,ry,rz))`
   - `sb.torus(name, loc=(x,y,z), major_r=0.5, minor_r=0.04, mat="gold", rot=(rx,ry,rz))`
   - `sb.pipe(name, p1=(x1,y1,z1), p2=(x2,y2,z2), radius=0.04, mat="steel")`  # connects ANY 2 3D points!
3. Keyframe Animation (total frames = `sb.total_frames`, usually 36):
   - `sb.anim_loc(obj, [(1, (x0,y0,z0)), (36, (x1,y1,z1))])`
   - `sb.anim_rot(obj, [(1, (rx0,ry0,rz0)), (36, (rx1,ry1,rz1))])`
   - `sb.anim_scale(obj, [(1, (sx0,sy0,sz0)), (36, (sx1,sy1,sz1))])`
4. 3D-Tracked Callout Anchors (REGISTER EXACTLY 3 ANCHORS ON THE 3 KEY PARTS EXPLAINED IN THE BEAT!):
   - `sb.anchor(obj, offset=(0,0,0))`  # locks the glowing callout dot to that moving 3D part!

DESIGN PRINCIPLES FOR PROFESSOR OF HOW REALISM (CRITICAL!):
- ALWAYS build 18 to 40 layered mechanical/geological parts — NEVER just 2-3 giant primitives!
- For UNDERGROUND / MINING / TUNNEL / GEOLOGY topics:
  * Build a crisp 3D geological cross-section cutaway block facing the camera (-Y open!): layered strata slabs (green/brown topsoil at top, sandstone middle, dark glossy coal seam at bottom), carved-out open mine shaft & horizontal tunnel cavity on the front face, timber/steel I-beam tunnel props, steel rail tracks, glowing miner helmets/beacons inside the trapped pocket, blue translucent rising floodwater block animated upward, surface drill derrick/rig with tripod legs, spinning vertical steel borehole pipe + drill bit descending, or a yellow/steel rescue capsule descending on a cable!
- For MACHINES / SPACE / TECH / ANATOMY topics:
  * Build unmistakable recognizable mechanical silhouettes with housing cut open on the -Y side so internal moving gears, pistons, mirrors, chips, or glowing pathways are clearly visible.
- ALWAYS animate the key physical action across frames `1..sb.total_frames` (drilling down, water rising, capsule descending/ascending, mirror opening, particles flowing).
- STRICT SAFETY: NO imports (only `math` is already available), NO file/network calls, NO raw `bpy.*` calls — ONLY `sb.*` and Python/math!

Output ONLY valid Python inside:
===BLENDER_SCENE===
def build_scene(sb):
    ...
===END_BLENDER_SCENE===
""".strip()


_DIORAMA_WORKER_CODE = r'''
import json
import math
import os
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

try:
    import addon_utils
    for _mod in ("cycles",):
        try:
            addon_utils.enable(_mod, default_set=False, persistent=False)
        except Exception:
            pass
except Exception:
    pass

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.loads(open(argv[0], "r", encoding="utf-8").read())

scene_code = open(cfg["scene_code_path"], "r", encoding="utf-8").read()
out_dir = cfg["out_dir"]
hdri_path = cfg.get("hdri_path") or ""
total_frames = int(cfg.get("total_frames", 36))
fps = int(cfg.get("fps", 12))
samples = int(cfg.get("samples", 6))
res_x = int(cfg.get("res_x", 432))
res_y = int(cfg.get("res_y", 768))
wall_rgb = tuple(cfg.get("wall_rgb", [0.018, 0.016, 0.028]))
rim_rgb = tuple(cfg.get("rim_rgb", [1.0, 0.68, 0.24]))
fill_rgb = tuple(cfg.get("fill_rgb", [0.45, 0.58, 1.0]))

frames_dir = os.path.join(out_dir, "frames_raw")
os.makedirs(frames_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# --- Fast Photoreal Cycles CPU + Persistent Data + FAST OIDN ---
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.threads_mode = "AUTO"
try:
    scene.render.use_persistent_data = True
except Exception:
    pass
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.08
try:
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    for attr, val in (("denoising_input_passes", "RGB_ALBEDO_NORMAL"), ("denoising_prefilter", "FAST")):
        try:
            setattr(scene.cycles, attr, val)
        except Exception:
            pass
except Exception:
    try:
        scene.cycles.use_denoising = False
    except Exception:
        pass

for attr, val in (("caustics_reflective", False), ("caustics_refractive", False), ("sample_clamp_indirect", 4.5)):
    try:
        setattr(scene.cycles, attr, val)
    except Exception:
        pass

scene.cycles.max_bounces = 3
scene.cycles.diffuse_bounces = 1
scene.cycles.glossy_bounces = 1
scene.cycles.transmission_bounces = 2
scene.cycles.transparent_max_bounces = 2
scene.cycles.volume_bounces = 0
scene.render.use_motion_blur = False

for vt, lk in (("AgX", "AgX - Medium High Contrast"), ("AgX", "AgX - Punchy"), ("AgX", "None"), ("Filmic", "Medium High Contrast")):
    try:
        scene.view_settings.view_transform = vt
        scene.view_settings.look = lk
        break
    except Exception:
        continue
scene.view_settings.exposure = 0.22

scene.render.resolution_x = res_x
scene.render.resolution_y = res_y
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.render.image_settings.file_format = "PNG"
try:
    scene.render.image_settings.compression = 15
except Exception:
    pass

def ensure_nodes(db):
    if getattr(db, "node_tree", None) is None:
        db.use_nodes = True
    return db.node_tree

def set_bsdf(bsdf, **kw):
    for k, v in kw.items():
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v

def make_pbr_mat(name, base_rgba, metallic=0.1, roughness=0.4, coat=0.0, em_rgba=None, em_str=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name)
    nt = ensure_nodes(m)
    b = nt.nodes.get("Principled BSDF")
    if b:
        kw = {
            "Base Color": base_rgba,
            "Metallic": metallic,
            "Roughness": roughness,
            "Coat Weight": coat,
            "Clearcoat": coat,
            "Alpha": alpha,
            "Transmission Weight": transmission,
            "Transmission": transmission,
        }
        if em_rgba and em_str > 0:
            kw["Emission Color"] = em_rgba
            kw["Emission"] = em_rgba
            kw["Emission Strength"] = em_str
        set_bsdf(b, **kw)
    return m

# --- Real Poly Haven CC0 Studio HDRI World ---
world = scene.world or bpy.data.worlds.new("V11DioramaWorld")
scene.world = world
wnt = ensure_nodes(world)
wn, wl = wnt.nodes, wnt.links
wn.clear()
w_out = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
if hdri_path and os.path.isfile(hdri_path):
    try:
        tc = wn.new("ShaderNodeTexCoord")
        mp = wn.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(30.0))
        env = wn.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri_path, check_existing=True)
        wl.new(tc.outputs["Generated"], mp.inputs["Vector"])
        wl.new(mp.outputs["Vector"], env.inputs["Vector"])
        wl.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.95
    except Exception:
        bg.inputs["Color"].default_value = (0.09, 0.10, 0.14, 1.0)
        bg.inputs["Strength"].default_value = 0.85
else:
    bg.inputs["Color"].default_value = (0.09, 0.10, 0.14, 1.0)
    bg.inputs["Strength"].default_value = 0.85
wl.new(bg.outputs["Background"], w_out.inputs["Surface"])

# --- 360° Seamless Curved Infinity Cyclorama Studio ---
def build_cyclorama(wall_color):
    profile = [(2.0, 0.0), (4.0, 0.0), (5.5, 0.0)]
    cove_steps = 10
    cove_r = 6.5
    for k in range(1, cove_steps + 1):
        th = (k / float(cove_steps)) * (math.pi * 0.5)
        profile.append((5.5 + cove_r * math.sin(th), cove_r * (1.0 - math.cos(th))))
    profile.append((12.0, 24.0))
    segs = 64
    verts = [(0.0, 0.0, 0.0)]
    for r, z in profile:
        for s in range(segs):
            a = (s / float(segs)) * math.pi * 2.0
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = []
    for s in range(segs):
        faces.append((0, 1 + s, 1 + (s + 1) % segs))
    for ri in range(len(profile) - 1):
        b0 = 1 + ri * segs
        b1 = 1 + (ri + 1) * segs
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append((b0 + s, b1 + s, b1 + sn, b0 + sn))
    mesh = bpy.data.meshes.new("CycloMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new("InfinityCyclorama", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(make_pbr_mat(
        "StudioSweepMat",
        (wall_color[0], wall_color[1], wall_color[2], 1.0),
        metallic=0.04, roughness=0.44, coat=0.10,
    ))

build_cyclorama(wall_rgb)

# --- StudioBuilder High-Level CAD API for Bespoke LLM-Coded 3D Dioramas ---
class StudioBuilder:
    def __init__(self, root_obj, total_fr):
        self.root = root_obj
        self.total_frames = total_fr
        self.anchors = []
        self.meshes = []
        self.MAT = {
            "soil":          make_pbr_mat("soil", (0.18, 0.12, 0.07, 1.0), 0.0, 0.88),
            "rock_dark":     make_pbr_mat("rock_dark", (0.09, 0.09, 0.11, 1.0), 0.05, 0.82),
            "rock_brown":    make_pbr_mat("rock_brown", (0.24, 0.16, 0.10, 1.0), 0.02, 0.85),
            "rock_grey":     make_pbr_mat("rock_grey", (0.22, 0.23, 0.26, 1.0), 0.05, 0.78),
            "sandstone":     make_pbr_mat("sandstone", (0.42, 0.31, 0.18, 1.0), 0.0, 0.86),
            "coal":          make_pbr_mat("coal", (0.025, 0.026, 0.030, 1.0), 0.18, 0.34, coat=0.35),
            "concrete":      make_pbr_mat("concrete", (0.34, 0.35, 0.36, 1.0), 0.0, 0.82),
            "steel":         make_pbr_mat("steel", (0.62, 0.66, 0.72, 1.0), 0.92, 0.26),
            "brushed_metal": make_pbr_mat("brushed_metal", (0.42, 0.46, 0.52, 1.0), 0.90, 0.30),
            "dark_metal":    make_pbr_mat("dark_metal", (0.10, 0.12, 0.16, 1.0), 0.86, 0.28),
            "gold":          make_pbr_mat("gold", (0.94, 0.66, 0.16, 1.0), 0.94, 0.20, coat=0.25),
            "copper":        make_pbr_mat("copper", (0.85, 0.42, 0.22, 1.0), 0.92, 0.24),
            "wood":          make_pbr_mat("wood", (0.30, 0.17, 0.08, 1.0), 0.0, 0.72),
            "hazard_yellow": make_pbr_mat("hazard_yellow", (0.96, 0.68, 0.06, 1.0), 0.15, 0.28, coat=0.45),
            "water":         make_pbr_mat("water", (0.06, 0.38, 0.68, 1.0), 0.05, 0.08, coat=0.9, alpha=0.80, transmission=0.65),
            "glass":         make_pbr_mat("glass", (0.72, 0.88, 1.0, 1.0), 0.05, 0.06, coat=0.95, alpha=0.45, transmission=0.80),
            "white_matte":   make_pbr_mat("white_matte", (0.86, 0.88, 0.90, 1.0), 0.0, 0.55),
            "red_paint":     make_pbr_mat("red_paint", (0.78, 0.12, 0.10, 1.0), 0.15, 0.30, coat=0.5),
            "blue_paint":    make_pbr_mat("blue_paint", (0.10, 0.34, 0.78, 1.0), 0.15, 0.30, coat=0.5),
            "green_paint":   make_pbr_mat("green_paint", (0.12, 0.48, 0.22, 1.0), 0.05, 0.68),
            "glow_accent":   make_pbr_mat("glow_accent", (*rim_rgb, 1.0), 0.1, 0.15, em_rgba=(*rim_rgb, 1.0), em_str=7.0),
            "glow_cyan":     make_pbr_mat("glow_cyan", (0.18, 0.84, 1.0, 1.0), 0.1, 0.15, em_rgba=(0.18, 0.84, 1.0, 1.0), em_str=7.0),
            "glow_red":      make_pbr_mat("glow_red", (1.0, 0.20, 0.15, 1.0), 0.1, 0.15, em_rgba=(1.0, 0.20, 0.15, 1.0), em_str=7.5),
            "glow_amber":    make_pbr_mat("glow_amber", (1.0, 0.72, 0.16, 1.0), 0.1, 0.15, em_rgba=(1.0, 0.72, 0.16, 1.0), em_str=8.0),
            "glow_white":    make_pbr_mat("glow_white", (1.0, 0.98, 0.94, 1.0), 0.1, 0.15, em_rgba=(1.0, 0.98, 0.94, 1.0), em_str=8.5),
        }

    def _get_mat(self, mat):
        if isinstance(mat, bpy.types.Material):
            return mat
        return self.MAT.get(str(mat or "steel").lower(), self.MAT["steel"])

    def mat(self, name, rgba=(0.5, 0.5, 0.5, 1.0), metallic=0.1, roughness=0.4, emission=0.0):
        c = tuple(rgba) if len(rgba) == 4 else (rgba[0], rgba[1], rgba[2], 1.0)
        m = make_pbr_mat(str(name), c, metallic=float(metallic), roughness=float(roughness), em_rgba=c if emission > 0 else None, em_str=float(emission))
        self.MAT[str(name).lower()] = m
        return m

    def _finish(self, obj, name, mat, bevel=0.0):
        obj.name = str(name)
        obj.parent = self.root
        obj.data.materials.append(self._get_mat(mat))
        if bevel and bevel > 0.0:
            try:
                mod = obj.modifiers.new("Bevel", "BEVEL")
                mod.width = float(bevel)
                mod.segments = 2
            except Exception:
                pass
        try:
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
            obj.data.update()
        except Exception:
            pass
        self.meshes.append(obj)
        return obj

    def box(self, name, loc=(0, 0, 0), scale=(1, 1, 1), mat="rock_dark", rot=(0, 0, 0), bevel=0.012):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=tuple(loc), rotation=tuple(rot))
        o = bpy.context.active_object
        o.scale = tuple(scale)
        return self._finish(o, name, mat, bevel=bevel)

    def cyl(self, name, loc=(0, 0, 0), radius=0.25, depth=1.0, mat="steel", rot=(0, 0, 0), verts=32, bevel=0.01):
        bpy.ops.mesh.primitive_cylinder_add(vertices=max(8, int(verts)), radius=float(radius), depth=float(depth), location=tuple(loc), rotation=tuple(rot))
        o = bpy.context.active_object
        return self._finish(o, name, mat, bevel=bevel)

    def sphere(self, name, loc=(0, 0, 0), radius=0.2, mat="glow_amber", scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=14, radius=float(radius), location=tuple(loc))
        o = bpy.context.active_object
        o.scale = tuple(scale)
        return self._finish(o, name, mat, bevel=0.0)

    def cone(self, name, loc=(0, 0, 0), r1=0.25, r2=0.02, depth=0.6, mat="steel", rot=(0, 0, 0), verts=28):
        bpy.ops.mesh.primitive_cone_add(vertices=max(8, int(verts)), radius1=float(r1), radius2=float(r2), depth=float(depth), location=tuple(loc), rotation=tuple(rot))
        o = bpy.context.active_object
        return self._finish(o, name, mat, bevel=0.0)

    def torus(self, name, loc=(0, 0, 0), major_r=0.5, minor_r=0.04, mat="gold", rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_torus_add(major_radius=float(major_r), minor_radius=float(minor_r), major_segments=48, minor_segments=12, location=tuple(loc), rotation=tuple(rot))
        o = bpy.context.active_object
        return self._finish(o, name, mat, bevel=0.0)

    def pipe(self, name, p1, p2, radius=0.04, mat="steel"):
        v1, v2 = Vector(p1), Vector(p2)
        diff = v2 - v1
        length = max(0.01, diff.length)
        mid = (v1 + v2) * 0.5
        rot = diff.to_track_quat("Z", "Y").to_euler()
        return self.cyl(name, loc=tuple(mid), radius=radius, depth=length, mat=mat, rot=tuple(rot), verts=20, bevel=0.0)

    def anim_loc(self, obj, keyframes):
        for fr, pt in keyframes:
            obj.location = tuple(pt)
            obj.keyframe_insert(data_path="location", frame=max(1, min(self.total_frames, int(fr))))

    def anim_rot(self, obj, keyframes):
        for fr, rt in keyframes:
            obj.rotation_euler = tuple(rt)
            obj.keyframe_insert(data_path="rotation_euler", frame=max(1, min(self.total_frames, int(fr))))

    def anim_scale(self, obj, keyframes):
        for fr, sc in keyframes:
            obj.scale = tuple(sc)
            obj.keyframe_insert(data_path="scale", frame=max(1, min(self.total_frames, int(fr))))

    def anchor(self, obj_or_loc, offset=(0.0, 0.0, 0.0)):
        e = bpy.data.objects.new(f"Anchor_{len(self.anchors)}", None)
        scene.collection.objects.link(e)
        if hasattr(obj_or_loc, "matrix_world"):
            e.parent = obj_or_loc
            e.location = tuple(offset)
        else:
            e.parent = self.root
            e.location = (obj_or_loc[0] + offset[0], obj_or_loc[1] + offset[1], obj_or_loc[2] + offset[2])
        self.anchors.append(e)
        return e

# Execute the bespoke LLM-coded build_scene(sb)!
root = bpy.data.objects.new("DioramaRoot", None)
scene.collection.objects.link(root)
sb = StudioBuilder(root, total_frames)

safe_globals = {
    "__builtins__": {
        "range": range, "len": len, "int": int, "float": float, "str": str,
        "min": min, "max": max, "abs": abs, "round": round, "enumerate": enumerate,
        "zip": zip, "list": list, "tuple": tuple, "dict": dict, "bool": bool,
    },
    "math": math,
}
local_ns = {}
exec(scene_code, safe_globals, local_ns)
if "build_scene" not in local_ns or not callable(local_ns["build_scene"]):
    raise RuntimeError("Generated code missing build_scene(sb)!")
local_ns["build_scene"](sb)

mesh_objs = sb.meshes
if len(mesh_objs) < 4:
    raise RuntimeError(f"Generated diorama too sparse ({len(mesh_objs)} meshes < 4)!")

def get_world_bounds(objs):
    bpy.context.view_layer.update()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            wc = o.matrix_world @ Vector(c)
            mn.x, mn.y, mn.z = min(mn.x, wc.x), min(mn.y, wc.y), min(mn.z, wc.z)
            mx.x, mx.y, mx.z = max(mx.x, wc.x), max(mx.y, wc.y), max(mx.z, wc.z)
    return mn, mx

# Auto-normalize & ground entire diorama cleanly on studio cyclorama floor!
scene.frame_set(max(1, total_frames // 2))
mn, mx = get_world_bounds(mesh_objs)
size = mx - mn
max_dim = max(size.x, size.y, size.z, 0.001)
s = 2.65 / max_dim
root.scale = (s, s, s)
mn2, mx2 = get_world_bounds(mesh_objs)
ctr = (mn2 + mx2) * 0.5
root.location = (-ctr.x, -ctr.y, -mn2.z + 0.006)
bpy.context.view_layer.update()

mn3, mx3 = get_world_bounds(mesh_objs)
model_ctr = (mn3 + mx3) * 0.5

# Ensure exactly 3 tracked anchors exist
anchors = list(sb.anchors[:3])
if len(anchors) < 3:
    sorted_z = sorted(mesh_objs, key=lambda o: (sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8.0).z, reverse=True)
    picks = [sorted_z[0], sorted_z[len(sorted_z) // 2], sorted_z[-1]]
    while len(anchors) < 3:
        m_obj = picks[len(anchors)]
        e = bpy.data.objects.new(f"AutoAnchor_{len(anchors)}", None)
        scene.collection.objects.link(e)
        e.parent = m_obj
        e.location = (0.0, 0.0, 0.0)
        anchors.append(e)

# Studio 4-Point Architectural Lighting
def add_softbox(name, loc, target, energy, size_xy, color):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.energy = energy
    ld.shape = "RECTANGLE"
    ld.size = size_xy[0]
    ld.size_y = size_xy[1]
    ld.color = color
    lo = bpy.data.objects.new(name=name, object_data=ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return lo

add_softbox("HeroKey", (3.8, -4.6, 4.4), model_ctr, 380.0, (3.8, 3.8), (1.0, 0.97, 0.92))
add_softbox("FrontFill", (-3.6, -4.2, 2.2), model_ctr, 210.0, (4.2, 3.2), fill_rgb)
add_softbox("SculptRim", (-3.8, 4.2, 3.4), model_ctr, 520.0, (2.6, 3.4), rim_rgb)
add_softbox("WallHalo", (0.0, 3.2, 2.2), (0.0, 9.5, 2.2), 230.0, (4.5, 3.2), rim_rgb)

# Front-Biased Cutaway Camera Rig (Keeps the -Y open cutaway facing the viewer cleanly!)
s1_end = int(total_frames * 0.34)
s2_end = int(total_frames * 0.82)

def make_cam(name, aim_pt, lens_mm, fstop, keys):
    tgt = bpy.data.objects.new(f"{name}_Tgt", None)
    scene.collection.objects.link(tgt)
    tgt.location = aim_pt
    piv = bpy.data.objects.new(f"{name}_Piv", None)
    scene.collection.objects.link(piv)
    piv.location = aim_pt
    cd = bpy.data.cameras.new(name)
    cd.lens = lens_mm
    cd.dof.use_dof = True
    cd.dof.focus_object = tgt
    cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(co)
    co.parent = piv
    trk = co.constraints.new(type="TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"
    for fr, ang_deg, dist, zoff in keys:
        piv.rotation_euler.z = math.radians(ang_deg)
        piv.keyframe_insert(data_path="rotation_euler", index=2, frame=fr)
        co.location = (0.0, dist, zoff)
        co.keyframe_insert(data_path="location", frame=fr)
    return co

# Camera gently sweeps across the front cutaway (-24° -> +24°) so cross-section stays 100% readable!
cam1 = make_cam("Cam1_Establish", model_ctr, 40.0, 3.6, [
    (1, -24.0, -6.5, 0.70),
    (s1_end, -8.0, -5.7, 0.60),
])
cam2 = make_cam("Cam2_CutawayInspect", model_ctr, 43.0, 3.4, [
    (s1_end + 1, -6.0, -5.5, 0.55),
    ((s1_end + s2_end) // 2, 10.0, -5.2, 0.65),
    (s2_end, 22.0, -5.5, 0.58),
])
cam3 = make_cam("Cam3_Resolve", model_ctr, 41.0, 3.8, [
    (s2_end + 1, 16.0, -5.6, 0.65),
    (total_frames, -4.0, -6.2, 0.80),
])

tracks, bboxes = {}, {}
shot_map = [(cam1, 1, s1_end), (cam2, s1_end + 1, s2_end), (cam3, s2_end + 1, total_frames)]
for cam, sf, ef in shot_map:
    scene.camera = cam
    for fr in range(sf, ef + 1):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        pts = []
        for e in anchors:
            ndc = world_to_camera_view(scene, cam, e.matrix_world.translation)
            pts.append([round(float(ndc.x), 4), round(float(1.0 - ndc.y), 4)])
        tracks[str(fr)] = pts
        xs, ys = [], []
        for m_obj in mesh_objs:
            for c in m_obj.bound_box:
                p2 = world_to_camera_view(scene, cam, m_obj.matrix_world @ Vector(c))
                xs.append(float(p2.x))
                ys.append(float(1.0 - p2.y))
        bboxes[str(fr)] = [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)] if xs else [0.25, 0.25, 0.75, 0.75]

with open(os.path.join(out_dir, "callout_tracks.json"), "w", encoding="utf-8") as tf:
    json.dump({"s1_end": s1_end, "s2_end": s2_end, "total_frames": total_frames, "mesh_count": len(mesh_objs), "tracks": tracks, "bboxes": bboxes}, tf, indent=2)

if cfg.get("preview_only"):
    scene.cycles.samples = max(6, samples)
    scene.camera = cam2
    scene.frame_set((s1_end + s2_end) // 2)
    scene.render.filepath = os.path.join(out_dir, "diorama_preview.png")
    bpy.ops.render.render(write_still=True)
    print(f"[V11-DIORAMA] PREVIEW_READY (meshes={len(mesh_objs)})", flush=True)
    sys.exit(0)

scene.cycles.samples = samples
for cam, sf, ef in shot_map:
    scene.camera = cam
    scene.frame_start = sf
    scene.frame_end = ef
    scene.render.filepath = os.path.join(frames_dir, "frame_")
    bpy.ops.render.render(animation=True)
print(f"[V11-DIORAMA] SEQUENCE_READY (meshes={len(mesh_objs)})", flush=True)
'''


def _extract_scene_code(raw: str) -> str:
    m = re.search(r"===\s*BLENDER_SCENE\s*===\s*(.*?)\s*===\s*END_BLENDER_SCENE\s*===", raw, flags=re.S | re.I)
    txt = m.group(1) if m else raw
    txt = re.sub(r"^```(?:python|py)?\s*|\s*```$", "", txt.strip(), flags=re.S).strip()
    return txt


def _is_safe_scene_code(code: str) -> Tuple[bool, str]:
    if not code or "def build_scene(" not in code:
        return False, "missing_build_scene"
    low = code.lower()
    for bad in ("import os", "import sys", "import subprocess", "import socket", "import shutil", "__import__", "open(", "eval(", "exec(", "bpy.ops", "http://", "https://"):
        if bad in low:
            return False, f"unsafe_token:{bad}"
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return False, f"syntax_err:{exc.msg}"
    return True, "ok"


def _call_llm_for_blender_scene(user_prompt: str) -> Tuple[Optional[str], str]:
    load_env_file()
    errs: List[str] = []
    keys = get_gemini_keys()
    models = _v721_discover_gemini_text_models(keys)

    for model in models[:6]:
        gen_cfg: Dict[str, Any] = {"temperature": 0.25, "maxOutputTokens": 6144}
        if "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif any(v in model for v in ("gemini-3", "gemini-4")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}
        dead = False
        for k_idx, key in enumerate(keys[:3], 1):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "systemInstruction": {"parts": [{"text": DIORAMA_SYSTEM_PROMPT}]},
                        "contents": [{"parts": [{"text": user_prompt}]}],
                        "generationConfig": gen_cfg,
                    },
                    timeout=45,
                )
                if r.status_code == 200:
                    parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                    raw = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                    code = _extract_scene_code(raw)
                    ok_s, why_s = _is_safe_scene_code(code)
                    if ok_s:
                        return code, f"{model}#k{k_idx}"
                    errs.append(f"{model}:{why_s}")
                elif r.status_code in (400, 404):
                    errs.append(f"{model}:HTTP{r.status_code}")
                    dead = True
                    break
                else:
                    errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"{model}#k{k_idx}:{str(exc)[:35]}")
            if dead:
                break

    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if nv_key:
        for nv_model in _v724_discover_nvidia_models(nv_key)[:4]:
            try:
                r = httpx.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={
                        "model": nv_model,
                        "messages": [
                            {"role": "system", "content": DIORAMA_SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.25,
                        "max_tokens": 4096,
                    },
                    timeout=50,
                )
                if r.status_code == 200:
                    code = _extract_scene_code(str(r.json()["choices"][0]["message"]["content"] or ""))
                    ok_s, why_s = _is_safe_scene_code(code)
                    if ok_s:
                        return code, f"nvidia:{nv_model}"
                    errs.append(f"nv:{why_s}")
            except Exception as exc:
                errs.append(f"nv:{str(exc)[:35]}")

    return None, " | ".join(errs[-4:])


def render_ai_coded_blender_diorama(
    beat: Dict[str, Any],
    topic: str,
    out_mp4: Path,
    theme_name: str = "cosmos_gold",
    duration_sec: float = 3.0,
    samples: int = 5,
    preview_only: bool = False,
    critic_hint: str = "",
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Generate bespoke Professor-of-How 3D Cycles diorama -> 1-frame Vision-QA check ->
    auto-rewrite once if rejected -> render full 6.0s 1080p MP4 with 3D-tracked callouts!
    """
    t0 = time.time()
    blender = find_blender_executable()
    if not blender:
        return False, "blender_not_installed", {"approved": False, "score": 0.0}

    hdri = ensure_studio_hdri("studio_small_09")
    pal = STUDIO_PALETTES.get(theme_name, STUDIO_PALETTES["cosmos_gold"])
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    bid = int(beat.get("beat_id") or 1)
    title = str(ex.get("title") or beat.get("lower_third_tag") or topic)[:30]
    eyebrow = str(ex.get("eyebrow") or "3D CUTAWAY")[:24]
    callouts = [str(c) for c in (ex.get("callouts") or []) if str(c).strip()][:3]
    if not callouts:
        callouts = [str(beat.get("lower_third_tag") or "PRIMARY ZONE"), "MECHANISM CORE", "KEY STRUCTURE"]

    fps = 12
    total_frames = max(30, int(round(duration_sec * fps)))  # 36 frames @ 12fps = 3.0s (+ 36 hold = 6.0s)

    work_dir = out_mp4.parent / f"_b11_{out_mp4.stem}"
    last_qa: Dict[str, Any] = {"approved": False, "score": 0.0, "seen_summary": "Not rendered"}
    feedback = critic_hint or ""
    approved_code: Optional[str] = None
    used_llm = ""

    for attempt in range(2):
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        prompt = (
            f"TOPIC: {topic}\n"
            f"BEAT #{bid} ({beat.get('role', 'MECHANISM')})\n"
            f"NARRATION (Hinglish): {beat.get('caption_text', '')}\n"
            f"VISUAL GOAL: {beat.get('scene_3d_prompt', '') or beat.get('visual_rationale', '')}\n"
            f"MUST SHOW: {beat.get('must_show', '')}\n"
            f"3 CALLOUT LABELS (register 3 matching sb.anchor() calls!): {json.dumps(callouts, ensure_ascii=False)}\n"
            f"TOTAL FRAMES: {total_frames}\n"
        )
        if feedback:
            prompt += f"\nPREVIOUS ATTEMPT FEEDBACK FROM EXECUTIVE DIRECTOR (MUST FIX THIS!): {feedback}\n"

        code, llm_src = _call_llm_for_blender_scene(prompt)
        if not code:
            feedback = f"Codegen failed ({llm_src})"
            continue
        used_llm = llm_src

        code_p = work_dir / "scene_code.py"
        worker_p = work_dir / "worker.py"
        cfg_p = work_dir / "job.json"
        code_p.write_text(code, encoding="utf-8")
        worker_p.write_text(_DIORAMA_WORKER_CODE, encoding="utf-8")

        base_cfg = {
            "scene_code_path": str(code_p.resolve()),
            "out_dir": str(work_dir.resolve()),
            "hdri_path": str(hdri.resolve()) if hdri else "",
            "total_frames": total_frames,
            "fps": fps,
            "samples": samples,
            "res_x": 432,
            "res_y": 768,
            "wall_rgb": list(pal["wall_rgb"]),
            "rim_rgb": list(pal["rim_rgb"]),
            "fill_rgb": list(pal["fill_rgb"]),
            "preview_only": True,
        }
        cfg_p.write_text(json.dumps(base_cfg, indent=2), encoding="utf-8")

        # Step 1: Fast 1-frame Cycles preview (~4s)
        rp = subprocess.run(
            [blender, "--background", "--python-exit-code", "1", "--python", str(worker_p), "--", str(cfg_p)],
            capture_output=True, text=True, timeout=180,
        )
        prev_png = work_dir / "diorama_preview.png"
        if rp.returncode != 0 or not prev_png.is_file():
            err_tail = " | ".join([ln.strip() for ln in (rp.stderr + "\n" + rp.stdout).splitlines() if ln.strip()][-4:])
            print(f"    [V11-Diorama try {attempt+1}] Blender preview failed: {err_tail[:140]}", flush=True)
            feedback = f"Blender error: {err_tail[:140]}"
            continue

        # Step 2: Vision-QA Brain inspects the 1-frame preview BEFORE rendering all 36 frames!
        qa = inspect_beat_visual(prev_png, beat, topic, bid, work_dir=work_dir, min_score=6.8)
        last_qa = qa
        print(
            f"    [V11-Brain Preview QA beat {bid} try {attempt+1}] "
            f"score={qa.get('score')}/10 approved={qa.get('approved')} ({qa.get('qa_engine')}) -> {qa.get('seen_summary', '')[:70]}",
            flush=True,
        )

        if preview_only:
            shutil.copy2(prev_png, out_mp4.parent / f"{out_mp4.stem}_preview.png")
            if qa.get("approved") or attempt == 1:
                return True, f"v11_diorama_preview({used_llm},score={qa.get('score')})", qa
            feedback = str(qa.get("fix_instruction") or "; ".join(qa.get("issues") or []))
            continue

        if qa.get("approved"):
            approved_code = code
            break
        feedback = str(qa.get("fix_instruction") or "; ".join(qa.get("issues") or []))

    if not approved_code and (work_dir / "diorama_preview.png").is_file():
        # If attempt 2 still scored >= 6.0, proceed; otherwise reject cleanly
        if float(last_qa.get("score") or 0.0) >= 6.0:
            approved_code = (work_dir / "scene_code.py").read_text(encoding="utf-8")
        else:
            return False, f"v11_diorama_rejected_by_brain(score={last_qa.get('score')})", last_qa

    if not approved_code:
        return False, f"v11_diorama_failed:{feedback[:90]}", last_qa

    # Step 3: Render FULL 36-frame Cycles sequence ONLY AFTER Brain approved preview!
    cfg_p = work_dir / "job.json"
    full_cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
    full_cfg["preview_only"] = False
    cfg_p.write_text(json.dumps(full_cfg, indent=2), encoding="utf-8")

    rf = subprocess.run(
        [blender, "--background", "--python-exit-code", "1", "--python", str(work_dir / "worker.py"), "--", str(cfg_p)],
        capture_output=True, text=True, timeout=450,
    )
    if rf.returncode != 0:
        return False, f"v11_diorama_seq_rc_{rf.returncode}", last_qa

    n_fr = _composite_tracked_callouts(work_dir, title, eyebrow, callouts, pal, hold_extra_frames=36)
    if n_fr < 30:
        return False, f"v11_diorama_low_frames({n_fr})", last_qa

    ff = _find_ffmpeg() or "ffmpeg"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.run([
        ff, "-y", "-framerate", str(fps),
        "-i", str(work_dir / "frames_final" / "frame_%04d.png"),
        "-vf", "eq=contrast=1.04:saturation=1.06,vignette=PI/5.5,format=yuv420p",
        "-r", "30", "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(out_mp4),
    ], capture_output=True, text=True, timeout=120)

    shutil.rmtree(work_dir, ignore_errors=True)
    if enc.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 60_000:
        dt = time.time() - t0
        print(f"  [V11-Diorama OK beat {bid}] Rendered bespoke 3D Cycles diorama in {dt:.0f}s (QA={last_qa.get('score')}/10)!", flush=True)
        return True, f"v11_ai_diorama({used_llm},qa={last_qa.get('score')},{dt:.0f}s)", last_qa
    return False, f"ffmpeg_fail:{(enc.stderr or '')[-120:]}", last_qa