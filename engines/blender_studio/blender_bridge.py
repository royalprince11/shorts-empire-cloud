"""
Blender 3D Documentary Engine Bridge (engines/blender_studio/).
Strict OpenBot 3D Rules:
- One asset at a time, reusable hero .glb character model
- Fast EEVEE rendering for background shots; Cycles reserved for hero shots or Kaggle offload
- Pipes rendered frames directly into FFmpeg (libx264, yuv420p)
- Never paints text inside 3D geometry (screen graphics & typography added in Video Editor)
- HONESTY RULE: If Blender / blender_mcp is not installed, accurately reports missing status
  and never fakes 3D with 2D static templates.
"""
import os
import sys
import json
import socket
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

BLENDER_STUDIO_DIR = Path(__file__).resolve().parent
BLENDER_MCP_PORT = 9876


class BlenderStudioBridge:
    """Interface to Blender 3D runtime and blender_mcp socket server."""

    @classmethod
    def find_blender_binary(cls) -> Optional[Path]:
        """Locates Blender executable on Windows or Linux."""
        which_bin = shutil.which("blender")
        if which_bin:
            return Path(which_bin)

        # Standard Windows installation paths
        base_paths = [
            Path("C:/Program Files/Blender Foundation"),
            Path("C:/Program Files (x86)/Blender Foundation"),
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Blender Foundation",
        ]
        for bp in base_paths:
            if bp.exists():
                for sub in sorted(bp.iterdir(), reverse=True):
                    exe = sub / "blender.exe"
                    if exe.exists():
                        return exe
        return None

    @classmethod
    def check_mcp_socket(cls, host: str = "127.0.0.1", port: int = BLENDER_MCP_PORT, timeout: float = 1.0) -> bool:
        """Probes if blender_mcp socket server is actively listening on port 9876."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False

    @classmethod
    def get_status(cls) -> Dict[str, Any]:
        """Returns honest, transparent status of the 3D Blender Engine."""
        blender_bin = cls.find_blender_binary()
        is_installed = blender_bin is not None
        mcp_connected = cls.check_mcp_socket()

        if not is_installed:
            status_text = "MISSING"
            message = "Blender is not installed on this PC. (Download from blender.org or offload 3D to Kaggle/Cloud)."
        elif not mcp_connected:
            status_text = "INSTALLED_OFFLINE"
            message = f"Blender binary found at {blender_bin}, but blender_mcp is not running on port {BLENDER_MCP_PORT}."
        else:
            status_text = "READY"
            message = f"Blender binary ready at {blender_bin} with blender_mcp active on port {BLENDER_MCP_PORT}."

        return {
            "engine": "blender_studio",
            "installed": is_installed,
            "binary_path": str(blender_bin) if blender_bin else None,
            "mcp_port": BLENDER_MCP_PORT,
            "mcp_active": mcp_connected,
            "status": status_text,
            "message": message
        }

    @classmethod
    def run_cube_test(cls, output_dir: Path) -> Dict[str, Any]:
        """
        Executes a live cube-render connection test if Blender is installed.
        Refuses to fake results if Blender is not installed.
        """
        status = cls.get_status()
        if not status["installed"]:
            return {
                "success": False,
                "error": "Honesty Rule: Blender binary is not installed on the system. Cannot run cube render test.",
                "status": status
            }

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        cube_script = BLENDER_STUDIO_DIR / "test_cube.py"
        output_image = output_dir / "cube_test.png"

        script_content = f"""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))
light_data = bpy.data.lights.new(name="Sun", type='SUN')
light_object = bpy.data.objects.new(name="Sun", object_data=light_data)
bpy.context.collection.objects.link(light_object)
light_object.location = (5, 5, 10)
cam_data = bpy.data.cameras.new(name="Camera")
cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (4, -4, 3)
cam_obj.rotation_euler = (1.1, 0, 0.78)
bpy.context.scene.camera = cam_obj
bpy.context.scene.render.resolution_x = 1080
bpy.context.scene.render.resolution_y = 1920
bpy.context.scene.render.engine = 'BLENDER_EEVEE_NEXT' if hasattr(bpy.types, 'RenderSettings') else 'BLENDER_EEVEE'
bpy.context.scene.render.filepath = r"{str(output_image)}"
bpy.ops.render.render(write_still=True)
"""
        with open(cube_script, "w", encoding="utf-8") as f:
            f.write(script_content)

        cmd = [
            str(status["binary_path"]),
            "-b",
            "-P", str(cube_script)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        success = output_image.exists() and output_image.stat().st_size > 5000
        return {
            "success": success,
            "output_image": str(output_image) if success else None,
            "stdout": res.stdout[-400:] if res.stdout else "",
            "stderr": res.stderr[-400:] if res.stderr else ""
        }
