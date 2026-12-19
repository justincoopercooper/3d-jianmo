# Attribution & Notices (`3d-jianmo`)

This skill (`3d-jianmo`) incorporates and adapts workflow documentation, reference chapters, and Blender Python helper scripts from:

- **Source Project**: `3DCharaMakeSkills-Lida` (`lida-avatar-workflow`)
- **Author**: Lida (`Lida-V`)
- **Upstream URL**: https://github.com/Lida-V/3DCharaMakeSkills-Lida
- **License**: Commercial and non-commercial use, adaptation, and incorporation into derivative skills are permitted by the upstream LICENSE with attribution.

## Summary of Local Adaptations in `3d-jianmo`

1. Replaced the Tripo-centric upstream base-generation and retexture assumptions with a zero-Tripo-lock-in local Windows pipeline:
   - `gpt-image-playground` (true 2K multi-view generation for head-with-hair + T-pose full body + detachable accessories)
   - **Tencent Hunyuan 3D V3.6** textured high-poly multi-view GLB generation (defaulting to texture ON, never using Hunyuan web low-poly topology)
   - Added `scripts/hunyuan_retopo_bake.py` (local `Instant Meshes` quad retopology + Blender Cycles 2K Base Color texture bake) and `scripts/remesh_quad.py`
   - Replaced mandatory Tripo Auto-Rig with local Blender Humanoid / Clean Core VRM 1.0 skeleton transfer, Rigify, or free AccuRIG
2. Authored a Chinese master `SKILL.md` and `references/hunyuan-local-pipeline.md` tailored to Windows PowerShell 5.1, Steam Blender 5.3.1, and local visual QA gates, while bundling upstream English reference chapters (`references/en/`) and Blender helper scripts (`scripts/lida_*.py`).
3. No proprietary reference VRM/Blend models (`ChinaWafuku-Reference-r35.vrm`, `Elyse-Reference-r4.blend`) are bundled or redistributed in this skill.
