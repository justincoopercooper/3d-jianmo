---
name: 3d-jianmo
description: >-
  Use when 用户提到 3d-jianmo、高还原三维建模、带发带五官的二次元头模、混元带纹理转 VRM、原画脸型与整身装配、Toon 描边、Blender 眼口结构、物理骨或与 Charakuru 联合制作角色。
---

# 3D-Jianmo：高还原二次元 3D 角色建模工作流（混元 3D + 本地 Blender + Lida-V 精修）

本技能面向**追求高还原二次元颜值与表情动作**的 3D 角色（Blender + VRM 1.0）生产流程。
核心理念来自 `Lida-V/3DCharaMakeSkills-Lida`。优先使用已有原画、原始高模与贴图，保住头型和整身外观。已有模型从对应阶段继续，不默认重新生成。

**头模制作、返修或新增表情先读并执行[中性头模五步门禁](references/neutral-gate.md)，优先于下文通用阶段。** ① 保留原高模和原五官 → ② 官方立绘或指定原设约束颧部、双颊、下颌、侧貌 → ③ 精修眉眼、鼻唇、刘海、发色层次和材质描边 → ④ 展示中性实渲，停下等用户确认当前版本还原度和美观 → ⑤ 只在独立副本制作局部眼口拓扑与表情。`scripts/neutral_gate.py` 逐步登记，续作先查 `status`。确认前不得做表情结构试验或建键；“继续”不放行。

**联合模式**：用户要求 Charakuru 时，先读同级 `charakuru-custom-workflow/SKILL.md` 及其 `references/face-handoff.md`、`references/bake-and-expression-checks.md`（已读不递归调用）。由 Charakuru 统一项目、出图后端、槽位、工作台协议、骨架和表情映射、导出及播放器实测。本技能负责美术与结构，不另跑第二套生成、绑骨或导出。Charakuru 身体图含颈无头，头图无颈；独立流程仍可使用原有全身图。无有效请求只做离线副本。

## 一、核心红线（彻底摆脱「光头白模 + 香蕉条头发」上限）

1. **严禁拿闭眼无眉光头白模当主基准**：
   - 必须以 **「带完整头发 + 带真实二次元五官」的头部三/四视图** 与 **「带完整服装的 T-pose 全身三/四视图」** 作为 3D 生成主基准（仅将易粘连的大蝴蝶结、发夹、武器拆出做独立小件参考图）。
   - 分离头发和脸后**绝对保留原画那张好看的脸型与贴图神韵**，仅在头发遮挡处补齐头皮/耳后/后颈，禁止另行生成光头娃娃头替换。
2. **2D 多视图生图锁死本地 `gpt-image-playground` 真 2K**：
   - 禁止使用会触发 429 或静默降级为 `864×1152` 的通道；所有三/四视图必须实测高清晰度，画风柔和统一（暖褐/原画细线、自然圆润二次元瞳孔、完整发色渐变），经操作者或 200% 头部预检确认还原后再进 3D。
3. **3D 基础生成默认用「混元 3D V3.6 多视图 + 开启纹理生成」**：
   - 在混元 3D 网页端选择 **高模生成 → 图生 3D → 多视图 → 3D 生成 V3.6 → `500k`（或 `50k`）→ 务必开启「纹理生成」**，只下载高模带贴图 GLB。
   - **严禁点击混元网页端「低模拓扑」**（会把模型切碎成多浮岛和大量非流形开口边）。
   - 若用户明确提供 Tripo 模型，同样先核对实际网格和原图。
4. **外观母版保真，中性验收前置**：
   - 头模保留原始面、逐面角 UV 和 Base Color。不全脸焊接、减面、Smart UV 或重投射；2K 设定图不是烘焙目标。正式重烘至少 4K 且不低于源图，低清源必须说明上限。改结构只在确认后获授权的表情副本上进行。
5. **本地零 Tripo 绑骨 + 专属二次元 Toon 描边**：
   - 优先使用本地 Blender Humanoid / Clean Core VRM 1.0 骨架传递（`D:\anime-character-studio\assets\clean_core\`）、Blender Rigify 或免费 AccuRIG 引入标准 VRM 1.0 人形骨（不强制依赖 Tripo Auto-Rig）。
   - **绑骨前后必须建立角色专属二次元 Toon Shader + 轮廓描边**（`scripts/lida_cel_toon.py` / `scripts/lida_model_toon.py`），柔化面部法线彻底消除丑陋的写实鼻影与厚唇阴影，唇色由中央向嘴角自然渐变融入肤色。
6. **视觉审美门禁优先于纯数值**：
   - 不允许只凭数值通过就交差。每个里程碑必须输出 **紧凑 2×3 实渲拼图**（同时包含带材质/描边与灰模线框，不单张狂看几十张图造成上下文膨胀），先确认像原画、好看、无穿模，再进入下一阶段。
7. **提速硬规则（防“token 快但进度慢”）**：
   - **单脚本批处理**：同类操作（改网格 + 改贴图 + 保存 + 渲染多张验证图）合并进 **1 个脚本、1 次 Blender 启动**，禁止每调 1 个参数重启一次 Blender。
   - **2 次不收敛即止损**：说明结构、材质或绑定瓶颈；不靠换图、遮罩或未授权换基底绕过验收。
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

### Stage 3：保留高模、核对眼口与部位组装
- 从原 GLB 的副本组装，先记录实际三角面、绑定底色尺寸、UV 和同机位眼口特写。只读检查原结构，不得提前进入 Stage 6；中性被否决回修静态，不在已失败的眼口版本上继续堆键。
- 仅有明确性能需求时在独立副本使用 [可选重拓扑](./references/hunyuan-local-pipeline.md)。四边面比例和水密不证明表情或清晰度。眼区纹素、原轮廓、发梢与投射单独对照。已减面旧件不能靠放大到 4K 恢复。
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

### Stage 6：眼球、眼睑、口齿与表情系统（默认优先采用已实测锁定的 Pass 3 + Pass 4 通用管线）
- 进入条件：中性头模全视角获准锁版。仅在独立 `motion/` 副本上做；每次局部重建后先对照获准中性，不一致即停。原眼口结构实测可用则保留，不按来源一律切除。
- **默认主力快通道（混元高模头模强烈推荐，~1 分钟一次出商业级全 6 视角表情）**：
  - 直接复用同机 `charakuru-jingxiu` 技能中已跨视角实测锁定的两步通用脚本（发色无关、零角色坐标硬编码，内置无损 `< 100 MB` 自动瘦身封箱，彻底解决混元贴图模糊与侧视闭眼露洞）：
    1. **Pass 3（`pass3_open_topology.py`，~1 分钟）**：35 秒 AI 去刘海 4K 纯净正脸 + 双目 `ECC` 对齐 → 纯 3D 二面角+阶梯深度自动分离脸皮与 3D 立体刘海（3D 刘海改用法线驱动无限锐利 2 阶赛璐珞 MToon + `ToonInk` 配对描边槽，彻底摆脱 UV 拉伸模糊）→ 99.4% 保真流形开窗焊死 `Orbit.R/L` 与 `Lips` + 8K 极坐标眼球 `Globe.R/L` 与 `Linear` 睫毛套 `LashCollar.R/L`（`regression_guard.py` 保障外部轮廓 `0.0 mm` 漂移）。
    2. **Pass 4（`pass4_expressions.py`，~6 秒构建 + 45 秒全 6 视角验收）**：采用经三路并行赛马完胜的 **VRoid / 米哈游规范**：① **浅弧微凹眼球内收 `2.85 mm`** + 眼眶暗封边 + 沿眼眶弦面**纯切向滑移**（根除 `±60° / ±90°` 侧视露洞、前凸屋檐与半闭穿模）；② **焊接 UV 缝统一形变** + 自动识别睫毛上沿收细纤细闭眼线 + `LashCollar` 闭眼后收 `-0.14 mm` + C2 五次平滑眼皮拉伸；③ **3 环水密内卷 3D 唇厚边 + 无缝深腔口腔 + 独立 3D 弧形白上牙与粉红舌头** + 下颌铰链微落；④ 一键写入原子键与 VRM 1.0 便捷键（`blink / blinkLeft / blinkRight / happy_soft / happy_closed / sad / angry / surprised / aa / ih / ou / ee / oh`）并自动校验 `reset_err_mm = 0.000000`。
- **Lida-V 经典手工精修管线（需要扩展 ARKit 52 完美同步或手工雕刻微调时按需叠加）**：
  - 严格按 **眼部（8-1A）→ 口与下颌/齿列（8-1B）→ 综合表情（8-1C）→ 扩展/ARKit 52（8-2）** 顺序推进，可按需调用 `scripts/lida_dental_arch.py`、`scripts/lida_mouth_topology.py`、`scripts/lida_facial_builder.py`、`scripts/lida_arkit.py`、`scripts/lida_shape_key_sweep.py`。
- **混元一体头表情硬规矩（严禁走浮片/补丁捷径）**：
  - **严禁**用肤色浮片（如 `Eyelid_Covers` / 椭圆贴片 / 2D 覆盖遮罩）冒充闭眼或笑眼，**严禁**在未内收的外凸眼球上强推深度公式（会导致 `±90°` 侧视前凸撕洞），**未经视觉验收通过前，严禁覆盖 `viewer/*.vrm`**。
- 参考：[references/en/eye-modeling.md](./references/en/eye-modeling.md) · [references/en/wink-closure.md](./references/en/wink-closure.md) · [references/en/mouth-shapes.md](./references/en/mouth-shapes.md) · [references/en/dental-build.md](./references/en/dental-build.md) · [references/en/expression-adjustment.md](./references/en/expression-adjustment.md)

### Stage 6A：表情收敛结论与全 6 视角导出门禁

- **已实测锁定胜者**：混元高模头模上，**VRoid/米哈游拓扑根治（浅弧内收眼球纯切向滑移 + 焊接 UV 缝形变 + 水密 3D 内卷唇腔与上牙舌头，`pass4_expressions.py`）**在 `0° / ±38° / +60° / ±90°` 全 6 视角压倒性胜过「原样凸眼球直接套 Charakuru `skin-blink-mask`」和「不收眼球仅靠 `head2vrm` 球心骨旋转」，后续新角色直接走该通用主力脚本，不套用旧角色固定索引或颜色阈值。
- 贴图去刘海严禁用 OpenCV 颜色阈值硬抠；统一走 4K AI 无刘海正脸 + 双目 `ECC` 对齐。禁止按单角色颜色写死脸/发分区阈值（如金发、银发、瞳色、肤色）。
- 导出 VRM 前必须高分核验 **全 6 视角对比板（`0° / +38° / -38° / +60° / +90° / -90°`，覆盖 `neutral / blink50 / blink100 / happy_closed / aa`）** 与 **15 表情正视总览**，确认 `neutral` 与原头模 100% 一致、`reset_err_mm = 0.000000`、侧视零露洞零前凸、半闭眼零穿模，并按 `lookAt.type` 核对双瞳位移后才允许导出。
- 脸型保持原画时优先复用 `scripts/lida_matchref.py`；脸偏圆时验收正面叠线、3/4 与灰模。线稿检测不得只认暖褐色，必须兼容黑、灰及其他深色线稿。

### Stage 7：物理摆动骨（Spring Bones）与 VRM 1.0 终检交付
- 使用 `scripts/lida_spring_build.py` 与 `scripts/lida_spring_check.py` 为长发/波波头、呆毛、裙摆、飘带、蝴蝶结配置防穿模 VRM 1.0 SpringBone 与碰撞体。
- 导出最终 `character.blend` 与 `character.vrm`，运行 `scripts/lida_vrm_check.py` 做全项 VRM 1.0 审计，并渲染最终 2×3 穿衣多视角 + 表情特写 + 动作验证图交付用户。
- 参考：[references/en/hair-workflow.md](./references/en/hair-workflow.md) · [references/en/secondary-motion.md](./references/en/secondary-motion.md) · [references/en/automated-checks.md](./references/en/automated-checks.md)

---

## 四、自带脚本速查（`scripts/`）

| 类别 | 脚本文件 |
|---|---|
| **可选派生件** | `hunyuan_retopo_bake.py`（非脸副本或独立预览）、`remesh_quad.py`（纯几何四边面，不用于正式头模） |
| **二次元材质与描边** | `lida_cel_toon.py`、`lida_model_toon.py`、`lida_retexture_kit.py` |
| **脸部、眼球、口齿与 ARKit 52** | `lida_face_form.py`、`lida_matchref.py`、`lida_vchin_safe.py`、`lida_face_ratio.py`、`lida_face_weights.py`、`lida_facial_builder.py`、`lida_dental_arch.py`、`lida_mouth_topology.py`、`lida_arkit.py`、`lida_shape_key_sweep.py` |
| **绑骨、手指、穿模与物理骨** | `lida_hand_rig.py`、`lida_joint_check.py`、`lida_rig_motion.py`、`lida_rig_return.py`、`lida_pose_stretch.py`、`lida_cloth_fit.py`、`lida_accessory_fit.py`、`lida_penetration_check.py`、`lida_spring_build.py`、`lida_spring_check.py` |
| **审计与 VRM 1.0 终检** | `lida_model_tools.py`、`lida_vrm_check.py`、`lida_file_check.py`、`lida_reference_check.py`、`lida_rigid_group_check.py`、`lida_evidence_manifest.py` |

> **开源归属声明**：本技能整合与适配了 `Lida-V/3DCharaMakeSkills-Lida` 的制作流程、参考文档与 28 份 Blender 辅助脚本，完整出处与改动说明见 [NOTICE.md](./NOTICE.md)。
