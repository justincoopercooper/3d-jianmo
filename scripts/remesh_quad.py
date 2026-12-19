#!/usr/bin/env python3
"""Local free quad retopology helper for R1 high-poly triangle meshes.

Supports two free engines:
  1. instant-meshes - Open-source Instant Meshes CLI (recommended default: 100% pure quads, single manifold island)
  2. quadriflow     - Blender built-in QuadriFlow Remesh (auto-falls back to instant-meshes if cancelled or quad_ratio < 0.90)

Usage:
  python scripts/remesh_quad.py --input head_raw.glb --output head_quad.fbx --faces 8000
  python scripts/remesh_quad.py --input head_raw.glb --output head_quad.fbx --engine instant-meshes --faces 8000
  python scripts/remesh_quad.py --input head_raw.glb --output head_quad.fbx --engine quadriflow --faces 8000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


BLENDER_WORKER_SCRIPT = r"""
import bpy
import bmesh
import json
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.loads(argv[0])

bpy.ops.wm.read_factory_settings(use_empty=True)

in_path = cfg["input"]
ext = os.path.splitext(in_path)[1].lower()
if ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=in_path)
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=in_path)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=in_path)
elif ext == ".stl":
    bpy.ops.wm.stl_import(filepath=in_path)
else:
    raise RuntimeError(f"Unsupported input format: {ext}")

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise RuntimeError("No mesh objects found in input file.")

bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()

obj = bpy.context.active_object
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

def clear_split_normals_and_smooth(target_obj):
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    target_obj.data.polygons.foreach_set("use_smooth", [True] * len(target_obj.data.polygons))
    target_obj.data.update()

def audit_mesh(target_obj):
    bm = bmesh.new()
    bm.from_mesh(target_obj.data)
    bm.verts.ensure_lookup_table()
    total = len(bm.faces)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    ngons = total - quads - tris
    internal_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    boundary_e = sum(1 for e in bm.edges if e.is_boundary)
    visited = set()
    comps = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        comps += 1
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in visited:
                    visited.add(other.index)
                    stack.append(other)
    verts_n = len(bm.verts)
    bm.free()
    q_ratio = round(quads / max(total, 1), 6)
    return {
        "vertices": verts_n,
        "total_faces": total,
        "quads": quads,
        "tris": tris,
        "ngons": ngons,
        "quad_ratio": q_ratio,
        "connected_components": comps,
        "internal_nonmanifold_edges": internal_nm,
        "boundary_edges": boundary_e,
        "r1_manifold_gate_pass": bool(q_ratio >= 0.90 and comps == 1 and internal_nm == 0),
    }

# Clean up split vertices (common in GLB/glTF exports) before remeshing
mode = cfg["mode"]
if mode in ("quadriflow", "export_obj_only"):
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

if mode == "export_obj_only":
    bpy.ops.wm.obj_export(filepath=cfg["output"], export_selected_objects=True)
    print("RESULT_JSON:" + json.dumps({"exported": cfg["output"]}))
    sys.exit(0)

op_status = None
if mode == "quadriflow":
    if cfg.get("voxel_fix", False):
        obj.data.remesh_voxel_size = float(cfg.get("voxel_size", 0.002))
        bpy.ops.object.voxel_remesh()
    res = bpy.ops.object.quadriflow_remesh(
        target_faces=int(cfg["faces"]),
        use_mesh_symmetry=bool(cfg.get("symmetry", True)),
        use_preserve_sharp=bool(cfg.get("preserve_sharp", False)),
        use_preserve_boundary=bool(cfg.get("preserve_boundary", False)),
        smooth_normals=bool(cfg.get("smooth_normals", True)),
    )
    op_status = list(res)
    clear_split_normals_and_smooth(obj)
    out_path = cfg["output"]
    out_ext = os.path.splitext(out_path)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if out_ext == ".fbx":
        bpy.ops.export_scene.fbx(filepath=out_path, use_selection=True, use_triangles=False)
    elif out_ext == ".obj":
        bpy.ops.wm.obj_export(filepath=out_path, export_selected_objects=True, export_triangulated_mesh=False)
    else:
        raise RuntimeError("Output must be .fbx or .obj to preserve quad topology (do not use .glb).")

if mode in ("quadriflow", "inspect", "convert_to_fbx"):
    if mode == "convert_to_fbx":
        clear_split_normals_and_smooth(obj)
        out_path = cfg["output"]
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=out_path, use_selection=True, use_triangles=False)
    stats = audit_mesh(obj)
    if op_status is not None:
        stats["operator_status"] = op_status
    print("RESULT_JSON:" + json.dumps(stats))
"""


def find_blender(explicit: str | None) -> str:
    if explicit:
        return explicit
    env_val = os.environ.get("BLENDER_EXE") or os.environ.get("BLENDER_PATH")
    if env_val and os.path.isfile(env_val):
        return env_val
    found = shutil.which("blender")
    if found:
        return found
    common_globs = [
        Path("E:/steam/steamapps/common/Blender"),
        Path("C:/Program Files (x86)/Steam/steamapps/common/Blender"),
        Path("D:/SteamLibrary/steamapps/common/Blender"),
        Path("D:/yuri-tools/apps"),
        Path("C:/Program Files/Blender Foundation"),
    ]
    for base in common_globs:
        if base.exists():
            for exe in sorted(base.rglob("blender.exe"), reverse=True):
                return str(exe)
    raise FileNotFoundError("Blender executable not found. Pass --blender or add blender to PATH.")


def find_instant_meshes(explicit: str | None) -> str:
    if explicit:
        return explicit
    for name in ("Instant Meshes.exe", "Instant Meshes", "instant-meshes"):
        found = shutil.which(name)
        if found:
            return found
    fallback = Path("D:/yuri-tools/apps/instant-meshes/Instant Meshes.exe")
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("Instant Meshes executable not found. Pass --instant-meshes or add it to PATH.")


def run_blender_worker(blender_exe: str, cfg: dict) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(BLENDER_WORKER_SCRIPT)
        script_path = tf.name
    try:
        proc = subprocess.run(
            [blender_exe, "--background", "--python", script_path, "--", json.dumps(cfg)],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in proc.stdout.splitlines():
            if line.startswith("RESULT_JSON:"):
                return json.loads(line[len("RESULT_JSON:"):])
        raise RuntimeError(
            f"Blender worker failed (code {proc.returncode}).\nSTDOUT:\n{proc.stdout[-1200:]}\nSTDERR:\n{proc.stderr[-1200:]}"
        )
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)


def run_instant_meshes_pipeline(
    blender_exe: str,
    im_exe: str,
    in_path: Path,
    out_path: Path,
    faces: int,
    dominant: bool,
    smooth: int,
) -> dict:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        obj_in = in_path
        if in_path.suffix.lower() != ".obj":
            obj_in = td_path / "source.obj"
            run_blender_worker(blender_exe, {"mode": "export_obj_only", "input": str(in_path), "output": str(obj_in)})

        obj_out = out_path if out_path.suffix.lower() == ".obj" else td_path / "remeshed.obj"
        # Pure quad mode (default) subdivides intermediate faces ~4x; dominant mode (-D) matches -f directly.
        im_faces = faces if dominant else max(100, faces // 4)
        cmd = [im_exe, "-f", str(im_faces), "-S", str(smooth), "-d"]
        if dominant:
            cmd.append("-D")
        cmd.extend(["-o", str(obj_out), str(obj_in)])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not obj_out.is_file():
            raise RuntimeError(f"Instant Meshes failed (code {proc.returncode}): {proc.stderr[-1000:]}")

        if out_path.suffix.lower() == ".fbx":
            return run_blender_worker(blender_exe, {"mode": "convert_to_fbx", "input": str(obj_out), "output": str(out_path)})
        return run_blender_worker(blender_exe, {"mode": "inspect", "input": str(obj_out)})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Free local quad remesher (Instant Meshes / Blender QuadriFlow).")
    parser.add_argument("--input", "-i", required=True, help="Input mesh (.glb/.gltf/.fbx/.obj/.stl)")
    parser.add_argument("--output", "-o", required=True, help="Output quad mesh (.fbx or .obj; never .glb)")
    parser.add_argument(
        "--engine",
        choices=("auto", "instant-meshes", "quadriflow"),
        default="auto",
        help="Remesh engine: auto/instant-meshes (recommended, 100%% pure quads) or quadriflow (auto-falls back on cancel)",
    )
    parser.add_argument("--faces", "-f", type=int, default=8000, help="Target quad face count (default: 8000)")
    parser.add_argument("--min-quad-ratio", type=float, default=0.90, help="Minimum required quad ratio (default: 0.90)")
    parser.add_argument("--no-fallback", action="store_true", help="Do not fall back to instant-meshes if quadriflow fails")
    parser.add_argument("--no-symmetry", action="store_true", help="Disable mesh symmetry in QuadriFlow")
    parser.add_argument("--voxel-fix", action="store_true", help="Run voxel remesh before QuadriFlow for non-manifold inputs")
    parser.add_argument("--voxel-size", type=float, default=0.002, help="Voxel size when --voxel-fix is enabled")
    parser.add_argument("--dominant", action="store_true", help="Use quad-dominant mode (-D) in Instant Meshes")
    parser.add_argument("--smooth", type=int, default=2, help="Smoothing iterations in Instant Meshes (default: 2)")
    parser.add_argument("--blender", default=None, help="Path to blender executable")
    parser.add_argument("--instant-meshes", default=None, help="Path to Instant Meshes executable")
    args = parser.parse_args()

    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    if not in_path.is_file():
        print(f"ERROR: Input file not found: {in_path}", file=sys.stderr)
        return 1
    if out_path.suffix.lower() not in (".fbx", ".obj"):
        print("ERROR: Output must be .fbx or .obj to preserve quad topology (GLB forces triangulation).", file=sys.stderr)
        return 1
    out_path.parent.mkdir(parents=True, exist_ok=True)

    blender_exe = find_blender(args.blender)
    engine_used = "instant-meshes" if args.engine in ("auto", "instant-meshes") else "quadriflow"
    fallback_note = None

    if engine_used == "quadriflow":
        stats = run_blender_worker(
            blender_exe,
            {
                "mode": "quadriflow",
                "input": str(in_path),
                "output": str(out_path),
                "faces": args.faces,
                "symmetry": not args.no_symmetry,
                "voxel_fix": args.voxel_fix,
                "voxel_size": args.voxel_size,
                "smooth_normals": True,
            },
        )
        if stats.get("quad_ratio", 0.0) < args.min_quad_ratio:
            if args.no_fallback:
                print(
                    f"ERROR: QuadriFlow produced quad_ratio={stats.get('quad_ratio')} (< {args.min_quad_ratio}), "
                    f"status={stats.get('operator_status')}. Re-run with --engine instant-meshes.",
                    file=sys.stderr,
                )
                return 2
            fallback_note = f"quadriflow returned quad_ratio={stats.get('quad_ratio')} (status={stats.get('operator_status')}); fell back to instant-meshes"
            engine_used = "instant-meshes"
            im_exe = find_instant_meshes(args.instant_meshes)
            stats = run_instant_meshes_pipeline(
                blender_exe, im_exe, in_path, out_path, args.faces, args.dominant, args.smooth
            )
    else:
        im_exe = find_instant_meshes(args.instant_meshes)
        stats = run_instant_meshes_pipeline(
            blender_exe, im_exe, in_path, out_path, args.faces, args.dominant, args.smooth
        )

    if stats.get("quad_ratio", 0.0) < args.min_quad_ratio:
        print(
            f"ERROR: Remeshed output failed quad gate: quad_ratio={stats.get('quad_ratio')} < {args.min_quad_ratio}",
            file=sys.stderr,
        )
        return 2

    result = {
        "engine_requested": args.engine,
        "engine_used": engine_used,
        "input": str(in_path),
        "input_sha256": sha256_file(in_path),
        "output": str(out_path),
        "output_sha256": sha256_file(out_path),
        "target_faces": args.faces,
        **stats,
    }
    if fallback_note:
        result["fallback_note"] = fallback_note
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
