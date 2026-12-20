#!/usr/bin/env python3
"""Hunyuan 3D Textured GLB -> Quad Retopology (Instant Meshes / QRemeshify) -> 2K Cycles Texture Bake.

Replaces Tripo SmartMesh + Tripo Retexture with a 100% free, local Windows pipeline:
  1. Welds duplicate UV-seam vertices (Merge by Distance) on a geometry copy before exporting temp OBJ
  2. Runs local Instant Meshes CLI (default) OR ksami/QRemeshify (QuadWild bi-MDF) for clean quad retopology
  3. Imports both untouched high-poly source (with Hunyuan 2K texture) and quad retopo mesh into Blender
  4. Runs Smart UV Project on the quad mesh and Cycles-bakes DIFFUSE (Color only) at 2048x2048
  5. Enforces topology audit gate (internal_nonmanifold_edges == 0, quad_ratio >= 0.90; warns on high island/boundary counts)
  6. Applies smooth shading, clears split normals, assigns baked material, and saves .blend + .glb/.fbx + audit JSON

Usage:
  python scripts/hunyuan_retopo_bake.py -i head_textured.glb -o out/head_quad_baked.glb --faces 18000 --tex-size 2048
  python scripts/hunyuan_retopo_bake.py -i head_textured.glb -o out/head_qr.glb --engine qremeshify --qremeshify-scale 1.0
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
import bpy, bmesh, sys, json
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
obj = bpy.context.active_object
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

def count_components(bm):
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
    return comps

bm = bmesh.new()
bm.from_mesh(obj.data)
bm.verts.ensure_lookup_table()
verts_before = len(bm.verts)
faces_before = len(bm.faces)
comps_before = count_components(bm)
boundary_before = sum(1 for e in bm.edges if e.is_boundary)

merge_dist = float(cfg.get("merge_distance", 1e-4))
if merge_dist > 0:
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_dist)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

verts_after = len(bm.verts)
faces_after = len(bm.faces)
comps_after = count_components(bm)
boundary_after = sum(1 for e in bm.edges if e.is_boundary)

bm.to_mesh(obj.data)
bm.free()
obj.data.update()

bpy.ops.wm.obj_export(filepath=cfg["output"], export_materials=False, export_uv=False, export_normals=True)
weld_stats = {
    "merge_distance": merge_dist,
    "source_vertices_before_weld": verts_before,
    "source_vertices_after_weld": verts_after,
    "weld_merged_vertices": verts_before - verts_after,
    "source_faces_before_weld": faces_before,
    "source_faces_after_weld": faces_after,
    "source_components_before_weld": comps_before,
    "source_components_after_weld": comps_after,
    "source_boundary_edges_before_weld": boundary_before,
    "source_boundary_edges_after_weld": boundary_after,
}
print("WELD_JSON:" + json.dumps(weld_stats))
print("EXPORT_OK")
"""

BLENDER_QREMESHIFY_WORKER = r"""
import bpy, sys, json, os
cfg = json.loads(sys.argv[sys.argv.index("--") + 1])

# Ensure QRemeshify extension is enabled
if not (hasattr(bpy.ops, "qremeshify") and hasattr(bpy.ops.qremeshify, "remesh")):
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.qremeshify")
if not (hasattr(bpy.ops, "qremeshify") and hasattr(bpy.ops.qremeshify, "remesh")):
    raise RuntimeError("QRemeshify extension is not available in Blender.")

# Clear default scene objects
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.ops.wm.obj_import(filepath=cfg["input_obj"])
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not objs:
    raise RuntimeError("No mesh imported for QRemeshify")
obj = objs[0]
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

# Optional pre-decimation: QuadWild stalls on raw 500k Hunyuan GLBs, while
# pre-decimating to ~40k-60k tris keeps sharp features and runs in seconds.
# Note: Cycles texture baking still reads the untouched full-res source GLB!
pre_faces = int(cfg.get("pre_faces", 50000))
if pre_faces > 0 and len(obj.data.polygons) > pre_faces:
    ratio = max(0.01, min(1.0, pre_faces / float(len(obj.data.polygons))))
    dec = obj.modifiers.new(name="PreDecimateQW", type="DECIMATE")
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    print(f"QREMESHIFY_PRE_DECIMATE:{len(obj.data.polygons)}")

props = bpy.context.scene.quadwild_props
qr_props = bpy.context.scene.quadpatches_props
props.debug = False
props.useCache = False
props.enableRemesh = True
props.enableSmoothing = True
props.enableSharp = bool(cfg.get("enable_sharp", True))
props.sharpAngle = float(cfg.get("sharp_angle", 35.0))
props.symmetryX = False
props.symmetryY = False
props.symmetryZ = False

qr_props.scaleFact = float(cfg.get("scale_fact", 1.0))
qr_props.timeLimit = int(cfg.get("time_limit", 120))

res = bpy.ops.qremeshify.remesh()
if "FINISHED" not in res:
    raise RuntimeError(f"qremeshify.remesh returned {res}")

remeshed = [o for o in bpy.context.scene.objects if o.type == "MESH" and o != obj and not o.hide_get()]
if not remeshed:
    raise RuntimeError("QRemeshify produced no output mesh")
out_obj = remeshed[0]
bpy.ops.object.select_all(action="DESELECT")
out_obj.select_set(True)
bpy.context.view_layer.objects.active = out_obj
bpy.ops.wm.obj_export(filepath=cfg["output_obj"], export_selected_objects=True, export_materials=False, export_uv=False, export_normals=True)
print("QREMESHIFY_OK")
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


def run_blender(blender_exe: str, code: str, cfg: dict, *, factory_startup: bool = True) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        sp = tf.name
    try:
        cmd = [blender_exe, "--background"]
        if factory_startup:
            cmd.append("--factory-startup")
        cmd.extend(["--python", sp, "--", json.dumps(cfg)])
        proc = subprocess.run(
            cmd,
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
    ap = argparse.ArgumentParser(description="Hunyuan 3D Textured GLB -> Quad Retopo (Instant Meshes / QRemeshify) -> 2K Texture Bake")
    ap.add_argument("-i", "--input", required=True, help="Input Hunyuan 3D textured GLB")
    ap.add_argument("-o", "--output", required=True, help="Output quad baked .glb or .fbx")
    ap.add_argument("--blend", default=None, help="Optional output .blend path")
    ap.add_argument("--engine", choices=("instant-meshes", "qremeshify"), default="instant-meshes", help="Retopology backend (default: instant-meshes)")
    ap.add_argument("--merge-distance", type=float, default=1e-4, help="Merge-by-distance weld threshold before retopo (0 disables, default: 1e-4)")
    ap.add_argument("--faces", type=int, default=12000, help="Target quad face count for Instant Meshes (default: 12000)")
    ap.add_argument("--tex-size", type=int, default=2048, help="Baked texture resolution (default: 2048)")
    ap.add_argument("--smooth", type=int, default=2, help="Instant Meshes smoothing iterations")
    ap.add_argument("--qremeshify-scale", type=float, default=1.0, help="QRemeshify scaleFact (>1 larger/fewer quads, <1 finer/more quads)")
    ap.add_argument("--qremeshify-sharp-angle", type=float, default=35.0, help="QRemeshify sharp feature angle threshold in degrees")
    ap.add_argument("--qremeshify-pre-faces", type=int, default=50000, help="Pre-decimate welded input to this triangle count before QRemeshify (0 disables, default: 50000)")
    ap.add_argument("--qremeshify-timelimit", type=int, default=120, help="QRemeshify ILP solver time limit in seconds")
    ap.add_argument("--cage-extrusion", type=float, default=0.03, help="Cycles bake cage extrusion")
    ap.add_argument("--no-gate", action="store_true", help="Do not exit non-zero on audit gate failure")
    ap.add_argument("--blender", default=None, help="Explicit Blender executable path")
    ap.add_argument("--instant-meshes", default=None, help="Explicit Instant Meshes executable path")
    args = ap.parse_args()

    blender_exe = find_blender(args.blender)
    im_exe = find_instant_meshes(args.instant_meshes) if args.engine == "instant-meshes" else None
    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tex_out = out_path.with_name(out_path.stem + "_basecolor.png")
    blend_out = Path(args.blend).resolve() if args.blend else out_path.with_suffix(".blend")

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        raw_obj = td_p / "source.obj"
        quad_obj = td_p / "quad.obj"

        export_stdout = run_blender(
            blender_exe,
            BLENDER_EXPORT_OBJ,
            {"input": str(in_path), "output": str(raw_obj), "merge_distance": args.merge_distance},
        )
        weld_stats: dict = {}
        for line in export_stdout.splitlines():
            if line.startswith("WELD_JSON:"):
                weld_stats = json.loads(line[len("WELD_JSON:"):])
                break

        if args.engine == "instant-meshes":
            im_faces = max(200, args.faces // 4)
            cmd = [im_exe, "-f", str(im_faces), "-S", str(args.smooth), "-d", "-o", str(quad_obj), str(raw_obj)]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0 or not quad_obj.is_file():
                raise RuntimeError(f"Instant Meshes failed ({proc.returncode}): {proc.stderr[-1000:]}")
        else:
            run_blender(
                blender_exe,
                BLENDER_QREMESHIFY_WORKER,
                {
                    "input_obj": str(raw_obj),
                    "output_obj": str(quad_obj),
                    "scale_fact": args.qremeshify_scale,
                    "sharp_angle": args.qremeshify_sharp_angle,
                    "pre_faces": args.qremeshify_pre_faces,
                    "enable_sharp": True,
                    "time_limit": args.qremeshify_timelimit,
                },
                factory_startup=False,
            )
            if not quad_obj.is_file():
                raise RuntimeError("QRemeshify did not produce quad.obj")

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
                report["engine"] = args.engine
                report["weld_stats"] = weld_stats
                warnings = []
                if report.get("connected_components", 0) > 150:
                    warnings.append(
                        f"High connected_components ({report['connected_components']}); check if mesh fragmented into islands or contains legitimate multi-part hair/garment pieces."
                    )
                if report.get("faces", 0) > 0 and report.get("boundary_edges", 0) > report["faces"] * 0.5:
                    warnings.append(
                        f"High boundary_edges ({report['boundary_edges']} for {report['faces']} faces); verify weld threshold and UV seams."
                    )
                gate_errors = []
                if report.get("internal_nonmanifold_edges", 0) != 0:
                    gate_errors.append(f"internal_nonmanifold_edges={report['internal_nonmanifold_edges']} (expected 0)")
                if report.get("quad_ratio", 0.0) < 0.90:
                    gate_errors.append(f"quad_ratio={report['quad_ratio']} (< 0.90)")
                report["warnings"] = warnings
                report["gate_passed"] = len(gate_errors) == 0
                report["gate_errors"] = gate_errors
                report_path = out_path.with_suffix(".audit.json")
                report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
                print(json.dumps(report, indent=2, ensure_ascii=False))
                if gate_errors and not args.no_gate:
                    print("AUDIT GATE FAILED: " + "; ".join(gate_errors), file=sys.stderr)
                    return 2
                return 0
    raise RuntimeError("Bake worker finished without RESULT_JSON")


if __name__ == "__main__":
    sys.exit(main())
