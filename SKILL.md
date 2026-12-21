---
name: 3d-jianmo
description: >-
  高还原度二次元 3D 角色建模全流程技能（VRM 1.0 + Blender）：基于「带完整头发与五官的三/四视图 + 混元 3D V3.6 开启纹理直出 + 本地 Instant Meshes 四边面重拓扑与 2K 贴图烘焙 + Lida-V 二次元精修脚本（Toon 描边/眼球/口齿/ARKit 52/物理骨/VRM 1.0）」打造真正还原原画颜值的二次元角色。默认全本地+混元 3D（零强制 Tripo 依赖）。用户提到「3d-jianmo」「高还原三维建模」「带发带五官 3D 建模」「混元带纹理转 VRM」「二次元 3D 角色建模」时触发。
---

# 3D-Jianmo：高还原二次元 3D 角色建模工作流（混元 3D + 本地 Blender + Lida-V 精修）

本技能面向**追求高还原二次元颜值与表情动作**的 3D 角色（Blender + VRM 1.0）生产流程。
核心理念来自 `Lida-V/3DCharaMakeSkills-Lida` 的实战经验，并针对本机 Windows 环境深度适配为 **零 Tripo 强制依赖** 的「`gpt-image-playground` 真 2K 设定多视图 → 混元 3D V3.6 纹理直出 → 本地 `Instant Meshes` 重拓扑 + Cycles 2K 贴图烘焙 → 本地绑骨与 `lida_*.py` 二次元精修 → VRM 1.0」闭环。

## 一、核心红线（彻底摆脱「光头白模 + 香蕉条头发」上限）

1. **严禁拿闭眼无眉光头白模当主基准**：
   - 必须以 **「带完整头发 + 带真实二次元五官」的头部三/四视图** 与 **「带完整服装的 T-pose 全身三/四视图」** 作为 3D 生成主基准（仅将易粘连的大蝴蝶结、发夹、武器拆出做独立小件参考图）。
   - 分离头发和脸后**绝对保留原画那张好看的脸型与贴图神韵**，仅在头发遮挡处补齐头皮/耳后/后颈，禁止另行生成光头娃娃头替换。
2. **2D 多视图生图锁死本地 `gpt-image-playground` 真 2K**：
   - 禁止使用会触发 429 或静默降级为 `864×1152` 的通道；所有三/四视图必须实测高清晰度，画风柔和统一（暖褐/原画细线、自然圆润二次元瞳孔、完整发色渐变），经操作者或 200% 头部预检确认还原后再进 3D。
3. **3D 基础生成默认用「混元 3D V3.6 多视图 + 开启纹理生成」**：
   - 在混元 3D 网页端选择 **高模生成 → 图生 3D → 多视图 → 3D 生成 V3.6 → `500k`（或 `50k`）→ 务必开启「纹理生成」**，只下载高模带贴图 GLB。
   - **严禁点击混元网页端「低模拓扑」**（会把模型切碎成多浮岛和大量非流形开口边）。
   - 若用户明确提供 Tripo 账号/模型，也可无缝兼容 Tripo SmartMesh（P2.0 T-pose → Smart UV → 2K 纹理）。
4. **本地免费四边面重拓扑 + 2K 贴图无损烘焙**：
   - 一律使用自带脚本 `scripts/hunyuan_retopo_bake.py`（调用本机 `Instant Meshes` 洗出干净纯四边面，并在 Blender 5.3.1 中自动 Smart UV + Cycles 烘焙源 GLB 的 2K Base Color 贴图），同时保留干净拓扑与原画高清纹理。
5. **本地零 Tripo 绑骨 + 专属二次元 Toon 描边**：
   - 优先使用本地 Blender Humanoid / Clean Core VRM 1.0 骨架传递（`D:\anime-character-studio\assets\clean_core\`）、Blender Rigify 或免费 AccuRIG 引入标准 VRM 1.0 人形骨（不强制依赖 Tripo Auto-Rig）。
   - **绑骨前后必须建立角色专属二次元 Toon Shader + 轮廓描边**（`scripts/lida_cel_toon.py` / `scripts/lida_model_toon.py`），柔化面部法线彻底消除丑陋的写实鼻影与厚唇阴影，唇色由中央向嘴角自然渐变融入肤色。
6. **视觉审美门禁优先于纯数值**：
   - 不允许只凭数值通过就交差。每个里程碑必须输出 **紧凑 2×3 实渲拼图**（同时包含带材质/描边与灰模线框，不单张狂看几十张图造成上下文膨胀），先确认像原画、好看、无穿模，再进入下一阶段。
7. **提速硬规则（防“token 快但进度慢”）**：
   - **单脚本批处理**：同类操作（改网格 + 改贴图 + 保存 + 渲染多张验证图）合并进 **1 个脚本、1 次 Blender 启动**，禁止每调 1 个参数重启一次 Blender。
   - **2 次不收敛即止损换路线**：同一办法连续 2 轮视觉/报错未收敛（如 3D 浮片反复穿插、网页自动化卡顿），立即切换根治方案（如 2D 贴图覆盖、手动上传），禁止 1 mm 1 mm 死磕。
   - **砍掉多余自审**：跳过重复哈希校验、冗余回归测试、子代理巡检与长汇报；每阶段只出 1 张汇总对比图交付肉眼确认。

---

## 二、本机环境与工具路径（Windows）

| 工具 / 资产 | 本机已验证路径 |
|---|---|
| 主力 Blender（内置 VRM 1.0 插件） | `E:\steam\steamapps\common\Blender\blender.exe`（Blender 5.3.1） |
| 备用 Blender | `D:\yuri-tools\apps\blender-4.5.17-windows-x64\blender.exe`（Blender 4.5.17） |
| 本地免费四边面引擎 | `D:\yuri-tools\apps\instant-meshes\Instant Meshes.exe` |
| 2D 真 2K 生图工具 | `gpt-image-playground`（CLI / 本地 profile） |
| 本地工作工程根目录 | `D:\3d-jianmo\workspace\<CharacterName>\` |
| 离线 VRM 1.0 展厅工作台 | `D:\3d-jianmo\viewer\start_viewer.bat`（支持拖入或 `register_model.py` 注册查看 VRM 动作与表情） |
| 本地 VRM 1.0 参考骨架（仅本地离线使用） | `D:\anime-character-studio\assets\clean_core\`（遵守其 `THIRD_PARTY_LICENSES.md`，绝不外传） |

详细命令、多视图提示词模板与混元 3D 烘焙参数见 [references/hunyuan-local-pipeline.md](./references/hunyuan-local-pipeline.md)。

---

## 三、七阶段端到端执行流程

按顺序推进，每步按需查阅对应 `references/en/*.md`（**不要一次性把全部 52 篇参考文档读进上下文**）：

### Stage 1：方案确认与 2D 设定多视图（`gpt-image-playground`）
- 依据用户设定图确定部位清单：
  1. **全身 T-pose 四视图**（正/左/右/背，含完整服装鞋袜，不含易粘连的长发飘带/大蝴蝶结/武器）；
  2. **带完整头发与五官的头部四视图**（正/左/右/背，**脸型长宽比、腮帮宽窄与下颌弧度严格忠实于用户原设定图**，严禁强行套模板尖下巴或擅自变圆变宽；**默认采用中性、放松、闭嘴、无大笑表情**以降低 Stage 6 遮盖难度；保留原画大眼、发色渐变与蓬松发丝，去掉头顶可拆卸大蝴蝶结/发饰）；
  3. **独立小件单图**（头顶双蝴蝶结、发夹、武器等，按需单件生成）。
- 视觉预检：输出 2×2 拼图 + 200% 头部放大确认颜值与一致性。
- 参考：[references/en/input-materials.md](./references/en/input-materials.md) · [references/en/multiangle-threeview.md](./references/en/multiangle-threeview.md) · [references/en/part-generation.md](./references/en/part-generation.md)

### Stage 2：混元 3D V3.6 纹理直出（高模 GLB）
- 将 Stage 1 的**全身四视图**、**带发头部四视图**与**小件图**分别投入混元 3D V3.6（**开启纹理生成**，`500k` 或 `50k` 高模），导出原始带贴图 `.glb` 至 `workspace/<Char>/raw/`（如 `body_raw.glb`、`head_raw.glb`、`acc_*.glb`）。
- 若浏览器自动化被权限拦截，立即暂停请用户手动上传/下载 GLB，绝不绕过浏览器权限。

### Stage 3：本地四边面重拓扑 + 2K 贴图烘焙 + 部位组装
- 对每个混元带纹理高模 GLB 运行本技能自带脚本（`hunyuan_retopo_bake.py` **现已内置**导出前 `Merge by Distance` 焊接（默认 `1e-4`，记录焊接前后顶点数/连通域对比）与拓扑硬门禁 `internal_nonmanifold_edges == 0` / `quad_ratio >= 0.90`；**默认保留 `instant-meshes` 主力引擎（15 秒出活）**，并新增可选 **`--engine qremeshify`**（基于 `ksami/QRemeshify` QuadWild bi-MDF，实测蝴蝶结等简单/光滑件连通域满分、开口边再少 42%，但约 3.5 分钟且默认面数偏密；复杂多层头发头部实测超过 11 分钟不建议默认开启））：
  ```powershell
  # 默认主力（Instant Meshes + 自动焊接，约 15s）
  python scripts/hunyuan_retopo_bake.py -i raw/head_raw.glb -o mesh/head_quad_baked.glb --faces 18000 --tex-size 2048
  python scripts/hunyuan_retopo_bake.py -i raw/body_raw.glb -o mesh/body_quad_baked.glb --faces 28000 --tex-size 2048
  # 可选精修（QRemeshify，推荐仅用于蝴蝶结/发饰等简单光滑件）
  python scripts/hunyuan_retopo_bake.py -i raw/acc_ribbon_raw.glb -o mesh/acc_ribbon_qr.glb --engine qremeshify --qremeshify-scale 1.0 --tex-size 2048
  ```
- **高模颜值保护（防脸型变圆、发梢变钝、刘海串色到眼球）**：
  - 混元直出 `raw/head_raw.glb` 的脸型与发梢已高度还原原画；若本地四边面化后出现脸颊变宽/发梢锯齿化，提高头部目标面数（如 `18000–25000`）并收紧 Cycles 烘焙 `max_ray_distance`（防止悬空刘海投射到虹膜上），**必要时将烘焙结果与 `raw/head_raw.glb` 做同机位正脸对比，不得明显丢神韵**。
- 核对 `.audit.json`（`quad_ratio >= 0.90`、`internal_nonmanifold_edges == 0`）并检查烘焙出的 `*_basecolor.png` 清晰无黑洞、无刘海串色。
- **删旧头与头饰贴合铁律（严禁硬编码魔数 / 误伤双手 / 贴临时白板）**：
  - 删除 `body_raw` 旧头前，**必须先测量并记录旧头包围盒**（宽高深、下巴 z、头顶 z、颈部中心），据此自动等比缩放与对齐 `Head_Source`；
  - 删旧头裁剪范围**严禁放宽 `x` 扫描区间**（避免误伤 T-pose 双手），若后脑勺有旧发残片仅放宽 `y` 范围并按连通域清除；
  - 严禁往领口/胸口贴临时白色方块补丁；双蝴蝶结等头饰按原画比例缩小并贴合侧后脑发束表面（禁止悬空飘在肩膀旁或穿臂）。
  - 使用 `scripts/lida_model_tools.py` 跑网格体检与 `scripts/lida_accessory_fit.py` 检查贴合度。
- **Stage 3 门禁**：输出 `front / side / back` 三视图与 `body_raw` 并排对比，确认 **双手完好、胸前配饰完整、后脑无穿模残片、头颈比例偏差 ≤ 5%、无悬空杂线** 后再进入下一阶段。
- 参考：[references/en/head-neck-join.md](./references/en/head-neck-join.md) · [references/en/mesh-repair-completion.md](./references/en/mesh-repair-completion.md) · [references/en/accessory-fit.md](./references/en/accessory-fit.md)

### Stage 4：二次元专属 Toon 着色器 + 轮廓描边 + 贴图微修
- **色彩管理强制 `Standard`**：Blender 5.x 默认 `AgX` 会把二次元白衣服与肤色压灰泛粉，渲染与校色前必须显式设置 `scene.view_settings.view_transform = 'Standard'`（对照 `raw_parts/body_front.png` 校准白衣与袜子色温）。
- 绑骨前先建立角色专属二次元赛璐璐着色与轮廓描边：**必须优先使用 `scripts/lida_model_toon.py`（`toon_candidate`）对照原画与 `raw_parts/body_front.png` 逐部位取色**（皮肤/头发/白衣分别配置亮面色、暗面色 `bands` 与描边色 `outline`，**严禁直接拿 `scripts/lida_cel_toon.py` 默认暖红褐预设当终稿**，以免把白衣服染成灰粉色）：
  - **原画脸型忠实还原（`lida_matchref.py` 优先）**：Stage 1 头部四视图阶段应严格按原设定图画准脸型；若混元 3D + 重拓扑后正面脸颊/下颌相对原设定图变胖变圆，**禁止另写临时矩形框/缩放脚本盲拽顶点、禁止拍脑袋猜毫米数或只掐嘴角下方**（注意 `lida_face_form.py` 原 `jaw` 模式锁死正面嵴线 `Ridge`，不会改变正面剪影）。统一直接复用 **`scripts/lida_matchref.py`** + **`lida_face_form.py`（`face_offsets(..., match_ref=...)`）**：双虹膜等比对齐原设定图 → 从外眼角下方到下巴尖逐行提取原画轮廓 `X_ref(z)` → `Face_Lock` 锁死眼/眉/鼻/嘴与发根做整段 `C²` 平滑贴合（向侧后方平滑衰减归零）→ 生成可逆独立形状键 `Face_MatchRef`；验收必须同时交付 **正面原画轮廓半透明叠图 + 3/4 侧面 + 仰视/灰模**（确认零凹折角、零翻面、五官位移 `0.0 mm`）。调用现成脚本时直接出图验收，**避免冗余回归测试、反复哈希核对与多轮只读审查子代理**导致耗时膨胀；`chin-ink.md` 下颌细墨线仅在能精准贴合外轮廓时启用（宁缺毋滥，绝不留悬空黑线）；
  - **面部法线柔化**：彻底消除鼻梁下与下唇的写实灰影，还原纸片人通透柔和的脸颊与腮红；
  - **渐变唇色与清晰下颌线**：嘴唇中间向嘴角自然淡出，脸颊/下巴主轮廓线保持干净清晰（避免圆润浅色脸缺少 V 型轮廓感）；
  - 保留发尾暖色渐变与轻盈描边，对比「有线/无线」同机位实渲。
- 参考：[references/en/model-toon.md](./references/en/model-toon.md) · [references/en/chin-ink.md](./references/en/chin-ink.md) · [references/en/texture-touchup.md](./references/en/texture-touchup.md)

### Stage 5：本地 VRM 1.0 绑骨、权重、手指与动作检查
- 通过本地 Clean Core 骨架权重传递 / Blender Rigify / 免费 AccuRIG 建立标准 VRM 1.0 Humanoid 骨骼（不依赖 Tripo Auto-Rig）。
- 使用 `scripts/lida_hand_rig.py` 校准 30 根手指关节与握拳权重，`scripts/lida_joint_check.py` / `scripts/lida_rig_motion.py` / `scripts/lida_rig_return.py` / `scripts/lida_pose_stretch.py` 检查 9 项动作（抬臂、开脚、屈膝、转头、归零复原），用 `scripts/lida_penetration_check.py` 与 `scripts/lida_cloth_fit.py` 修复裙摆/袖口穿模。
- **Stage 5 动作硬门禁（严禁仅凭静态导出检查放行）**：必须核对 `UpperArm` / `Neck` / `Head` 与网格真实高度一致、静止旋转无异常扭转，并交付 `T-pose / 挥手 / 转头 / 屈膝` **2×2 动作实渲图** 肉眼确认。
- 参考：[references/en/mesh-weight.md](./references/en/mesh-weight.md) · [references/en/hand-rig.md](./references/en/hand-rig.md) · [references/en/rig-motion.md](./references/en/rig-motion.md) · [references/en/penetration-check.md](./references/en/penetration-check.md)

### Stage 6：眼球、眼睑、口齿与表情系统（标准表情 / ARKit 52）
- 严格按 **眼部（8-1A）→ 口与下颌/齿列（8-1B）→ 综合表情（8-1C）→ 扩展/ARKit 52（8-2）** 顺序制作：
  - 将平面烘焙眼升级为可动 3D 眼球/虹膜/高光 + 可闭合零漏光眼睑与立体睫毛（忠实保留原画眼型大小与清透虹膜，不缩小变圆娃娃眼）；
  - 构建清晰齿列弧度与舌头（`scripts/lida_dental_arch.py`、`scripts/lida_mouth_topology.py`），确保张嘴与微笑时不穿插、不浮齿；
  - 使用 `scripts/lida_facial_builder.py`、`scripts/lida_face_weights.py`、`scripts/lida_arkit.py`、`scripts/lida_shape_key_sweep.py` 生成并 0/25/50/75/100% 扫描验收标准 VRM 表情或 ARKit 52 完美同步键。
- **混元一体头表情硬规矩（严禁走浮片/补丁捷径）**：
  - 混元直出头部为实心一体贴图眼，**严禁**用肤色浮片（如 `Eyelid_Covers` / 椭圆贴片 / 2D 覆盖遮罩）冒充闭眼或笑眼，**严禁**深棕补丁、灰方块牙与死板细直横线。
  - **必须**按原版 [references/en/eye-modeling.md](./references/en/eye-modeling.md) 第 7 节执行正规 3D 重建：**挖开左右眼眶 + 补内眼窝壁 + 独立可转动 3D 眼球/虹膜/高光 + 独立上/下睫毛 + 上下眼皮形状键真实拉合闭合**。
  - **强制分两关验收**：先单独完成 `8-1A`（只做眼睛：`blink` / `wink` / `happy` 眼部 + 中性/45°/侧面拼图）并经肉眼确认后，再进入 `8-1B`（口腔/牙齿/舌头/`aa ih ou ee oh`）与 `8-1C`（综合表情）；**未经视觉验收通过前，严禁覆盖 `viewer/*.vrm`**。
- 参考：[references/en/eye-modeling.md](./references/en/eye-modeling.md) · [references/en/wink-closure.md](./references/en/wink-closure.md) · [references/en/mouth-shapes.md](./references/en/mouth-shapes.md) · [references/en/dental-build.md](./references/en/dental-build.md) · [references/en/expression-adjustment.md](./references/en/expression-adjustment.md)

### Stage 6A：表情实验收敛与导出门禁

- `Anis`、`hinzka/52blendshapes-for-VRoid-face`、`Charakuru expression-studio.py` 三个实验必须以真实渲染结果比较；最终只保留一个视觉胜者，未胜出的方案不得同时写成“可用”。
- 禁止按单角色颜色写死脸/发分区阈值（如金发、绿瞳、肤色）；换发色、瞳色或肤色后不得改变分区结果。
- 贴图擦除或重绘遮罩严格限制在眉毛以下，绝不能覆盖额头和刘海。
- 导出 VRM 前必须生成并检查 `neutral / blink / happy / aa` 同机位图；`neutral` 必须与原头模一样干净、无白斑。任一不通过就停，不得继续导出。
- 脸型保持原画时优先复用 `scripts/lida_matchref.py`；脸偏圆时验收正面叠线、3/4 与灰模。线稿检测不得只认暖褐色，必须兼容黑、灰及其他深色线稿。

### Stage 7：物理摆动骨（Spring Bones）与 VRM 1.0 终检交付
- 使用 `scripts/lida_spring_build.py` 与 `scripts/lida_spring_check.py` 为长发/波波头、呆毛、裙摆、飘带、蝴蝶结配置防穿模 VRM 1.0 SpringBone 与碰撞体。
- 导出最终 `character.blend` 与 `character.vrm`，运行 `scripts/lida_vrm_check.py` 做全项 VRM 1.0 审计，并渲染最终 2×3 穿衣多视角 + 表情特写 + 动作验证图交付用户。
- 参考：[references/en/hair-workflow.md](./references/en/hair-workflow.md) · [references/en/secondary-motion.md](./references/en/secondary-motion.md) · [references/en/automated-checks.md](./references/en/automated-checks.md)

---

## 四、自带脚本速查（`scripts/`）

| 类别 | 脚本文件 |
|---|---|
| **混元 3D 重拓扑与烘焙（本机定制）** | `hunyuan_retopo_bake.py`（默认 `instant-meshes` + 自动焊接 + Cycles 2K 烘焙，可选 `--engine qremeshify`）、`remesh_quad.py`（纯几何四边面，`instant-meshes` / `quadriflow`） |
| **二次元材质与描边** | `lida_cel_toon.py`、`lida_model_toon.py`、`lida_retexture_kit.py` |
| **脸部、眼球、口齿与 ARKit 52** | `lida_face_form.py`、`lida_matchref.py`、`lida_vchin_safe.py`、`lida_face_ratio.py`、`lida_face_weights.py`、`lida_facial_builder.py`、`lida_dental_arch.py`、`lida_mouth_topology.py`、`lida_arkit.py`、`lida_shape_key_sweep.py` |
| **绑骨、手指、穿模与物理骨** | `lida_hand_rig.py`、`lida_joint_check.py`、`lida_rig_motion.py`、`lida_rig_return.py`、`lida_pose_stretch.py`、`lida_cloth_fit.py`、`lida_accessory_fit.py`、`lida_penetration_check.py`、`lida_spring_build.py`、`lida_spring_check.py` |
| **审计与 VRM 1.0 终检** | `lida_model_tools.py`、`lida_vrm_check.py`、`lida_file_check.py`、`lida_reference_check.py`、`lida_rigid_group_check.py`、`lida_evidence_manifest.py` |

> **开源归属声明**：本技能整合与适配了 `Lida-V/3DCharaMakeSkills-Lida` 的制作流程、参考文档与 28 份 Blender 辅助脚本，完整出处与改动说明见 [NOTICE.md](./NOTICE.md)。
