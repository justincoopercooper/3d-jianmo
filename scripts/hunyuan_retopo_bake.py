#!/usr/bin/env python3
"""Hunyuan 3D Textured GLB -> Local Instant Meshes Quad Retopology -> 2K Cycles Texture Bake.

Replaces Tripo SmartMesh + Tripo Retexture with a 100% free, local Windows pipeline:
  1. Exports high-poly textured GLB geometry to temp OBJ
  2. Runs local Instant Meshes CLI for clean quad retopology (single/clean topology)
  3. Imports both source high-poly (with Hunyuan 2K texture) and quad retopo mesh into Blender
  4. Runs Smart UV Project on the quad mesh and Cycles-bakes DIFFUSE (Color only) at 2048x2048
  5. Applies smooth shading, clears split normals, assigns baked material, and saves .blend + .glb/.fbx + audit JSON

Usage:
  python scripts/hunyuan_retopo_bake.py -i head_textured.glb -o out/head_quad_baked.glb --faces 12000 --tex-size 2048
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


BLENDER_EXPORT_OBJ = r"""
import bpy, sys, json
cfg = json.loads(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=cfg["input"])
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise RuntimeError("No meshes in input GLB")
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.wm.obj_export(filepath=cfg["output"], export_materials=False, export_uv=False, export_normals=True)
print("EXPORT_OK")
"""

BLENDER_BAKE_WORKER = r"""
import bpy, bmesh, json, os, sys
cfg = json.loads(sys.argv[sys.argv.index("--") + 1])

bpy.ops.wm.read_factory_settings(use_empty=True)

# 1. Import high-poly source with materials/textures
bpy.ops.import_scene.gltf(filepath=cfg["source_glb"])
src_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not src_meshes:
    raise RuntimeError("No source meshes")
bpy.ops.object.select_all(action="DESELECT")
for o in src_meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = src_meshes[0]
if len(src_meshes) > 1:
    bpy.ops.object.join()
src_obj = bpy.context.active_object
src_obj.name = "SourceHighPoly"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# 2. Import quad retopologized mesh
bpy.ops.wm.obj_import(filepath=cfg["quad_obj"])
quad_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o != src_obj]
if not quad_objs:
    raise RuntimeError("No quad mesh imported")
quad_obj = quad_objs[0]
quad_obj.name = cfg.get("mesh_name", "CharacterQuad")
bpy.ops.object.select_all(action="DESELECT")
quad_obj.select_set(True)
bpy.context.view_layer.objects.active = quad_obj
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Clean normals & smooth shading
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.uv.smart_project(angle_limit=1.15192, island_margin=0.008)
bpy.ops.object.mode_set(mode="OBJECT")
try:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
except Exception:
    pass
quad_obj.data.polygons.foreach_set("use_smooth", [True] * len(quad_obj.data.polygons))
quad_obj.data.update()

# 3. Setup target material & bake image
tex_size = int(cfg.get("tex_size", 2048))
img = bpy.data.images.new(name="BakedBaseColor", width=tex_size, height=tex_size, alpha=False)
img.colorspace_settings.name = "sRGB"

mat = bpy.data.materials.new(name="BakedAnimeMat")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
out_node = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Roughness"].default_value = 0.85
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
tex_node = nt.nodes.new("ShaderNodeTexImage")
tex_node.image = img
nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
nt.nodes.active = tex_node

quad_obj.data.materials.clear()
quad_obj.data.materials.append(mat)

# 4. Bake Diffuse Color from SourceHighPoly -> quad_obj using Cycles CPU
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.render.bake.use_selected_to_active = True
scene.render.bake.cage_extrusion = float(cfg.get("cage_extrusion", 0.03))
scene.render.bake.max_ray_distance = float(cfg.get("max_ray_distance", 0.06))
scene.render.bake.margin = 16
scene.render.bake.use_pass_direct = False
scene.render.bake.use_pass_indirect = False
scene.render.bake.use_pass_color = True

bpy.ops.object.select_all(action="DESELECT")
src_obj.select_set(True)
quad_obj.select_set(True)
bpy.context.view_layer.objects.active = quad_obj
bpy.ops.object.bake(type="DIFFUSE")

tex_path = cfg["tex_out"]
os.makedirs(os.path.dirname(tex_path), exist_ok=True)
img.filepath_raw = tex_path
img.file_format = "PNG"
img.save()
try:
    img.pack()
except Exception:
    pass

# Audit topology of quad_obj
bm = bmesh.new()
bm.from_mesh(quad_obj.data)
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
            ov = e.other_vert(cur)
            if ov.index not in visited:
                visited.add(ov.index)
                stack.append(ov)
bm.free()

# Remove source high-poly before exporting clean result
bpy.data.objects.remove(src_obj, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
quad_obj.select_set(True)
bpy.context.view_layer.objects.active = quad_obj

out_path = cfg["output"]
os.makedirs(os.path.dirname(out_path), exist_ok=True)
ext = os.path.splitext(out_path)[1].lower()
if ext in (".glb", ".gltf"):
    bpy.ops.export_scene.gltf(filepath=out_path, use_selection=True, export_format="GLB")
elif ext == ".fbx":
    bpy.ops.export_scene.fbx(filepath=out_path, use_selection=True, path_mode="COPY", embed_textures=True)

blend_out = cfg.get("blend_out")
if blend_out:
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)

report = {
    "output": out_path,
    "blend_out": blend_out,
    "texture_out": tex_path,
    "tex_size": tex_size,
    "vertices": len(quad_obj.data.vertices),
    "faces": total,
    "quads": quads,
    "triangles": tris,
    "ngons": ngons,
    "quad_ratio": round(quads / total, 4) if total else 0.0,
    "connected_components": comps,
    "boundary_edges": boundary_e,
    "internal_nonmanifold_edges": internal_nm,
}
print("RESULT_JSON:" + json.dumps(report))
"""


def find_blender(explicit: str | None) -> str:
    if explicit:
        return explicit
    for p in (
        r"E:\steam\steamapps\common\Blender\blender.exe",
        r"D:\yuri-tools\apps\blender-4.5.17-windows-x64\blender.exe",
    ):
        if Path(p).is_file():
            return p
    found = shutil.which("blender")
    if found:
        return found
    raise FileNotFoundError("Blender executable not found.")


def find_instant_meshes(explicit: str | None) -> str:
    if explicit:
        return explicit
    for name in ("Instant Meshes.exe", "Instant Meshes", "instant-meshes"):
        found = shutil.which(name)
        if found:
            return found
    fallback = Path(r"D:\yuri-tools\apps\instant-meshes\Instant Meshes.exe")
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("Instant Meshes executable not found.")


def run_blender(blender_exe: str, code: str, cfg: dict) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        sp = tf.name
    try:
        proc = subprocess.run(
            [blender_exe, "--background", "--factory-startup", "--python", sp, "--", json.dumps(cfg)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Blender failed ({proc.returncode}):\n{proc.stdout[-1200:]}\n{proc.stderr[-1200:]}")
        return proc.stdout
    finally:
        if os.path.exists(sp):
            os.remove(sp)


def main() -> int:
    ap = argparse.ArgumentParser(description="Hunyuan 3D Textured GLB -> Instant Meshes Quad -> 2K Texture Bake")
    ap.add_argument("-i", "--input", required=True, help="Input Hunyuan 3D textured GLB")
    ap.add_argument("-o", "--output", required=True, help="Output quad baked .glb or .fbx")
    ap.add_argument("--blend", default=None, help="Optional output .blend path")
    ap.add_argument("--faces", type=int, default=12000, help="Target quad face count (default: 12000)")
    ap.add_argument("--tex-size", type=int, default=2048, help="Baked texture resolution (default: 2048)")
    ap.add_argument("--smooth", type=int, default=2, help="Instant Meshes smoothing iterations")
    ap.add_argument("--cage-extrusion", type=float, default=0.03, help="Cycles bake cage extrusion")
    ap.add_argument("--blender", default=None, help="Explicit Blender executable path")
    ap.add_argument("--instant-meshes", default=None, help="Explicit Instant Meshes executable path")
    args = ap.parse_args()

    blender_exe = find_blender(args.blender)
    im_exe = find_instant_meshes(args.instant_meshes)
    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tex_out = out_path.with_name(out_path.stem + "_basecolor.png")
    blend_out = Path(args.blend).resolve() if args.blend else out_path.with_suffix(".blend")

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        raw_obj = td_p / "source.obj"
        quad_obj = td_p / "quad.obj"

        run_blender(blender_exe, BLENDER_EXPORT_OBJ, {"input": str(in_path), "output": str(raw_obj)})

        im_faces = max(200, args.faces // 4)
        cmd = [im_exe, "-f", str(im_faces), "-S", str(args.smooth), "-d", "-o", str(quad_obj), str(raw_obj)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not quad_obj.is_file():
            raise RuntimeError(f"Instant Meshes failed ({proc.returncode}): {proc.stderr[-1000:]}")

        stdout = run_blender(
            blender_exe,
            BLENDER_BAKE_WORKER,
            {
                "source_glb": str(in_path),
                "quad_obj": str(quad_obj),
                "output": str(out_path),
                "blend_out": str(blend_out),
                "tex_out": str(tex_out),
                "tex_size": args.tex_size,
                "cage_extrusion": args.cage_extrusion,
                "max_ray_distance": args.cage_extrusion * 2.0,
            },
        )
        for line in stdout.splitlines():
            if line.startswith("RESULT_JSON:"):
                report = json.loads(line[len("RESULT_JSON:"):])
                report_path = out_path.with_suffix(".audit.json")
                report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
                print(json.dumps(report, indent=2, ensure_ascii=False))
                return 0
    raise RuntimeError("Bake worker finished without RESULT_JSON")


if __name__ == "__main__":
    sys.exit(main())
