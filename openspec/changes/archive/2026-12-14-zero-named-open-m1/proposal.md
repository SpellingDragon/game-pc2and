# Proposal: zero-named-open-m1

## Why

2026-12-11 `unsupported-engines` 归档与 `v2.8.1` 发布将五台 CrySirror 引擎包（Aoi、Pasture、Artemis、SRPG Studio、Bishop）送入 `~/Downloads` 正式交付目录，同时目录内另有 WillPlus 包（`九人-CrySirror.apk`）。实机安装《新説魔法少女》（SRPG Studio）即暴露冷启动黑屏近一分钟且整局无音乐；全量审计证实，旧版四面验收口径不含音频面、只验跨过首场景且允许把引擎未实现项以「具名 Open / `gap`」放行，导致六台交付包普遍存在未闭环缺口：

- **SRPG Studio**（19 未关闭 SATD / 32–34 `ROOT_MEMBERS` Open / 21 验收 `gap`）：当前交付 APK 整局静音、12 个 `LoadSaveManager` 存读接口全 Open、战备/战斗地图断链、事件指令体统一空回、无设置与回标题、输入仅映 6 键。
- **Bishop**（33 未关闭 SATD / 45 Lua 原生 API Open / 13 `gap`）：整局全静音（零 `PlayAudio`）、游玩遇首条表外指令即 `Blocked` 停机、原生存档未解且游戏内无存档、设置菜单 Disabled、选项与动画未闭环。
- **Artemis**（33 未关闭 SATD / 35 `Route::Open` + 24 `Route::Unsupported` / 16 `gap`）：原生存档具名拒绝、`ui.asb` 缺 `load`/`qsave`/`qload`/`blog` 标签、手机虚拟键缺 F1/F3/F4/F7、无转场/动画时间轴/视频、音频淡入淡出 Open。
- **Pasture**（3 未关闭 SATD / 17 `BEHAVIOURS` Open / 10 动态音频点 Open）：四面验收绕开核心玩法——隔离体检流程 `examination-flow` 整条 Open、画廊/委托行/网络格/技能购买四屏一操作即 Open、193 条条件剧情调度与 9 种故事命令 Open、`save.dat` 未映射恢复 `GameState`。
- **Aoi**（9 未关闭 SATD / 43 Open syscall / 20–22 Open opcode）：整局无 BGM（`0x40` Open）、3 段 Indeo 5 过场视频瞬时跳过、`0x60..0x77`/`0x80`/`0x81` UI 菜单任务树与 `0x52`/`0x53` 精灵站位/转场未建模、`dragon.sav` 无导出导入、`0x07` 等待单位未标定。
- **WillPlus**（`docs/native-api/willplus.md` 8 项 `Partial`）：`lua_Layers:add` 文本样式、`0x01`/`0x09` 运算符、`0x1B` 系统屏、`0x42`/`0x46` 图层属性、`0x56`/`0x5C` 天气语义。

用户已明确裁决：**所有具名 Open 均应视为未达标交付**，本次变更（**M1**）先完成六台全部**可玩闭环具名 Open / Partial 清零**与硬门禁升级，并将 M2 长尾脚本/冷门导出分母显式造册留待 M1 完成并提交后另起变更推进。

## What Changes

1. **交付硬门禁与未达标包撤回（域 `01-delivery-gate`）**：
   - 将 `~/Downloads` 中当前未达标的六台 CrySirror APK 可逆移至 `~/.pc2android/[K1]/` 并记录 SHA-256 清单（不删除样本；对外文档 `CHANGELOG.md` 勘误与新版交付声明严格待本变更全部达标后在域 `08` 统一更新）。
   - 升级交付验收契约与自动化门禁（`tests/test_zero_open_gate.py`、`tests/test_delivery_path.py`、`skills/pc2android/README.md`）：新增**第五平面「音频实机非静音」**、禁止把引擎未实现项记为可放行 `gap`（仅实证原游戏无此能力可记 `absent`）、机器校验 M1 范围内引擎具名 Open/Partial 清零。
2. **六台引擎 M1 可玩闭环清零（域 `02`–`07`，复用单一 CrySirror 集成工作树，按 crate 目录零相交派发 `implement` 子代理写码，计算/编译资源由 Ω 统一串行调度）**：
   - `02-willplus-m1`：一次清零 `crysirror-willplus` 全部 8 项 `Partial` 并补齐集成测试。
   - `03-aoi-m1`：清零 `0x40` BGM、原生存读 `dragon.sav`、UI 菜单 `0x60..0x81`、精灵/转场 `0x52`/`0x53`、`0x07` 等待单位与 `0xe1` 视频（共享视频能力按 ◉ 报批）。
   - `04-pasture-m1`：清零画廊/委托/网络/技能四屏 Open、核心玩法 `examination-flow` 与 `patient-records`/`choice-menus`、游玩路径条件调度与故事命令、`save.dat` 恢复、10 处动态音频点。
   - `05-srpgstudio-m1`：合入已 150/150 全绿的 `CRYSIRROR_SOURCE` 完整音频（M1 最小端到端垂直切片）、清零 `LoadSaveManager` 12 存读入口、战备/战斗地图闭环、核心事件指令体与参数解码、核心 `ROOT_MEMBERS` Open 与按键/设置/回标题。
   - `06-artemis-m1`：清零音频淡入淡出、`ui.asb` `load`/`qsave`/`qload`/`blog` 与手机键位 F1/F3/F4/F7、原生存档与 Pluto 持久化（共享层按 ◉ 报批）、转场/动画/视频（共享层按 ◉ 报批）及游玩可达 `Route::Open` tags。
   - `07-bishop-m1`：清零全套 BGM/SE/语音音频接线、原生存读 `OutputData`/`InputData`、Game 场景表外指令 `Blocked` 停机、选项家族 `0x33`/`0x34`、设置菜单与六单元交互/回标题、`.layout` 动画发布。
   - 每域同时在域 `design.md` 固化**显式 M2 结转清册**（不伪装关闭）。
3. **集成、五平面真机重验与文档统一收口（域 `08-integration-and-delivery`）**：
   - 按台解锁（叶粒度，非整波等待）：每台引擎 M1 清零后即并入 `fork-main-integration`、推送对应 PR、重建 APK 并通过升级后的五平面真机交互验收（含音频实证 + 零可达 Open/Blocked + SHA-256 绑定）。
   - 各台过门后放行入 `~/Downloads`，待六台与 `09.4` 全部真机过门后在最终阶段统一更新 `skills/pc2android/CHANGELOG.md` 等对外发布文档。
4. **译文控制字符清洗与引擎字形防御（新增域 `09-glyph-control-and-l10n-guard`，纳入用户反馈问题）**：
   - 用户反馈基于 KiriKiri2/KAG3 + HY-MT3 打包的 APK 在 `seal_094_08.ks` (`*seal094_08_0054`) 跳转 `seal_094_10.ks` (`#79`) 后因译文含退格控制符 `0x08`（JSON 解码 `\boxed{` 产生 `\x08oxed{`）在 `bold=true` 下触发 `crysirror-scene` `invalid positioned glyph` 致命崩溃；经实跑证实当前最新 HY-MT3 v4 校验、`krkr_localization._sanitize` 与 `crysirror-krkr`/`crysirror-willplus` 均放行该字符。
   - 本域以**零共享 crate 改动**落地三层纵深防御：① `pc2android.py`/`think_leak.py` 拦截非法 Unicode `Cc` 控制字符与结构化/自评泄漏；② `localization_table.py`/`krkr_localization.py` 在旧 `.table.tsv` 回写与 `pc2android-l10n.tsv` 覆盖表出口拦截控制字符；③ `crysirror-krkr/src/natives.rs` 与 `crysirror-willplus/src/vm.rs`（`layout_glyphs`/`with_ruby`）在提交 `glyph_run` 前跳过非排版控制字符；并重建该反馈 KiriKiri 样本在模拟器实操推进原崩溃路径截屏验证。

## Impact

- 涉及仓库：`game-pc2and`（门禁脚本、HY-MT3 校验与本地化回写闸门、验收 harness、OpenSpec 契约、收口文档）与 `CrySirror` fork（六个 M1 引擎适配器 crate 及 `crysirror-krkr` 控制字符渲染防御；任何共享 crate 修改均设 `◉ 共享层报批` 法定停点，未经用户逐项批准绝不触碰）。
- 明确不在 M1 范围内（显式结转至 M2 变更）：当前目标游戏静态与运行时均永不触达的冷门导出/长尾分母（如 Aoi 135 个未达 `AGS.dll` 导出与主机矩阵、Bishop `SATD-bishop-001..009` 未达 Delphi/Win32 原生目标与剩余冷门 Lua 体、SRPG 编辑器/剖析器类冷门 `ROOT_MEMBERS`、Artemis 调试/诊断类 Open tag 与安全政策拒绝项、Pasture 离线长尾分支）。
