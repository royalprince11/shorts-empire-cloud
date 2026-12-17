"""
V10.4 Crash-Proof Universal Photorealistic Headless Blender Cycles Engine
- Works identically on Windows (Blender 5.x) & Ubuntu GitHub Actions (Official Blender 4.2 LTS)
- Real CC0 Studio HDRI lighting from Poly Haven Open API (cached locally)
- 360° Seamless Curved Infinity Cyclorama Studio Sweep (ZERO horizon seam, ZERO fake dots)
- Portrait-proportioned multi-part PBR assemblies + real .glb support with auto-fallback
- Surface-snapped 3D-to-2D callouts + graceful fallback (NEVER crashes the parent pipeline!)
"""
import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import ROOT_DIR
from .threejs_explainer import _find_ffmpeg

UA = "ShortsEmpireV104-UniversalStudio/1.0"
HDRI_CACHE_DIR = ROOT_DIR / "v3_output" / "hdri_cache"

STUDIO_PALETTES: Dict[str, Dict] = {
    "cosmos_gold": {
        "wall_rgb": (0.018, 0.016, 0.028),
        "rim_rgb": (1.0, 0.68, 0.24),
        "fill_rgb": (0.45, 0.58, 1.0),
        "accent_255": (245, 158, 11),
        "sec_255": (168, 85, 247),
    },
    "crimson_alert": {
        "wall_rgb": (0.026, 0.014, 0.018),
        "rim_rgb": (1.0, 0.28, 0.22),
        "fill_rgb": (0.95, 0.58, 0.32),
        "accent_255": (239, 68, 68),
        "sec_255": (249, 115, 22),
    },
    "emerald_wealth": {
        "wall_rgb": (0.012, 0.024, 0.020),
        "rim_rgb": (0.16, 0.88, 0.58),
        "fill_rgb": (1.0, 0.85, 0.35),
        "accent_255": (16, 185, 129),
        "sec_255": (250, 204, 21),
    },
    "bio_coral": {
        "wall_rgb": (0.014, 0.024, 0.028),
        "rim_rgb": (0.98, 0.48, 0.56),
        "fill_rgb": (0.24, 0.88, 0.80),
        "accent_255": (251, 113, 133),
        "sec_255": (45, 212, 191),
    },
    "solar_amber": {
        "wall_rgb": (0.028, 0.022, 0.016),
        "rim_rgb": (0.98, 0.66, 0.22),
        "fill_rgb": (0.96, 0.86, 0.68),
        "accent_255": (217, 119, 6),
        "sec_255": (253, 230, 138),
    },
    "cyber_cyan": {
        "wall_rgb": (0.014, 0.020, 0.032),
        "rim_rgb": (0.24, 0.78, 1.0),
        "fill_rgb": (0.68, 0.92, 0.32),
        "accent_255": (56, 189, 248),
        "sec_255": (163, 230, 53),
    },
}


def find_blender_executable() -> Optional[str]:
    env_b = (os.getenv("BLENDER_BIN") or "").strip()
    if env_b and Path(env_b).is_file():
        return env_b
    home_lts = Path.home() / ".cache" / "blender-lts" / "blender"
    if home_lts.is_file():
        return str(home_lts)
    which_b = shutil.which("blender")
    if which_b:
        return which_b
    if os.name == "nt":
        bf = Path(r"C:\Program Files\Blender Foundation")
        if bf.is_dir():
            cands = sorted(bf.glob("Blender */blender.exe"), reverse=True)
            if cands:
                return str(cands[0])
    for p in ("/usr/local/bin/blender", "/usr/bin/blender", "/snap/bin/blender"):
        if Path(p).is_file():
            return p
    return None


def pick_procedural_cycles_kind(topic: str, beat_index: int = 0) -> str:
    blob = (topic or "").lower()
    if any(w in blob for w in ("telescope", "roman", "hubble", "jwst", "webb", "observatory", "star", "galaxy", "space", "nasa", "supernova", "nebula", "cosmos", "planet", "exoplanet", "mars", "moon", "rocket", "orbit", "solar", "glint")):
        seq = ("space_telescope", "cosmos_galaxy", "silicon_chip")
    elif any(w in blob for w in ("chip", "silicon", "ai", "apple", "iphone", "software", "cyber", "hack", "quantum", "processor", "battery", "robot", "display", "tech", "code")):
        seq = ("silicon_chip", "space_telescope", "economy_towers")
    elif any(w in blob for w in ("body", "brain", "dna", "virus", "health", "medicine", "biology", "cell", "heart", "ocean", "marine", "nature")):
        seq = ("bio_helix", "cosmos_galaxy", "silicon_chip")
    elif any(w in blob for w in ("market", "economy", "billion", "stock", "business", "trade", "oil", "bank", "money", "finance")):
        seq = ("economy_towers", "silicon_chip", "cosmos_galaxy")
    else:
        seq = ("silicon_chip", "economy_towers", "cosmos_galaxy")
    return seq[abs(int(beat_index)) % len(seq)]


def ensure_studio_hdri(hdri_name: str = "studio_small_09") -> Optional[Path]:
    HDRI_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for cand in (hdri_name, "studio_small_08", "photo_studio_01", "studio_small_03"):
        out_p = HDRI_CACHE_DIR / f"{cand}_1k.hdr"
        if out_p.is_file() and out_p.stat().st_size > 80_000:
            return out_p
        try:
            r = httpx.get(f"https://api.polyhaven.com/files/{cand}", headers={"User-Agent": UA}, timeout=12)
            if r.status_code != 200:
                continue
            url = (((r.json().get("hdri") or {}).get("1k") or {}).get("hdr") or {}).get("url") or ""
            if not url:
                continue
            r2 = httpx.get(url, headers={"User-Agent": UA}, follow_redirects=True, timeout=28)
            if r2.status_code == 200 and len(r2.content) > 80_000:
                out_p.write_bytes(r2.content)
                print(f"  [V10.4-Studio] Cached CC0 Poly Haven HDRI: {cand} ({len(r2.content)//1024} KB)", flush=True)
                return out_p
        except Exception:
            continue
    return None


_BLENDER_WORKER_CODE = r'''
import json
import math
import os
import sys
import traceback
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

try:
    import addon_utils
    for _mod in ("cycles", "io_scene_gltf2"):
        try:
            addon_utils.enable(_mod, default_set=False, persistent=False)
        except Exception:
            pass
except Exception:
    pass

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.loads(open(argv[0], "r", encoding="utf-8").read())

glb_path = cfg.get("glb_path") or ""
proc_kind = cfg.get("procedural_kind") or "space_telescope"
out_dir = cfg["out_dir"]
hdri_path = cfg.get("hdri_path") or ""
total_frames = int(cfg.get("total_frames", 60))
fps = int(cfg.get("fps", 15))
samples = int(cfg.get("samples", 8))
res_x = int(cfg.get("res_x", 480))
res_y = int(cfg.get("res_y", 854))
wall_rgb = tuple(cfg.get("wall_rgb", [0.018, 0.016, 0.028]))
rim_rgb = tuple(cfg.get("rim_rgb", [1.0, 0.68, 0.24]))
fill_rgb = tuple(cfg.get("fill_rgb", [0.45, 0.58, 1.0]))

frames_dir = os.path.join(out_dir, "frames_raw")
os.makedirs(frames_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# --- Cycles CPU + Safe OIDN (works across Blender 4.0, 4.2 LTS & 5.x) ---
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.06
try:
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    for attr, val in (("denoising_input_passes", "RGB_ALBEDO_NORMAL"), ("denoising_prefilter", "ACCURATE")):
        try:
            setattr(scene.cycles, attr, val)
        except Exception:
            pass
except Exception:
    try:
        scene.cycles.use_denoising = False
    except Exception:
        pass

for attr, val in (("caustics_reflective", False), ("caustics_refractive", False), ("sample_clamp_indirect", 5.0)):
    try:
        setattr(scene.cycles, attr, val)
    except Exception:
        pass

scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 1
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.transparent_max_bounces = 3
scene.cycles.volume_bounces = 0

scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.32

for vt, lk in (("AgX", "AgX - Medium High Contrast"), ("AgX", "AgX - Punchy"), ("AgX", "None"), ("Filmic", "Medium High Contrast")):
    try:
        scene.view_settings.view_transform = vt
        scene.view_settings.look = lk
        break
    except Exception:
        continue
scene.view_settings.exposure = 0.18

scene.render.resolution_x = res_x
scene.render.resolution_y = res_y
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.render.image_settings.file_format = "PNG"

def ensure_nodes(db):
    if getattr(db, "node_tree", None) is None:
        db.use_nodes = True
    return db.node_tree

def set_bsdf(bsdf, **kw):
    for k, v in kw.items():
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v

def make_pbr_mat(name, base_rgba, metallic=0.1, roughness=0.35, coat=0.0, em_rgba=None, em_str=0.0):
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
        }
        if em_rgba and em_str > 0:
            kw["Emission Color"] = em_rgba
            kw["Emission"] = em_rgba
            kw["Emission Strength"] = em_str
        set_bsdf(b, **kw)
    return m

# --- Real Poly Haven CC0 Studio HDRI World ---
world = scene.world or bpy.data.worlds.new("V104RealHDRIWorld")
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
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(35.0))
        env = wn.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri_path, check_existing=True)
        wl.new(tc.outputs["Generated"], mp.inputs["Vector"])
        wl.new(mp.outputs["Vector"], env.inputs["Vector"])
        wl.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.95
    except Exception:
        bg.inputs["Color"].default_value = (0.08, 0.09, 0.13, 1.0)
        bg.inputs["Strength"].default_value = 0.85
else:
    bg.inputs["Color"].default_value = (0.08, 0.09, 0.13, 1.0)
    bg.inputs["Strength"].default_value = 0.85
wl.new(bg.outputs["Background"], w_out.inputs["Surface"])

# --- 360° Seamless Curved Infinity Cyclorama Studio Bowl ---
def build_infinity_cyclorama(name, wall_color):
    profile = [(2.0, 0.0), (4.0, 0.0), (5.5, 0.0)]
    cove_steps = 12
    cove_r = 6.5
    for k in range(1, cove_steps + 1):
        th = (k / float(cove_steps)) * (math.pi * 0.5)
        profile.append((5.5 + cove_r * math.sin(th), cove_r * (1.0 - math.cos(th))))
    profile.append((12.0, 24.0))

    segs = 72
    verts = [(0.0, 0.0, 0.0)]
    for r, z in profile:
        for s in range(segs):
            a = (s / float(segs)) * math.pi * 2.0
            verts.append((r * math.cos(a), r * math.sin(a), z))

    faces = []
    for s in range(segs):
        s_next = (s + 1) % segs
        faces.append((0, 1 + s, 1 + s_next))
    for ri in range(len(profile) - 1):
        b0 = 1 + ri * segs
        b1 = 1 + (ri + 1) * segs
        for s in range(segs):
            s_next = (s + 1) % segs
            faces.append((b0 + s, b1 + s, b1 + s_next, b0 + s_next))

    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(make_pbr_mat(
        "SeamlessStudioBackdrop",
        (wall_color[0], wall_color[1], wall_color[2], 1.0),
        metallic=0.04, roughness=0.42, coat=0.12,
    ))
    return obj

build_infinity_cyclorama("InfinityCyclorama", wall_rgb)

def _bevel_smooth(obj, width=0.02, segs=2):
    try:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = width
        mod.segments = segs
        if obj.data and hasattr(obj.data, "polygons"):
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
            obj.data.update()
    except Exception:
        pass

# --- Portrait-Proportioned Photorealistic Multi-Part PBR Assemblies ---
def build_procedural_assembly(kind, parent_root):
    gold = make_pbr_mat("KaptonGold", (0.94, 0.65, 0.16, 1.0), metallic=0.92, roughness=0.22, coat=0.25)
    titanium = make_pbr_mat("BrushedTitanium", (0.14, 0.17, 0.22, 1.0), metallic=0.88, roughness=0.26)
    graphite = make_pbr_mat("AnodizedGraphite", (0.06, 0.07, 0.10, 1.0), metallic=0.80, roughness=0.32)
    mirror = make_pbr_mat("AluminizedMirror", (0.94, 0.96, 1.0, 1.0), metallic=0.98, roughness=0.05, coat=0.6)
    solar = make_pbr_mat("DeepSolarCell", (0.04, 0.11, 0.26, 1.0), metallic=0.72, roughness=0.16, coat=0.75)
    em_rim = make_pbr_mat("CoreEmitter", (*rim_rgb, 1.0), metallic=0.2, roughness=0.15, em_rgba=(*rim_rgb, 1.0), em_str=5.5)
    em_fill = make_pbr_mat("SubEmitter", (*fill_rgb, 1.0), metallic=0.2, roughness=0.15, em_rgba=(*fill_rgb, 1.0), em_str=4.5)
    dark_glass = make_pbr_mat("SmokedGlass", (0.05, 0.08, 0.13, 1.0), metallic=0.15, roughness=0.07, coat=0.92)

    def add_part(obj, mat, bev=0.015, layer_z=0.0):
        obj.parent = parent_root
        obj.data.materials.append(mat)
        obj["cutaway_z"] = float(layer_z)
        if bev > 0:
            _bevel_smooth(obj, width=bev, segs=2)
        return obj

    if kind == "space_telescope":
        # Portrait-proportioned NASA Observatory: fits 100% inside 9:16 with rich mechanical detail!
        # Lower Avionics & Propulsion Bus (Gold Kapton Thermal Shroud)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.68, depth=0.46, location=(0, 0, 0.42))
        add_part(bpy.context.active_object, gold, 0.02, layer_z=-0.22)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.58, depth=0.14, location=(0, 0, 0.12))
        add_part(bpy.context.active_object, graphite, 0.015, layer_z=-0.30)
        # Main Optical Barrel + 3 Machined Baffle Rings + Aperture Rim
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.58, depth=1.68, location=(0, 0, 1.52))
        add_part(bpy.context.active_object, titanium, 0.02, layer_z=0.06)
        for rz in (0.98, 1.52, 2.06, 2.34):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.60, minor_radius=0.032, major_segments=48, minor_segments=12, location=(0, 0, rz))
            add_part(bpy.context.active_object, gold if rz > 2.2 else graphite, 0.0, layer_z=0.06)
        # Internal Primary Mirror + Glowing Focal-Plane Sensor Array (exposed cleanly on vertical cutaway!)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.50, depth=0.10, location=(0, 0, 0.88))
        add_part(bpy.context.active_object, mirror, 0.012, layer_z=-0.04)
        for ix in (-0.20, 0.0, 0.20):
            for iy in (-0.20, 0.0, 0.20):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ix, iy, 0.72), scale=(0.14, 0.14, 0.05))
                add_part(bpy.context.active_object, em_rim if (ix == 0 or iy == 0) else em_fill, 0.006, layer_z=-0.12)
        # Secondary Optics Crown + 4 Diagonal Spider Struts (grouped cleanly at top layer!)
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.22, depth=0.16, location=(0, 0, 2.74))
        add_part(bpy.context.active_object, gold, 0.015, layer_z=0.34)
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.16, depth=0.05, location=(0, 0, 2.64))
        add_part(bpy.context.active_object, mirror, 0.0, layer_z=0.34)
        for i in range(4):
            a = i * (math.pi * 0.5) + math.pi * 0.25
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.022, depth=0.52, location=(math.cos(a) * 0.36, math.sin(a) * 0.36, 2.52), rotation=(0.45 * math.sin(a), -0.45 * math.cos(a), 0))
            add_part(bpy.context.active_object, titanium, 0.0, layer_z=0.34)
        # Compact Angled Solar Wings (100% visible inside 9:16 portrait frame!)
        for side in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.035, depth=0.32, location=(side * 0.72, 0.0, 1.38), rotation=(0, math.pi * 0.5, 0))
            add_part(bpy.context.active_object, gold, 0.0, layer_z=0.06)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.12, 0.0, 1.38), rotation=(0.42, 0.0, 0.0), scale=(0.66, 0.44, 0.04))
            add_part(bpy.context.active_object, solar, 0.01, layer_z=0.06)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.12, 0.0, 1.38), rotation=(0.42, 0.0, 0.0), scale=(0.69, 0.47, 0.018))
            add_part(bpy.context.active_object, gold, 0.005, layer_z=0.06)

    elif kind == "cosmos_galaxy":
        # Glossy Exoplanet with Orbital Rings + Specular Glint Core + Gimbal Base
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.68, location=(0, 0, 1.48))
        add_part(bpy.context.active_object, solar, 0.0, layer_z=0.08)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=18, radius=0.42, location=(0, 0, 1.48))
        add_part(bpy.context.active_object, em_rim, 0.0, layer_z=-0.12)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.12, minor_radius=0.042, major_segments=72, minor_segments=16, location=(0, 0, 1.48), rotation=(0.48, 0.22, 0))
        add_part(bpy.context.active_object, gold, 0.0, layer_z=0.22)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.42, minor_radius=0.025, major_segments=72, minor_segments=16, location=(0, 0, 1.48), rotation=(-0.38, 0.42, 0.2))
        add_part(bpy.context.active_object, titanium, 0.0, layer_z=-0.16)
        for i, (rad, ang, sz, m) in enumerate(((1.12, 0.9, 0.18, mirror), (1.42, 3.4, 0.22, dark_glass), (1.25, 5.2, 0.15, em_fill))):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=sz, location=(math.cos(ang) * rad, math.sin(ang) * rad, 1.48 + (i - 1) * 0.34))
            add_part(bpy.context.active_object, m, 0.0, layer_z=(i - 1) * 0.18)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.86, depth=0.14, location=(0, 0, 0.12))
        add_part(bpy.context.active_object, titanium, 0.02, layer_z=-0.26)

    elif kind == "silicon_chip":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.18), scale=(1.9, 1.9, 0.16))
        add_part(bpy.context.active_object, solar, 0.02, layer_z=-0.22)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.44), scale=(1.18, 1.18, 0.22))
        add_part(bpy.context.active_object, titanium, 0.022, layer_z=0.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.62), scale=(0.74, 0.74, 0.08))
        add_part(bpy.context.active_object, em_rim, 0.01, layer_z=0.16)
        for x in (-0.56, -0.28, 0.0, 0.28, 0.56):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, 0, 1.10), scale=(0.10, 1.32, 0.52))
            add_part(bpy.context.active_object, mirror, 0.012, layer_z=0.34)
        for px in (-0.76, -0.26, 0.26, 0.76):
            for py in (-0.76, 0.76):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, 0.32), scale=(0.15, 0.15, 0.14))
                add_part(bpy.context.active_object, gold, 0.01, layer_z=-0.10)

    elif kind == "bio_helix":
        for i in range(12):
            z = 0.34 + i * 0.22
            a = i * 0.52
            x, y = math.cos(a) * 0.54, math.sin(a) * 0.54
            lz = (i - 5.5) * 0.045
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.10, location=(x, y, z))
            add_part(bpy.context.active_object, em_rim, 0.0, layer_z=lz)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.10, location=(-x, -y, z))
            add_part(bpy.context.active_object, em_fill, 0.0, layer_z=lz)
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.030, depth=1.04, location=(0, 0, z), rotation=(0, math.pi / 2, a))
            add_part(bpy.context.active_object, mirror, 0.0, layer_z=lz)

    else:  # economy_towers
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.08), scale=(2.1, 2.1, 0.14))
        add_part(bpy.context.active_object, titanium, 0.02, layer_z=-0.20)
        heights = (0.62, 1.02, 1.44, 0.88, 1.58, 2.08, 1.12, 1.76, 2.38)
        for idx, h in enumerate(heights):
            cx = ((idx % 3) - 1) * 0.60
            cy = ((idx // 3) - 1) * 0.60
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, 0.15 + h * 0.5), scale=(0.42, 0.42, h))
            add_part(bpy.context.active_object, dark_glass if idx < 7 else gold, 0.016, layer_z=0.05 + idx * 0.03)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, 0.16 + h), scale=(0.43, 0.43, 0.04))
            add_part(bpy.context.active_object, em_rim if idx >= 7 else em_fill, 0.008, layer_z=0.14 + idx * 0.03)

def collect_meshes(parent_obj):
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        cur = o
        while cur is not None:
            if cur == parent_obj:
                out.append(o)
                break
            cur = cur.parent
    return out

# --- Load Real .GLB Safely (Auto-Fallback to Procedural Assembly if Import Fails or Empty!) ---
root = bpy.data.objects.new("ModelRoot", None)
scene.collection.objects.link(root)
used_glb = False

if glb_path and os.path.isfile(glb_path):
    try:
        before_objs = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        imported = [o for o in bpy.data.objects if o not in before_objs]
        raw_meshes = [o for o in imported if o.type == "MESH"]
        if raw_meshes:
            top_objs = [o for o in imported if o.parent is None]
            for o in top_objs:
                o.parent = root
            if len(raw_meshes) < 5:
                for o in list(raw_meshes):
                    if len(o.material_slots) >= 2:
                        try:
                            if o.data.users > 1:
                                o.data = o.data.copy()
                            bpy.ops.object.select_all(action="DESELECT")
                            o.select_set(True)
                            bpy.context.view_layer.objects.active = o
                            bpy.ops.object.mode_set(mode="EDIT")
                            bpy.ops.mesh.select_all(action="SELECT")
                            bpy.ops.mesh.separate(type="MATERIAL")
                            bpy.ops.object.mode_set(mode="OBJECT")
                        except Exception:
                            try:
                                bpy.ops.object.mode_set(mode="OBJECT")
                            except Exception:
                                pass
            used_glb = True
    except Exception as exc:
        print(f"[V10.4-BLENDER] GLB import fallback -> {exc}", flush=True)

mesh_objs = collect_meshes(root)
if not mesh_objs:
    build_procedural_assembly(proc_kind, root)
    mesh_objs = collect_meshes(root)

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
model_h = max(0.5, mx3.z - mn3.z)

s1_end = int(total_frames * 0.34)
s2_end = int(total_frames * 0.80)
for fr, deg in ((1, -16.0), (s1_end, 10.0), (s1_end + 1, 16.0), (s2_end, 44.0), (s2_end + 1, 48.0), (total_frames, 70.0)):
    root.rotation_euler.z = math.radians(deg)
    root.keyframe_insert(data_path="rotation_euler", index=2, frame=fr)

# Clean CAD-Style Vertical-Axis Exploded Cutaway (never detaches struts sideways!)
for idx, o in enumerate(mesh_objs):
    base_loc = o.location.copy()
    obj_ctr = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8.0
    if "cutaway_z" in o:
        w_shift = Vector((0.0, 0.0, float(o["cutaway_z"])))
    else:
        w_dir = obj_ctr - model_ctr
        if w_dir.length < 0.06:
            ang = idx * 2.1
            w_dir = Vector((math.cos(ang) * 0.3, math.sin(ang) * 0.3, 0.35))
        w_shift = Vector((w_dir.x * 0.14, w_dir.y * 0.14, (0.24 if obj_ctr.z >= model_ctr.z else -0.06)))
    l_shift = (o.parent.matrix_world.inverted().to_3x3() @ w_shift) if o.parent else w_shift
    if l_shift.length > 0.40:
        l_shift = l_shift.normalized() * 0.40
    mid_in = s1_end + 8
    mid_hold = s2_end - 4
    snap_done = min(total_frames - 2, s2_end + 8)
    for fr, mult in ((1, 0.0), (s1_end, 0.0), (mid_in, 1.0), (mid_hold, 1.0), (snap_done, 0.0), (total_frames, 0.0)):
        o.location = base_loc + (l_shift * mult)
        o.keyframe_insert(data_path="location", frame=fr)

# Surface-Snapped 3D Anchors (`closest_point_on_mesh`)
def snap_local_to_surface(m_obj, local_pt):
    try:
        if m_obj.data and len(m_obj.data.polygons) > 0:
            ok, hit_loc, _norm, _fidx = m_obj.closest_point_on_mesh(local_pt)
            if ok:
                return hit_loc
    except Exception:
        pass
    return local_pt

sorted_by_z = sorted(
    mesh_objs,
    key=lambda o: (sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8.0).z,
    reverse=True,
)
anchors = []
if len(sorted_by_z) >= 3:
    picks = [sorted_by_z[0], sorted_by_z[len(sorted_by_z) // 2], sorted_by_z[-1]]
    for i, m_obj in enumerate(picks):
        e = bpy.data.objects.new(f"CalloutAnchor_{i}", None)
        scene.collection.objects.link(e)
        e.parent = m_obj
        loc_ctr = sum((Vector(c) for c in m_obj.bound_box), Vector()) / 8.0
        probe = loc_ctr + Vector((0.22 if i % 2 == 1 else -0.22, -0.30, 0.0))
        e.location = snap_local_to_surface(m_obj, probe)
        anchors.append(e)
else:
    top_mesh = sorted_by_z[0]
    bot_mesh = sorted_by_z[-1]
    specs = [(top_mesh, 0.78, -0.3), (top_mesh, 0.44, 0.35), (bot_mesh, 0.42, -0.45)]
    for i, (m_obj, z_frac, x_bias) in enumerate(specs):
        e = bpy.data.objects.new(f"CalloutAnchor_{i}", None)
        scene.collection.objects.link(e)
        e.parent = m_obj
        bxs = [Vector(c) for c in m_obj.bound_box]
        b_min = Vector((min(v.x for v in bxs), min(v.y for v in bxs), min(v.z for v in bxs)))
        b_max = Vector((max(v.x for v in bxs), max(v.y for v in bxs), max(v.z for v in bxs)))
        probe = Vector((
            (b_min.x + b_max.x) * 0.5 + (b_max.x - b_min.x) * x_bias,
            b_min.y - (b_max.y - b_min.y) * 0.15,
            b_min.z + (b_max.z - b_min.z) * z_frac,
        ))
        e.location = snap_local_to_surface(m_obj, probe)
        anchors.append(e)

# Studio 3-Point Architectural Lighting + Soft Cyclorama Wall Halo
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

add_softbox("HeroKey", (4.2, -3.8, 4.6), model_ctr, 340.0, (3.6, 3.6), (1.0, 0.97, 0.92))
add_softbox("SculptRim", (-3.8, 4.0, 3.2), model_ctr, 520.0, (2.4, 3.4), rim_rgb)
add_softbox("SoftFill", (-4.4, -2.8, 2.4), model_ctr, 160.0, (4.2, 3.0), fill_rgb)
add_softbox("WallHalo", (0.0, 3.2, 2.2), (0.0, 9.5, 2.2), 240.0, (4.5, 3.2), rim_rgb)

# 3 Clean Cinema Cameras (Pull back slightly so 9:16 margins stay spacious & clean!)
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

cutaway_aim = Vector((model_ctr.x, model_ctr.y, model_ctr.z + model_h * 0.05))
cam1 = make_cam("Cam1_HeroReveal", model_ctr, 42.0, 3.2, [
    (1, -22.0, -6.4, 0.30),
    (s1_end, -4.0, -5.5, 0.50),
])
cam2 = make_cam("Cam2_CutawayDetail", cutaway_aim, 45.0, 3.2, [
    (s1_end + 1, 18.0, -6.2, 0.72),
    ((s1_end + s2_end) // 2, 34.0, -5.8, 0.85),
    (s2_end, 50.0, -6.1, 0.68),
])
cam3 = make_cam("Cam3_Reassemble", model_ctr, 44.0, 3.5, [
    (s2_end + 1, -12.0, -5.5, 0.50),
    (total_frames, 12.0, -6.4, 0.75),
])

# Export 3D->2D surface-snapped tracks + subject bbox BEFORE rendering!
tracks = {}
bboxes = {}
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
        if xs and ys:
            bboxes[str(fr)] = [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)]
        else:
            bboxes[str(fr)] = [0.3, 0.25, 0.7, 0.75]

with open(os.path.join(out_dir, "callout_tracks.json"), "w", encoding="utf-8") as tf:
    json.dump({"s1_end": s1_end, "s2_end": s2_end, "total_frames": total_frames, "used_glb": used_glb, "tracks": tracks, "bboxes": bboxes}, tf, indent=2)

if cfg.get("preview_only"):
    scene.cycles.samples = max(10, samples)
    scene.camera = cam2
    scene.frame_set((s1_end + s2_end) // 2)
    scene.render.filepath = os.path.join(out_dir, "shot2_cutaway.png")
    bpy.ops.render.render(write_still=True)
    print("[V10.4-BLENDER] PREVIEW_READY", flush=True)
    sys.exit(0)

scene.cycles.samples = samples
for cam, sf, ef in shot_map:
    scene.camera = cam
    scene.frame_start = sf
    scene.frame_end = ef
    scene.render.filepath = os.path.join(frames_dir, "frame_")
    bpy.ops.render.render(animation=True)
print("[V10.4-BLENDER] SEQUENCE_READY", flush=True)
'''


def _load_studio_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        ROOT_DIR / "external_kits" / "claude-animation-skills" / "fonts" / "archivo-black-400-normal.ttf",
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _composite_tracked_callouts(
    work_dir: Path,
    title: str,
    eyebrow: str,
    labels: List[str],
    palette: Dict,
    hold_extra_frames: int = 30,
) -> int:
    raw_dir = work_dir / "frames_raw"
    out_dir = work_dir / "frames_final"
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = sorted(raw_dir.glob("frame_*.png"))
    if not frames:
        return 0

    tr_file = work_dir / "callout_tracks.json"
    if tr_file.is_file():
        tr_data = json.loads(tr_file.read_text(encoding="utf-8"))
        s1_end = int(tr_data.get("s1_end", int(len(frames) * 0.34)))
        s2_end = int(tr_data.get("s2_end", int(len(frames) * 0.80)))
        tracks = tr_data.get("tracks") or {}
        bboxes = tr_data.get("bboxes") or {}
    else:
        s1_end = int(len(frames) * 0.34)
        s2_end = int(len(frames) * 0.80)
        tracks = {}
        bboxes = {}

    f_eyebrow = _load_studio_font(22, True)
    f_title = _load_studio_font(42, True)
    f_label = _load_studio_font(22, True)

    acc = tuple(palette["accent_255"])
    sec = tuple(palette["sec_255"])
    lbls = (list(labels) + ["PRIMARY ASSEMBLY", "INTERNAL CORE", "STRUCTURAL BASE"])[:3]

    dock_specs = [
        {"pref_side": "left",  "y_offset": -125, "color": acc, "delay": 3},
        {"pref_side": "right", "y_offset": -45,  "color": sec, "delay": 8},
        {"pref_side": "left",  "y_offset": 90,   "color": acc, "delay": 13},
    ]

    last_clean_rgba: Optional[Image.Image] = None
    for idx, fp in enumerate(frames, 1):
        im = Image.open(fp).convert("RGBA").resize((1080, 1920), Image.Resampling.LANCZOS)
        im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=85, threshold=2))
        last_clean_rgba = im.copy()
        ov = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)

        if idx <= s1_end + 2:
            fade_in = _ease_out_cubic(idx / 7.0)
            fade_out = 1.0 if idx <= s1_end - 4 else max(0.0, (s1_end + 2 - idx) / 6.0)
            ha = int(255 * fade_in * fade_out)
            if ha > 6:
                dr.rounded_rectangle([52, 96, 395, 144], radius=24, fill=(10, 13, 22, int(210 * ha / 255)), outline=(*acc, ha), width=2)
                dr.ellipse([72, 114, 86, 128], fill=(*acc, ha))
                dr.text((98, 108), eyebrow[:24].upper(), font=f_eyebrow, fill=(*acc, ha))
                dr.text((54, 160), title[:30].upper(), font=f_title, fill=(248, 250, 252, ha))

        if (s1_end + 2) <= idx <= s2_end:
            pts = tracks.get(str(idx)) or [[0.48, 0.34], [0.52, 0.50], [0.48, 0.68]]
            bb = bboxes.get(str(idx)) or [0.32, 0.22, 0.68, 0.80]
            sub_left_px = int(bb[0] * 1080)
            sub_right_px = int(bb[2] * 1080)
            fade_out = 1.0 if idx <= s2_end - 5 else max(0.0, (s2_end - idx) / 5.0)
            used_ys: List[int] = []

            for i in range(min(3, len(pts))):
                dock = dock_specs[i]
                p = _ease_out_cubic((idx - (s1_end + dock["delay"])) / 7.0) * fade_out
                if p <= 0.02:
                    continue
                ax = max(120, min(960, int(pts[i][0] * 1080)))
                ay = max(210, min(1540, int(pts[i][1] * 1920)))

                card_w = 376
                side = dock["pref_side"]
                if side == "right" and (1044 - sub_right_px) < 260 and sub_left_px > (1044 - sub_right_px) + 70:
                    side = "left"
                elif side == "left" and sub_left_px < 260 and (1044 - sub_right_px) > sub_left_px + 70:
                    side = "right"

                x1 = 36 if side == "left" else (1044 - card_w)
                x2 = x1 + card_w
                by = max(165, min(1460, ay + dock["y_offset"]))
                for py_prev in used_ys:
                    if abs(by - py_prev) < 92:
                        by = min(1480, py_prev + 96)
                used_ys.append(by)

                r, g, b = dock["color"]
                al = int(242 * p)
                y1, y2 = by, by + 62
                attach_x = x2 if side == "left" else x1
                attach_y = (y1 + y2) // 2

                elbow_x = attach_x + (32 if side == "left" else -32)
                t_line = min(1.0, p * 1.35)
                cx = int(ax + (elbow_x - ax) * t_line)
                cy = int(ay + (attach_y - ay) * t_line)

                pulse = 11 + int(math.sin(idx * 0.45) * 3)
                dr.ellipse([ax - pulse, ay - pulse, ax + pulse, ay + pulse], outline=(r, g, b, int(180 * p)), width=2)
                dr.ellipse([ax - 5, ay - 5, ax + 5, ay + 5], fill=(255, 255, 255, al))
                dr.line([(ax, ay), (cx, cy)], fill=(r, g, b, al), width=3)
                if t_line > 0.72:
                    dr.line([(elbow_x, attach_y), (attach_x, attach_y)], fill=(r, g, b, al), width=3)

                if p > 0.28:
                    ba = int(228 * min(1.0, (p - 0.28) / 0.72))
                    dr.rounded_rectangle([x1, y1, x2, y2], radius=11, fill=(10, 14, 24, ba), outline=(255, 255, 255, int(ba * 0.24)), width=2)
                    bar_x1 = x1 if side == "left" else x2 - 7
                    dr.rounded_rectangle([bar_x1, y1 + 4, bar_x1 + 7, y2 - 4], radius=3, fill=(r, g, b, ba))
                    dr.text((x1 + 18, y1 + 19), lbls[i][:22].upper(), font=f_label, fill=(248, 250, 252, ba))

        if idx in (s1_end + 1, s2_end + 1):
            dr.rectangle([0, 0, 1080, 1920], fill=(255, 255, 255, 26))

        comp = Image.alpha_composite(im, ov).convert("RGB")
        comp.save(out_dir / f"frame_{idx:04d}.png", "PNG")

    total_written = len(frames)
    if last_clean_rgba is not None and hold_extra_frames > 0:
        base_rgb = last_clean_rgba.convert("RGB")
        for k in range(1, hold_extra_frames + 1):
            z = 1.0 + 0.042 * (k / float(hold_extra_frames))
            cw, ch = int(1080 / z), int(1920 / z)
            x0, y0 = (1080 - cw) // 2, (1920 - ch) // 2
            zoomed = base_rgb.crop((x0, y0, x0 + cw, y0 + ch)).resize((1080, 1920), Image.Resampling.LANCZOS)
            total_written += 1
            zoomed.save(out_dir / f"frame_{total_written:04d}.png", "PNG")

    return total_written


def render_blender_3d_beat(
    glb_path: Optional[Path],
    out_mp4: Path,
    title: str,
    eyebrow: str = "3D CUTAWAY",
    labels: Optional[List[str]] = None,
    theme_name: str = "cosmos_gold",
    procedural_kind: str = "space_telescope",
    duration_sec: float = 4.0,
    samples: int = 8,
    preview_only: bool = False,
) -> Tuple[bool, str]:
    """Crash-proof universal Cycles renderer: NEVER raises unhandled exceptions into parent pipeline."""
    work_dir: Optional[Path] = None
    try:
        blender = find_blender_executable()
        if not blender:
            return False, "blender_not_installed"

        use_glb = bool(glb_path and Path(glb_path).is_file())
        work_dir = out_mp4.parent / f"_b104_{out_mp4.stem}"
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        hdri = ensure_studio_hdri("studio_small_09")
        pal = STUDIO_PALETTES.get(theme_name, STUDIO_PALETTES["cosmos_gold"])
        fps = 15
        total_frames = max(45, int(round(duration_sec * fps)))  # 60 frames @ 15fps = 4.0s (+ 30 hold = 6.0s)

        cfg_path = work_dir / "job.json"
        worker_path = work_dir / "worker.py"
        cfg_path.write_text(json.dumps({
            "glb_path": str(Path(glb_path).resolve()) if use_glb else "",
            "procedural_kind": procedural_kind,
            "out_dir": str(work_dir.resolve()),
            "hdri_path": str(hdri.resolve()) if hdri else "",
            "total_frames": total_frames,
            "fps": fps,
            "samples": samples,
            "res_x": 480,
            "res_y": 854,
            "wall_rgb": list(pal["wall_rgb"]),
            "rim_rgb": list(pal["rim_rgb"]),
            "fill_rgb": list(pal["fill_rgb"]),
            "preview_only": preview_only,
        }, indent=2), encoding="utf-8")
        worker_path.write_text(_BLENDER_WORKER_CODE, encoding="utf-8")

        # CRITICAL: `--python-exit-code 1` ensures Blender NEVER returns 0 on a Python traceback!
        r = subprocess.run(
            [blender, "--background", "--python-exit-code", "1", "--python", str(worker_path), "--", str(cfg_path)],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if r.returncode != 0:
            tail = "\n".join([ln for ln in (r.stderr + "\n" + r.stdout).splitlines() if ln.strip()][-10:])
            print(f"  [V10.4-Blender ERR rc={r.returncode}]\n{tail}", flush=True)
            return False, f"blender_rc_{r.returncode}"

        if preview_only:
            st_p = work_dir / "shot2_cutaway.png"
            if st_p.is_file():
                shutil.copy2(st_p, out_mp4.parent / f"{out_mp4.stem}_preview.png")
                return True, f"v104_preview_ok({'glb' if use_glb else procedural_kind},hdri={bool(hdri)})"
            return False, "preview_png_missing"

        n_fr = _composite_tracked_callouts(work_dir, title, eyebrow, labels or [], pal, hold_extra_frames=30)
        if n_fr < 36:
            tail = "\n".join([ln for ln in (r.stderr + "\n" + r.stdout).splitlines() if ln.strip()][-8:])
            print(f"  [V10.4-Blender LOW FRAMES ({n_fr})]\n{tail}", flush=True)
            return False, f"too_few_frames({n_fr})"

        ff = _find_ffmpeg() or "ffmpeg"
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        enc = subprocess.run([
            ff, "-y", "-framerate", str(fps),
            "-i", str(work_dir / "frames_final" / "frame_%04d.png"),
            "-vf", "eq=contrast=1.04:saturation=1.06,vignette=PI/5.5,format=yuv420p",
            "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ], capture_output=True, text=True, timeout=120)

        shutil.rmtree(work_dir, ignore_errors=True)
        if enc.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 60_000:
            tag = "glb" if use_glb else procedural_kind
            return True, f"v104_cycles({tag},{theme_name},hdri={bool(hdri)})"
        return False, f"ffmpeg_fail:{(enc.stderr or '')[-140:]}"
    except Exception as exc:
        print(f"  [V10.4-Blender SAFE CATCH] {type(exc).__name__}: {exc}", flush=True)
        return False, f"exc:{type(exc).__name__}"