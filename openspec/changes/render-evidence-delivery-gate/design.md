# Design: render-evidence-delivery-gate

## D1 症状与修法

| 症状编号 | 用户原话 | 修法路径 | 承载叶 |
|---|---|---|---|
| P1 | 不应该有纸面通过，能纸面通过说明交付验收流程存在问题。 | ADR-1: 新增 skills/pc2android/scripts/render_evidence.py：按引擎逻辑从游戏数据推导每个画面的期望素材（SRPG 标题=场景表 titleback→runtime.rts PoolSet A slot 11 record 0；地图/单位/窗口按 PoolSet A slot 0、data.dts bulk group 0、UI 表），对实机截图做近黑占比、重复帧与素材匹配（缩放/叠加文字鲁棒），视觉面判定必须绑定素材匹配结果。；ADR-2: test_delivery_path.py 的 _run_delivery 在每一步截图后写 delivery-frames-<engine>.tsv（engine/step/frame/sha256/asset/score/verdict，头部绑定 artifact_sha），失败/近黑/重复/素材未命中的步判红；runtime-evidence 门禁新增帧证据绑定检查，缺失、sha 不匹配、无素材通过或任何 failed 行都阻断，Downloads 交付清白检查同源。；ADR-4: 修复集成树 /private/tmp/wt-audio 的 crysirror-srpgstudio 后重建最终 APK，用加固后的官方 harness 重跑五平面验收并把 delivery-frames 与 runtime-evidence 绑定最终 SHA；其余五台引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri 证据）以新门禁回归，任一重建导致 SHA 变化须对最终产物重跑完整验收，旧包不得留在交付目录。；ADR-5: render_evidence 的期望资源从单一图片素材扩展为分类资源清单（image/audio/video/font/text 等）：按引擎逻辑与游戏数据推导每个状态/整机的期望资源集合与数量，判定“不能多不能少”（缺项与多余项均阻断）；允许登记为 format（如 JPEG→PNG、iv50→Ogg/Theora、音频转码）或 asset（如字体回退/素材替换）的替换，但替换必须通过解码尺寸/画面素材匹配/音频非静音无 Open/视频可解码/字形 missing_glyphs=0 等异常校验；未登记替换、替换异常、缺失或多余一律阻断。harness 产出 delivery-resources-<engine>.tsv 并绑定 artifact SHA，gate 同源校验。 | `01-delivery-evidence-gate#01.1`, `01-delivery-evidence-gate#01.2`, `01-delivery-evidence-gate#01.3`, `03-engine-regression#03.2` |
| P2 | 通过引擎逻辑推导需要渲染的素材，做素材判断。 | ADR-1: 新增 skills/pc2android/scripts/render_evidence.py：按引擎逻辑从游戏数据推导每个画面的期望素材（SRPG 标题=场景表 titleback→runtime.rts PoolSet A slot 11 record 0；地图/单位/窗口按 PoolSet A slot 0、data.dts bulk group 0、UI 表），对实机截图做近黑占比、重复帧与素材匹配（缩放/叠加文字鲁棒），视觉面判定必须绑定素材匹配结果。；ADR-2: test_delivery_path.py 的 _run_delivery 在每一步截图后写 delivery-frames-<engine>.tsv（engine/step/frame/sha256/asset/score/verdict，头部绑定 artifact_sha），失败/近黑/重复/素材未命中的步判红；runtime-evidence 门禁新增帧证据绑定检查，缺失、sha 不匹配、无素材通过或任何 failed 行都阻断，Downloads 交付清白检查同源。；ADR-3: 按零售数据实测映射实现：UI 图形 selector 0→data.dts bulk group 15+group、selector 1→runtime.rts PoolSet C slot=group（selector 2 保持原生 null）；标题场景背景由场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2 返回真实 Picture；graphics_picture 的 draw/drawStretch/drawParts/drawStretchParts 使用真实 PNG/JPG 资源经 HostServices 上传为 Visual::Sprite（含源矩形裁剪与 cache stretch 路径），并修复空帧不清理旧视觉的残留。；ADR-4: 修复集成树 /private/tmp/wt-audio 的 crysirror-srpgstudio 后重建最终 APK，用加固后的官方 harness 重跑五平面验收并把 delivery-frames 与 runtime-evidence 绑定最终 SHA；其余五台引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri 证据）以新门禁回归，任一重建导致 SHA 变化须对最终产物重跑完整验收，旧包不得留在交付目录。；ADR-5: render_evidence 的期望资源从单一图片素材扩展为分类资源清单（image/audio/video/font/text 等）：按引擎逻辑与游戏数据推导每个状态/整机的期望资源集合与数量，判定“不能多不能少”（缺项与多余项均阻断）；允许登记为 format（如 JPEG→PNG、iv50→Ogg/Theora、音频转码）或 asset（如字体回退/素材替换）的替换，但替换必须通过解码尺寸/画面素材匹配/音频非静音无 Open/视频可解码/字形 missing_glyphs=0 等异常校验；未登记替换、替换异常、缺失或多余一律阻断。harness 产出 delivery-resources-<engine>.tsv 并绑定 artifact SHA，gate 同源校验。 | `01-delivery-evidence-gate#01.1`, `01-delivery-evidence-gate#01.2`, `02-srpgstudio-render#02.1`, `02-srpgstudio-render#02.2`, `02-srpgstudio-render#02.3` |
| P3 | 优化验收流程，重新进行验收并修复具体问题，同时回归其他引擎 | ADR-1: 新增 skills/pc2android/scripts/render_evidence.py：按引擎逻辑从游戏数据推导每个画面的期望素材（SRPG 标题=场景表 titleback→runtime.rts PoolSet A slot 11 record 0；地图/单位/窗口按 PoolSet A slot 0、data.dts bulk group 0、UI 表），对实机截图做近黑占比、重复帧与素材匹配（缩放/叠加文字鲁棒），视觉面判定必须绑定素材匹配结果。；ADR-2: test_delivery_path.py 的 _run_delivery 在每一步截图后写 delivery-frames-<engine>.tsv（engine/step/frame/sha256/asset/score/verdict，头部绑定 artifact_sha），失败/近黑/重复/素材未命中的步判红；runtime-evidence 门禁新增帧证据绑定检查，缺失、sha 不匹配、无素材通过或任何 failed 行都阻断，Downloads 交付清白检查同源。；ADR-3: 按零售数据实测映射实现：UI 图形 selector 0→data.dts bulk group 15+group、selector 1→runtime.rts PoolSet C slot=group（selector 2 保持原生 null）；标题场景背景由场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2 返回真实 Picture；graphics_picture 的 draw/drawStretch/drawParts/drawStretchParts 使用真实 PNG/JPG 资源经 HostServices 上传为 Visual::Sprite（含源矩形裁剪与 cache stretch 路径），并修复空帧不清理旧视觉的残留。；ADR-5: render_evidence 的期望资源从单一图片素材扩展为分类资源清单（image/audio/video/font/text 等）：按引擎逻辑与游戏数据推导每个状态/整机的期望资源集合与数量，判定“不能多不能少”（缺项与多余项均阻断）；允许登记为 format（如 JPEG→PNG、iv50→Ogg/Theora、音频转码）或 asset（如字体回退/素材替换）的替换，但替换必须通过解码尺寸/画面素材匹配/音频非静音无 Open/视频可解码/字形 missing_glyphs=0 等异常校验；未登记替换、替换异常、缺失或多余一律阻断。harness 产出 delivery-resources-<engine>.tsv 并绑定 artifact SHA，gate 同源校验。 | `01-delivery-evidence-gate#01.1`, `01-delivery-evidence-gate#01.3`, `01-delivery-evidence-gate#01.4`, `02-srpgstudio-render#02.1` |
| P4 | 新说魔法少女通过交付验收了吗？大量黑屏，几乎不可玩，操作也有循环路径，是模拟器实际操作验收的吗？ | ADR-2: test_delivery_path.py 的 _run_delivery 在每一步截图后写 delivery-frames-<engine>.tsv（engine/step/frame/sha256/asset/score/verdict，头部绑定 artifact_sha），失败/近黑/重复/素材未命中的步判红；runtime-evidence 门禁新增帧证据绑定检查，缺失、sha 不匹配、无素材通过或任何 failed 行都阻断，Downloads 交付清白检查同源。；ADR-3: 按零售数据实测映射实现：UI 图形 selector 0→data.dts bulk group 15+group、selector 1→runtime.rts PoolSet C slot=group（selector 2 保持原生 null）；标题场景背景由场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2 返回真实 Picture；graphics_picture 的 draw/drawStretch/drawParts/drawStretchParts 使用真实 PNG/JPG 资源经 HostServices 上传为 Visual::Sprite（含源矩形裁剪与 cache stretch 路径），并修复空帧不清理旧视觉的残留。；ADR-4: 修复集成树 /private/tmp/wt-audio 的 crysirror-srpgstudio 后重建最终 APK，用加固后的官方 harness 重跑五平面验收并把 delivery-frames 与 runtime-evidence 绑定最终 SHA；其余五台引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri 证据）以新门禁回归，任一重建导致 SHA 变化须对最终产物重跑完整验收，旧包不得留在交付目录。 | `02-srpgstudio-render#02.3`, `03-engine-regression#03.1`, `03-engine-regression#03.2` |
| P5 | 刚刚提到的资源包括图片、音视频、字体等等，不能多不能少，可以做格式替换或者素材替换，但是不能异常 | ADR-5: render_evidence 的期望资源从单一图片素材扩展为分类资源清单（image/audio/video/font/text 等）：按引擎逻辑与游戏数据推导每个状态/整机的期望资源集合与数量，判定“不能多不能少”（缺项与多余项均阻断）；允许登记为 format（如 JPEG→PNG、iv50→Ogg/Theora、音频转码）或 asset（如字体回退/素材替换）的替换，但替换必须通过解码尺寸/画面素材匹配/音频非静音无 Open/视频可解码/字形 missing_glyphs=0 等异常校验；未登记替换、替换异常、缺失或多余一律阻断。harness 产出 delivery-resources-<engine>.tsv 并绑定 artifact SHA，gate 同源校验。 | `01-delivery-evidence-gate#01.4` |

## ADR 架构决策记录

### ADR-1：引擎逻辑推导期望素材 + 实机帧素材匹配取代像素 delta/黑帧阈值/翻译计数替代（常规）

- **决策**：新增 skills/pc2android/scripts/render_evidence.py：按引擎逻辑从游戏数据推导每个画面的期望素材（SRPG 标题=场景表 titleback→runtime.rts PoolSet A slot 11 record 0；地图/单位/窗口按 PoolSet A slot 0、data.dts bulk group 0、UI 表），对实机截图做近黑占比、重复帧与素材匹配（缩放/叠加文字鲁棒），视觉面判定必须绑定素材匹配结果。
- **否决备选方案**：继续用 rendered() 的 mean/颜色数阈值加步骤像素 delta（否决理由：r4 黑底四行文字即可过标题；近黑帧与重复帧没有区分力，正是纸面通过之源。）；只靠人工目视审图（否决理由：不可复跑、无法入机判门禁，历史截图已目视未过却仍记录 pass。）
- **权衡**：素材期望需要随引擎数据格式实现解析与夹具；换来视觉面判定可机算、可复跑、可拒收近黑/缺素材帧。
- **承载叶**：`01-delivery-evidence-gate#01.1`, `01-delivery-evidence-gate#01.2`

### ADR-2：验收证据只认官方 harness 产出并绑定 artifact SHA；自报 TSV 不再可过门禁（常规）

- **决策**：test_delivery_path.py 的 _run_delivery 在每一步截图后写 delivery-frames-<engine>.tsv（engine/step/frame/sha256/asset/score/verdict，头部绑定 artifact_sha），失败/近黑/重复/素材未命中的步判红；runtime-evidence 门禁新增帧证据绑定检查，缺失、sha 不匹配、无素材通过或任何 failed 行都阻断，Downloads 交付清白检查同源。
- **否决备选方案**：继续以手写 runtime-evidence.tsv 的 notes 作为实机证据（否决理由：M1 srpgstudio 手写 pass 与实机截图矛盾，说明自报字段无法证伪。）；只在 harness 输出日志中打印、不落结构化证据（否决理由：门禁无法机器校验步骤与素材匹配，重跑不可逐帧比对。）
- **权衡**：设备验收必须走正式 harness 且不能复用旧包部分结果；换来交付目录中不会保留未通过素材级验收的 APK。
- **承载叶**：`01-delivery-evidence-gate#01.2`, `01-delivery-evidence-gate#01.3`, `03-engine-regression#03.2`

### ADR-3：SRPG Studio 真实图片资源解析与绘制（替换 160×160 占位窗口框）（常规）

- **决策**：按零售数据实测映射实现：UI 图形 selector 0→data.dts bulk group 15+group、selector 1→runtime.rts PoolSet C slot=group（selector 2 保持原生 null）；标题场景背景由场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2 返回真实 Picture；graphics_picture 的 draw/drawStretch/drawParts/drawStretchParts 使用真实 PNG/JPG 资源经 HostServices 上传为 Visual::Sprite（含源矩形裁剪与 cache stretch 路径），并修复空帧不清理旧视觉的残留。
- **否决备选方案**：保留合成窗口框并把黑屏归为已知限制（否决理由：标题背景/选择光标/立绘窗框均为引擎逻辑必需素材，用户判为几乎不可玩。）；在共享渲染层新增第二套图片管线（否决理由：违反 adopt 边界；上传资源并用共享 Visual::Sprite 已足够，无需共享 crate 改动。）
- **权衡**：需解码 data.dts 加密 bulk group 与 runtime.rts 池并维护上传缓存；换来标题/菜单/窗口真实素材渲染且不触碰共享 crate。
- **承载叶**：`02-srpgstudio-render#02.1`, `02-srpgstudio-render#02.2`, `02-srpgstudio-render#02.3`

### ADR-4：SRPG 重建与六引擎按新门禁回归，SHA 变化必须重跑完整验收（高风险）

- **决策**：修复集成树 /private/tmp/wt-audio 的 crysirror-srpgstudio 后重建最终 APK，用加固后的官方 harness 重跑五平面验收并把 delivery-frames 与 runtime-evidence 绑定最终 SHA；其余五台引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri 证据）以新门禁回归，任一重建导致 SHA 变化须对最终产物重跑完整验收，旧包不得留在交付目录。
- **否决备选方案**：只重跑 SRPG，其他引擎沿用旧 runtime-evidence 行（否决理由：新门禁要求帧证据绑定 artifact SHA；不回归则其他引擎在新契约下无有效证据。）；复用旧版 SRPG 截图/证据段（否决理由：AGENTS.md 明确任何 SHA 变化须重跑完整验收，复用旧段即纸面通过。）
- **权衡**：需要多次单模拟器串行实机运行与构建；换来六台引擎在同一素材级证据契约下可审计地交付。
- **承载叶**：`02-srpgstudio-render#02.3`, `03-engine-regression#03.1`, `03-engine-regression#03.2`

### ADR-5：资源清单完整性与替换异常判定：图片/音频/视频/字体等类别由引擎逻辑精确推导，集合数量不能多不能少，允许替换但不得异常（常规）

- **决策**：render_evidence 的期望资源从单一图片素材扩展为分类资源清单（image/audio/video/font/text 等）：按引擎逻辑与游戏数据推导每个状态/整机的期望资源集合与数量，判定“不能多不能少”（缺项与多余项均阻断）；允许登记为 format（如 JPEG→PNG、iv50→Ogg/Theora、音频转码）或 asset（如字体回退/素材替换）的替换，但替换必须通过解码尺寸/画面素材匹配/音频非静音无 Open/视频可解码/字形 missing_glyphs=0 等异常校验；未登记替换、替换异常、缺失或多余一律阻断。harness 产出 delivery-resources-<engine>.tsv 并绑定 artifact SHA，gate 同源校验。
- **否决备选方案**：只校验标题背景图片素材，忽略音频/视频/字体等其他资源类别（否决理由：用户明确资源包含图片、音视频、字体等等，只看图片会漏判静音、缺字/字体异常、视频/音频资源错配等问题。）；把资源集合当成开放式 superset，缺失或多余资源只记录不阻断（否决理由：用户要求不能多不能少；任何缺项或多出的未登记资源都可能意味着素材错配或未授权替换。）；一律禁止格式/素材替换（否决理由：与用户口径冲突：格式替换与素材替换合法，但必须留下替换登记且无异常。）
- **权衡**：需要为每台引擎维护可推导的资源清单与替换登记表，并扩展证据格式；换来对图片/音频/视频/字体的完整性与异常可机判。
- **承载叶**：`01-delivery-evidence-gate#01.4`, `01-delivery-evidence-gate#01.2`, `01-delivery-evidence-gate#01.3`

## 架构组件端口与状态主权增量

- **strict_edges**：开启（闭合拓扑拦截未声明跨模块暗边）

### 模块与端口增量

| 模块 (Op) | 路径前缀 | 端口 (Op / Breaking) | 签名 | 公开符号 | 承载叶 |
|---|---|---|---|---|---|
| `render_evidence` (`+ add`) | `skills/pc2android/scripts/render_evidence.py` | `frame_evidence` (`+ add`, compat) | derive_expected_assets(engine, game_dir) -> dict; match_asset(frame, asset, region=None) -> score; write_frames_manifest/verify_frames_manifest -> list[str] | `derive_expected_assets`, `match_asset`, `verify_frames_manifest`, `derive_expected_resources`, `verify_resource_manifest` | `01-delivery-evidence-gate#01.1` |
| `delivery_harness` (`~ modify`) | `tests/test_delivery_path.py` | `delivery_run` (`~ modify`, compat) | TestDeliveryPath._run_delivery(key) 写入绑定 artifact SHA 的帧证据并在近黑/素材缺失/重复时判红 | `_run_delivery` | `01-delivery-evidence-gate#01.2` |
| `delivery_gate` (`~ modify`) | `tests/test_zero_open_gate.py` | `evidence_bound` (`~ modify`, compat) | evaluate_runtime_evidence_bound(manifest_path, engine) 扩展校验 delivery-frames-<engine>.tsv 的 sha/asset verdict | `evaluate_runtime_evidence_bound` | `01-delivery-evidence-gate#01.3` |
| `pc2android_gate` (`~ modify`) | `skills/pc2android/scripts/pc2android.py` | `delivery_gate_helpers` (`keep`, compat) | evaluate_delivery_steps_zero_open(tsv_text) 与帧证据绑定判定协同 | `evaluate_delivery_steps_zero_open` | `01-delivery-evidence-gate#01.3` |
| `srpg_render` (`~ modify`) | `crates/crysirror-srpgstudio/src/draw.rs` | `graphics_picture` (`~ modify`, compat) | graphics_picture(ctx, record, provider) 真实尺寸与资产；DrawState::commit 上传并提交 Visual::Sprite | `graphics_picture`, `DrawState` | `02-srpgstudio-render#02.2` |
| `srpg_project` (`~ modify`) | `crates/crysirror-srpgstudio/src/project.rs` | `picture_provider` (`~ modify`, compat) | resolve UI/scene picture records to encoded image payload + dimensions | `decode_project_graphics` | `02-srpgstudio-render#02.1` |
| `engine_regression` (`+ add`) | `docs/rendering-evidence-regression.md` | `regression_record` (`+ add`, compat) | docs/rendering-evidence-regression.md 记录六引擎回归命令、结果与证据绑定 | `rendering-evidence-regression` | `03-engine-regression#03.1`, `03-engine-regression#03.2` |

### 依赖边增量

| 依赖边 | Op | 契约 | 理由 | 承载叶 |
|---|---|---|---|---|
| `delivery_harness -> render_evidence` | `+ add` | `derive_expected_assets / match_asset / verify_frames_manifest` | 官方 harness 在每个视觉步用引擎推导期望素材做素材级帧判定并写 manifest | `01-delivery-evidence-gate#01.2` |
| `delivery_gate -> render_evidence` | `+ add` | `verify_frames_manifest` | 交付门禁读取并校验 delivery-frames-<engine>.tsv 与 artifact SHA 绑定 | `01-delivery-evidence-gate#01.3` |
| `delivery_gate -> delivery_harness` | `+ add` | `delivery-frames-<engine>.tsv` | 门禁只接受官方 harness 产出的帧证据格式 | `01-delivery-evidence-gate#01.3` |

### 状态主权表（Authority / Projection）

| 状态ID | 类型 | Op | 载体 | 承载模块 | derived_from | invalidated_by | rebuilt_by | 承载叶 |
|---|---|---|---|---|---|---|---|---|
| `frame_evidence_manifest` | `authority` | `+ add` | `delivery-frames-<engine>.tsv (evidence dir)` | `delivery_harness` | 实机截图 sha256 与素材匹配分数 | APK SHA-256 变化或为新会话 | TestDeliveryPath._run_delivery 全量重跑 | `01-delivery-evidence-gate#01.2` |
| `srpg_picture_asset_cache` | `projection` | `+ add` | `DrawState uploaded picture asset cache (VfsPath by picture key/source rect)` | `srpg_render` | runtime.rts PoolSet A/C 与 data.dts bulk group 15..29 解码资源 | 会话结束/渲染状态重建 | DrawState::commit prepass upload_encoded_image/upload_cell | `02-srpgstudio-render#02.2` |
| `resource_completeness_manifest` | `authority` | `+ add` | `delivery-resources-<engine>.tsv (evidence dir)` | `delivery_harness` | 引擎逻辑推导的分类资源清单（image/audio/video/font）与实机观测/替换登记 | APK SHA-256 变化或资源清单推导变化 | _run_delivery 全量重跑并重写 manifest | `01-delivery-evidence-gate#01.4` |

## 核心逻辑增量（时序分叉与状态机异常三态）

#### 时序分叉 SEQ-FRAME-JUDGE：视觉面判定：黑帧阈值/delta/计数替代 vs 引擎逻辑期望素材匹配+帧证据绑定

- **参与者**：delivery_harness、render_evidence、delivery_gate | **等价性**：`behavioral_change` | **承载叶**：`01-delivery-evidence-gate#01.1`, `01-delivery-evidence-gate#01.2`, `01-delivery-evidence-gate#01.3`
- **共享前置（shared_prefix）**：`delivery_harness -> delivery_harness`: 设备端截取 title/每步 before/after 帧
- **分叉点（divergence_point）**：视觉面通过判据与证据产物

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | 只检查 rendered() 的 mean/颜色阈值与像素 delta/翻译计数，步骤可 gap 挂起，手写 runtime-evidence.tsv 即可 pass | 引擎逻辑推导期望素材（SRPG titleback→PoolSet A slot 11 record 0 等）+ 近黑/重复帧拦截 + 素材匹配分数；harness 产出 delivery-frames-<engine>.tsv 绑定 artifact SHA；门禁缺失/失败/未绑定即阻断 |
| 控制流分支 | `delivery_harness -> delivery_harness`: 用 BLACK_MEAN/颜色数/改变量判通过，无引擎素材期望（r4 黑底文字标题、重复帧、无光标菜单全部 pass）；`delivery_gate -> delivery_gate`: 只校验 runtime-evidence.tsv 6 列自报字段（notes 自报 five-plane passed，无截图/素材校验） | `delivery_harness -> render_evidence`: derive_expected_assets(engine, game_dir) 与 match_asset(step frame, asset)（SRPG 标题必须匹配 titleback 素材）；`delivery_harness -> render_evidence`: 写 delivery-frames-<engine>.tsv（近黑/failed/重复帧判红）；`delivery_gate -> render_evidence`: verify_frames_manifest(path, engine, artifact_sha) 绑定并校验 |

- **共享收尾（shared_suffix）**：`delivery_gate -> delivery_gate`: 输出可交付/阻断判定与证据路径

#### 状态机 SM-FRAME-EVIDENCE：单步帧证据状态机（MISSING→CAPTURED→ASSET_CHECKED→PASSED/BLOCKED）

- **状态集**：`MISSING`, `CAPTURED`, `ASSET_CHECKED`, `PASSED`, `BLOCKED`
- **不变量**：
  - □ 只有 ASSET_CHECKED 且 score≥阈值、非近黑、需变化步非重复帧才可 PASSED
  - □ 无 delivery-frames manifest 或 artifact_sha 不匹配的 runtime-evidence 行一律 BLOCKED

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-CAPTURE` (`+ add`) | `MISSING -> CAPTURED` | `设备截图落盘` / 会话运行且 PNG 可解码 / 记录 frame sha256 与 frame_stats | 截图缺失不写 manifest 行 | 仅当前步状态 | 重拍该步截图 | `01-delivery-evidence-gate#01.2` |
| `T-ASSET` (`+ add`) | `CAPTURED -> ASSET_CHECKED` | `引擎期望素材匹配` / derive_expected_assets 得到期望素材且可解码 / match_asset 计分 + 近黑/重复判定 | 期望素材不可解码时具名失败，不静默降级 | 无持久状态 | 资源解析修复后重跑 | `01-delivery-evidence-gate#01.1` |
| `T-PASS` (`~ modify`) | `ASSET_CHECKED -> PASSED` | `素材与帧质量通过` / score≥阈值 ∧ 非近黑 ∧ 非重复帧 / 写 delivery-frames 行 verdict=passed | 原子追加/覆盖同 step 行 | 无 | 幂等重写 | `01-delivery-evidence-gate#01.2` |
| `T-BLOCK` (`+ add`) | `ASSET_CHECKED -> BLOCKED` | `素材缺失/近黑/重复/证据未绑定` / 任一失败条件 / verdict=failed + 门禁 blocker 阻断交付 | 保留失败帧与分数作为证据 | 无 | 修复渲染或 harness 后整轮重跑 | `01-delivery-evidence-gate#01.3` |

#### 状态机 SM-SRPG-PICTURE：SRPG 图片对象状态机（RECORD→RESOLVED→UPLOADED→DRAWN）

- **状态集**：`RECORD`, `RESOLVED`, `UPLOADED`, `DRAWN`, `MISSING`
- **不变量**：
  - □ Picture.draw* 不得输出 160×160 占位窗口框；必须用真实解码尺寸与编码资源
  - □ selector 2 保持原生 null，不伪造资源

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-RESOLVE` (`+ add`) | `RECORD -> RESOLVED` | `queryUI/getUIImage/getSceneBackgroundImage 解析记录` / selector 0=data group15+group 或 selector 1=PoolSet C slot=group 或场景表映射命中 / 读取真实 PNG/JPG 字节并解码尺寸 | 解码失败具名报错，不缓存坏记录 | 无 | 下次调用重试解析 | `02-srpgstudio-render#02.1` |
| `T-UPLOAD` (`+ add`) | `RESOLVED -> UPLOADED` | `commit prepass` / 资源字节有效且 host upload 返回路径 / upload_encoded_image/upload_cell 上传并缓存 VfsPath | 上传失败使该帧 commit 具名失败 | 缓存仅在成功上传后写入 | 下帧重试上传 | `02-srpgstudio-render#02.2` |
| `T-DRAW` (`~ modify`) | `UPLOADED -> DRAWN` | `draw/drawStretch/drawParts/drawStretchParts/cache stretch` / bounds 有效 / 提交 Visual::Sprite（含裁剪源矩形/alpha） | 无 | 帧视觉随 commit 替换 | 重绘下一帧 | `02-srpgstudio-render#02.2` |
| `T-MISSING` (`keep`) | `RECORD -> MISSING` | `selector 2 或记录缺失` / 原生同分支为 null / 返回 null，不绘制占位图 | 无 | 无 | 不适用（原生 null） | `02-srpgstudio-render#02.1` |

## D2 域表

| 域 | 职责 | 依赖 | 被依赖方 | 接口面 | 禁止 |
|---|---|---|---|---|---|
| 01-delivery-evidence-gate | 新增引擎逻辑推导期望素材与帧素材匹配工具；官方 harness 写 delivery-frames-<engine>.tsv 并在近黑/缺素材/重复帧判红；runtime-evidence 门禁绑定帧证据并拒绝自报通过；更新 README/CHANGELOG。 | 无 | 03-engine-regression | skills/pc2android/scripts/render_evidence.py derive_expected_assets/match_asset/write_frames_manifest/verify_frames_manifest；tests/test_delivery_path.py 输出 delivery-frames-<engine>.tsv；tests/test_zero_open_gate.py evaluate_runtime_evidence_bound 扩展帧证据绑定 | 禁止只查 runtime-evidence 6 列自报字段放行；禁止以翻译计数/像素 delta 单独冒充视觉面通过；禁止 harness 外手写帧证据通过门禁 |
| 02-srpgstudio-render | 在集成树 /private/tmp/wt-audio 修复 crysirror-srpgstudio：解析 selector 0/1 与场景表背景真实图片资源，替换 graphics_picture 占位窗口框为真实上传 Sprite，修复空帧残留与缓存拉伸，使标题背景/选择光标/窗口真实渲染；重建 APK 并用加固 harness 重跑五平面验收。 | 无 | 无 | crates/crysirror-srpgstudio/src/{draw.rs,project.rs,adapter.rs,script_js.rs} 的 Picture 解析与绘制；HostServices::upload_encoded_image/upload_cell；delivery-frames-srpgstudio.tsv | 禁止改动共享 crate（需另走 ADR）；禁止用占位框/160×160 冒充图片；禁止复制零售游戏数据进仓 |
| 03-engine-regression | 按加固后的素材级帧证据门禁回归其他引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri）：统一套件测试、门禁测试、设备 harness 证据绑定最终产物 SHA；更新交付文档与 CHANGELOG。 | 01-delivery-evidence-gate#01.3 | 无 | 六引擎 runtime-evidence 行 + delivery-frames-<engine>.tsv + docs/rendering-evidence-regression.md | 禁止复用旧包部分验收结果；禁止对 SHA 变化的包沿用旧证据；禁止改翻译/术语/模型代码 |

## D3 波次表

| 波次 | 工作项 | 并发与合单依据 | 解锁前置 |
|---|---|---|---|
| W1 | 01-delivery-evidence-gate#01.1 ∥ 02-srpgstudio-render#02.1 | 拓扑波次自动推导与触碰集合单 | S5 主动审阅 --ack 签字与首日红在档 |
| W2 | 01-delivery-evidence-gate#01.2 ∥ 01-delivery-evidence-gate#01.3 ∥ 01-delivery-evidence-gate#01.4 ∥ 02-srpgstudio-render#02.2 | 拓扑波次自动推导与触碰集合单 | W1 前置叶完成落账 |
| W3 | 02-srpgstudio-render#02.3 ∥ 03-engine-regression#03.1 | 拓扑波次自动推导与触碰集合单 | W2 前置叶完成落账 |
| W4 | 03-engine-regression#03.2 | 拓扑波次自动推导与触碰集合单 | W3 前置叶完成落账 |

## D4 合并规则

### 叶级精确写面

- `01-delivery-evidence-gate#01.1`：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`
- `01-delivery-evidence-gate#01.2`：`tests/test_delivery_path.py`
- `01-delivery-evidence-gate#01.3`：`tests/test_zero_open_gate.py`, `skills/pc2android/scripts/pc2android.py`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`
- `01-delivery-evidence-gate#01.4`：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `skills/pc2android/scripts/pc2android.py`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`
- `02-srpgstudio-render#02.1`：`crates/crysirror-srpgstudio/src/project.rs`, `crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/src/script_js.rs`, `crates/crysirror-srpgstudio/src/adapter.rs`, `crates/crysirror-srpgstudio/tests/project.rs`
- `02-srpgstudio-render#02.2`：`crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/tests/title.rs`, `crates/crysirror-srpgstudio/tests/host_api.rs`
- `02-srpgstudio-render#02.3`：`skills/pc2android/scripts/pc2android.py`, `tests/test_delivery_path.py`, `docs/validation/srpgstudio-render-evidence.md`
- `03-engine-regression#03.1`：`tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `docs/rendering-evidence-regression.md`
- `03-engine-regression#03.2`：`docs/rendering-evidence-regression.md`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`

### 架构禁止依赖边

- 禁止依赖边 `render_evidence -> delivery_gate`：证据工具不反向依赖门禁测试
- 禁止依赖边 `render_evidence -> delivery_harness`：证据工具独立于设备 harness，便于合成夹具与离线复跑
- 禁止依赖边 `srpg_render -> delivery_gate`：引擎渲染层不感知验收门禁

## D5 三级验收

- 一级直译症状锚：`python3 -m unittest tests.test_render_evidence_gate -v`（首日红日志 `acceptance/red/render-evidence-day1.log`）
- 域级规格验收：各域 `specs/*/spec.md` 场景与 `acceptance/claims.tsv` 双向闭合
- 叶级三锚验收：每叶绑定正锚、负锚与非测试消费者锚并经 `leaf done` 落账

## 约束

- [C1] (MUST, witness=test) SRPG 标题必须命中引擎推导的场景背景素材：当 对 srpgstudio title 帧做素材判定，则 近黑文字帧判 failed，命中 titleback 素材的帧判 passed
- [C2] (MUST, witness=test) 近黑/纯文字/重复帧不得通过视觉面：当 帧近黑或需变化步帧内容未变，则 判 failed/blocked，不记 passed
- [C3] (MUST, witness=test) runtime-evidence 必须绑定官方 harness 的帧证据：当 校验 runtime-evidence 行与门禁放行，则 缺失/未绑定 sha/失败帧证据阻断；正确绑定通过
- [C4] (MUST, witness=test) 无帧证据的手写 runtime-evidence 行不得通过：当 模拟旧 M1 srpgstudio 手写 pass 行，则 门禁返回 missing/failed blocker
- [C5] (MUST, witness=test) SRPG 标题场景背景与菜单光标窗口解析为真实图片：当 零售/SRPG 数据下调用 getSceneBackgroundImage(0) 与 queryUI/getUIImage，则 返回真实尺寸 Picture 并 commit 出 Visual::Sprite，不出现 160×160 占位框
- [C6] (MUST, witness=test) 空帧不残留旧视觉且缓存拉伸可铺满标题背景：当 一帧无绘制操作或 ScrollBackground cache drawStretchParts，则 旧视觉被移除；背景图片按目标尺寸拉伸提交
- [C7] (MUST, witness=test) 资源清单不能多不能少（图片/音频/视频/字体）：当 校验引擎推导期望资源集合与实机观测/登记资源集合，则 缺项或多余项均返回具名 blocker；完整一致才通过
- [C8] (MUST, witness=test) 允许格式/素材替换但不得异常：当 资源使用 format 或 asset 替换，则 已登记且解码/画面/音频/字形校验通过则放行并记替换；未登记替换或异常替换阻断
