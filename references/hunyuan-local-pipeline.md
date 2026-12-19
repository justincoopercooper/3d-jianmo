# 混元 3D V3.6 + 本地 Blender/Instant Meshes 执行手册（零 Tripo 依赖）

本手册将 `Lida-V/3DCharaMakeSkills-Lida` 中原本依赖 Tripo 的 3 个环节（基础 3D 生成、SmartMesh+再贴图、Auto-Rig）全部替换为本机已验证可用的免费/混元方案。

## 1. Stage 1：用 `gpt-image-playground` 生成高还原多视图

### 1.1 带完整头发与五官的头部四视图（最关键，决定最终颜值！）
- **严禁画成光头无眉白模**。
- 提示词要点：
  - 基于用户原设定图，生成 **正面 / 左侧 90° / 右侧 90° / 背面** 四视图（纯白背景、正交无透视、头顶与下巴四列严格水平对齐、仅保留极短颈部）。
  - **完整保留原画的发型、刘海、发梢卷度、发色渐变、眉毛、灵动大眼、圆瞳与柔和微笑**；
  - **仅去掉易与头发粘连的大蝴蝶结、发卡、头冠**（这些小件在 1.3 单独生成）。
- 验收：出图后立刻拼 2×2 + 200% 正脸特写，确认画风还原且没有恐怖谷失真，再切成 `head_front.png`、`head_left.png`、`head_right.png`、`head_back.png`。

### 1.2 全身 T-pose 带服装四视图
- 基于用户原设定图，生成标准 **T-pose（双臂水平展开、双脚微开、五指自然微张）** 四视图（正/左/右/背），完整保留上衣、裙摆、袜靴与配色细节。
- 裁切为 `body_front.png`、`body_left.png`、`body_right.png`、`body_back.png`。

### 1.3 可拆卸小件单图（按需）
- 如头顶双蝴蝶结、发夹、武器、翅膀等，各自生成 1 张干净白底正面/侧面图，单独走混元 3D 后在 Blender 中挂到对应骨骼。

---

## 2. Stage 2：混元 3D V3.6 纹理直出设置（必读）

在混元 3D Studio 网页端（`模型生成 → 高模生成 → 图生 3D → 多视图`）：
1. **选择模型**：`3D 生成 - V3.6`
2. **视图槽位朝向**：
   - 中间正图：`front.png`
   - 下方背图：`back.png`
   - 左侧槽位（左视图）：鼻尖朝**左**的 `left.png`
   - 右侧槽位（右视图）：鼻尖朝**右**的 `right.png`
3. **模型面数**：推荐 **`500k`**（高精细节足够，下载与烘焙快；备选 `50k`）
4. **纹理生成**：**务必开启（蓝色开关 ON）**！这样才会自带与原画高度一致的 2K 贴图。
5. **导出红线**：生成完成后**只点「下载 → GLB」**，**绝对不要点左侧「低模拓扑」**（混元低模会切碎成多浮岛和几百条非流形开口边）。

保存位置约定：
- `workspace/<Char>/raw/head_raw.glb`
- `workspace/<Char>/raw/body_raw.glb`
- `workspace/<Char>/raw/acc_<name>_raw.glb`

---

## 3. Stage 3：本地四边面重拓扑 + 2K 贴图烘焙

使用自带的 `scripts/hunyuan_retopo_bake.py`，一条命令完成「Instant Meshes 四边面重拓扑 → Blender Smart UV → Cycles 2K Diffuse Color 烘焙 → 自动清理自定义法线与平滑着色 → 导出 `.blend` + `.glb` + `.audit.json`」：

```powershell
# 头部（建议 12000~16000 四边面 + 2048 贴图）
python scripts/hunyuan_retopo_bake.py `
  -i workspace/<Char>/raw/head_raw.glb `
  -o workspace/<Char>/mesh/head_quad_baked.glb `
  --faces 12000 --tex-size 2048

# 全身（建议 25000~35000 四边面 + 2048 贴图）
python scripts/hunyuan_retopo_bake.py `
  -i workspace/<Char>/raw/body_raw.glb `
  -o workspace/<Char>/mesh/body_quad_baked.glb `
  --faces 25000 --tex-size 2048

# 独立小件（如蝴蝶结，建议 2000~4000 四边面 + 1024 贴图）
python scripts/hunyuan_retopo_bake.py `
  -i workspace/<Char>/raw/acc_ribbon_raw.glb `
  -o workspace/<Char>/mesh/acc_ribbon_quad_baked.glb `
  --faces 3000 --tex-size 1024
```

**质检硬门槛**：
- 查看生成的 `*.audit.json`：`quad_ratio >= 0.90`、`internal_nonmanifold_edges == 0`；
- 查看 `*_basecolor.png` 贴图：无大面积纯黑烘焙漏射（若偶有黑点，调大 `--cage-extrusion 0.05` 重跑即可）。

---

## 4. Stage 5：无 Tripo 本地 VRM 1.0 绑骨方案

按优先级任选其一（均无需 Tripo 积分）：
1. **本地 Blender Clean Core / Humanoid 骨架权重传递（全自动首选）**：
   - 载入本地离线参考骨架 `D:\anime-character-studio\assets\clean_core\female\female.blend`（或 `male.blend`，仅本地使用绝不外传）；
   - 将目标角色对齐标准身高（如 `1.52~1.62m`）与 T-pose 关节位置，使用 `Data Transfer`（最近面插值）+ `Automatic Weights` 混合传递权重；
   - 随后用 `scripts/lida_hand_rig.py` 精细修正 30 根手指关节与权重，用 `scripts/lida_rig_motion.py` 验证 9 项动作与归零复原。
2. **免费 AccuRIG（桌面工具，适合复杂厚重服饰）**：
   - 将合并后的 `character_combined.fbx` 拖入 AccuRIG 自动定关节并导出标准人形骨骼 FBX，再导回 Blender 映射 VRM 1.0 Humanoid。
3. **Blender 原生 Rigify Human Meta-Rig**：
   - 纯 Blender 内置，手动/脚本对齐关节后生成并转换为 VRM 1.0 Humanoid 骨骼。

---

## 5. Blender 命令行规范（Windows PowerShell 5.1）

- 始终用双引号包裹路径，不要使用 `&&` 或 `||`（用 `;` 并检查 `$LASTEXITCODE`）。
- 推荐调用 Steam Blender 5.3.1（已启用官方 VRM 1.0 扩展）：
  ```powershell
  & "E:\steam\steamapps\common\Blender\blender.exe" --background --factory-startup --python-exit-code 1 --python "your_script.py"
  ```
