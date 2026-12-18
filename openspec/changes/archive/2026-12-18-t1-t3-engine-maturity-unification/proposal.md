# Proposal: t1-t3-engine-maturity-unification

## Why

当前 4 条后端覆盖 35+ 引擎签名但成熟度断层显著（按 L0–L5 评估存在新旧门禁断层、单作过拟合与老主力脱节）：(1) 结转 03.2 五台（Aoi/Pasture/Artemis/Bishop/WillPlus）无引擎逻辑素材与资源清单推导、未按最新素材级门禁重跑真机，~/Downloads 实存 7 枚 CrySirror APK 均为旧 M2 SHA 漂移（含新説魔法少女），docs/rendering-evidence-regression.md gap 统计过期；(2) Artemis 指纹硬编码 4 个固定分卷换作即败，CrySirror 上游 origin/main 存在 crysirror-scene 既有单测失败未清零；(3) CrySirror 底层 Handled 率 91%–98% 的主力 QLIE/KiriKiri 游离于 open_census 零未裁定清册、render_evidence 素材推导与 test_delivery_path 五平面门禁之外，且 QLIE 在 pc2android.py 寄生维护 15 处源码补丁；(4) T3（RealLive/Malie/Siglus）缺少标准 extract_units 导致无表无法走 hymt3 且 Studio 不可选翻译，Malie/Siglus 运行时覆盖包挂载未接通，localization_engine='krkr' 错落 _PACK 失抽；(5) RGSS 仅支持 RGSS3 且未接入统一 TSV 交付门禁、缺断点续跑与 Studio cheat 暴露，经用户确认全扩至 RGSS1/2/3；(6) Godot 仅支持 Godot 4 + GDScript + 2 个启发式脚本名补丁、无本地化与统一门禁，经用户确认全扩至 Godot 4 与 Godot 3/C#；(7) NW.js preflight 误落入 run_rpgm_preflight、stage_electron 单作硬编码、NW.js/Electron 缺少原生 Node/二进制插件阻断诊断、RMMV/RMMZ/Electron 缺统一交付门禁，且 CLI/文档未显式区分引擎支持分层导致 L1 透传与 L4/L5 生产引擎混为一谈。本变更通过单顶层 6 域多级变更 + 双仓联动，将 T4 以外全部目标引擎统一推进至「契约 + 单测 + 已有 10+1 套样本真机闭环 / 其余引擎零 mock 合成夹具闭环 + 显式分层治理」。

### 用户原话症状

- **P1**：「结转 03.2 五台（Aoi/Pasture/Artemis/Bishop/WillPlus）缺素材与全资源清单推导、未按最新素材级门禁真机重跑，且 ~/Downloads 产物 SHA 与最新验证件漂移、回归文档 gap 统计过期。」
- **P2**：「Artemis 指纹硬编码 4 个固定分卷换作即败，且 CrySirror 上游 origin/main 存在 crysirror-scene 既有单测失败需先清零。」
- **P3**：「CrySirror 主力 QLIE/KiriKiri 游离于 open_census 单层零未裁定清册、素材级推导与五平面真机门禁之外，且 QLIE 寄生 15 处本地源码补丁维护沉重。」
- **P4**：「T3 引擎（RealLive/Malie/Siglus）无表无法走 hymt3、Studio 不暴露翻译选项，Malie/Siglus 缺运行时覆盖包挂载与三台 open-ledger.tsv，且显式 localization_engine='krkr' 错落 _PACK 失抽。」
- **P5**：「全扩 RGSS1/2/3（.rgssad/.rgss2a/.rgss3a 与 .rxdata/.rvdata/.rvdata2 及散装 Data/），补齐断点续跑、Studio cheat 暴露并接入统一 TSV 交付证据门禁。」
- **P6**：「全扩 Godot 4 与 Godot 3/C#，补齐多版本探测、通用 Android 触屏输入、本地化抽取回写与字体回退、以及统一交付门禁。」
- **P7**：「修复 NW.js preflight 误落 run_rpgm_preflight 与 Electron 单作硬编码，新增原生 Node/二进制插件阻断诊断，对齐 RMMV/RMMZ/Electron 门禁，并在 CLI 与文档中显式公开引擎支持分层（Tier 1/2/3）。」

### 必答一问

- 问：本次变更完成后，T4 以外的目标引擎是否还会存在无表无法走 hymt3（约定不翻的 NW.js/Electron 除外）、缺统一零未裁定或素材/资源证据门禁、缺少原生插件阻断诊断/preflight 错分流/单作硬编码指纹、或 L1 透传与 L4/L5 生产引擎混为一谈的成熟度断层？
- 答：不会——结转五台与 QLIE/KiriKiri 补齐真实引擎逻辑素材/资源推导、单层零未裁定 open-ledger.tsv 与统一素材级真机门禁（并修复 Artemis 动态分卷指纹、清零 crysirror-scene 上游既有单测失败、收敛 QLIE 补丁及同步 ~/Downloads 产物 SHA）；RealLive/Malie/Siglus 补齐标准 extract_units 打通 hymt3、Malie/Siglus 运行时覆盖包挂载、账本与 Studio 暴露（并修 krkr 显式适配器优先级）；RGSS1/2/3 全扩接入断点续跑、Studio cheat 与统一 TSV 交付门禁；Godot 4 与 Godot 3/C# 补齐多版本探测、通用触屏输入、本地化抽取回写与统一门禁；NW.js/Electron 修复 preflight 错分流与单作硬编码并落地原生 Node/二进制插件阻断诊断；RMMV/RMMZ/Electron 接入统一门禁并在 CLI 与文档显式分层（Tier 1/2/3），全部本机已有样本完成真机闭环、其余引擎以零 mock 合成夹具完成端到端闭环。

## What Changes

- **01-m2-carryover-and-render-derivation**（M1：结转五台素材推导、上游既有单测与 Downloads SHA 漂移止血）：清零 CrySirror 上游 crysirror-scene 既有 source_crop 单测失败、修复 Artemis 动态分卷指纹与 krkr 显式适配器优先级；在 render_evidence 为结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）实现真实引擎期望素材与全资源清单推导；补齐五台帧/资源门禁绑定与 ~/Downloads SHA 清白门禁，完成五台真机重跑闭环、同步合格 APK（含 SRPG 合并渲染版）并纠偏回归文档。
- **02-qlie-krkr-census-and-gate**（M2：QLIE/KiriKiri 单层零未裁定清册、补丁收敛与素材级真机闭环）：双仓联动补齐 QLIE 与 KiriKiri 的单层零未裁定 open-ledger.tsv 并纳入 open_census 与 CRYSIRROR_CENSUS_ENGINES；收敛 pc2android 中已全量合入 CrySirror fork 的 15 处寄生源码补丁为只读基线校验；补齐 QLIE/KiriKiri 资源与期望素材推导及 test_delivery_path 五平面步骤表，完成两套本机样本真机闭环。
- **03-crysirror-t3-l10n-unification**（M3：RealLive/Malie/Siglus 全链路 hymt3 抽取、覆盖包运行时挂载与零未裁定闭环）：为 RealLive/Malie/Siglus 补齐标准 extract_units 并接入 localization_adapters（can_extract=True）与 Studio 暴露；在 CrySirror 实现 Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载（原档零改写）及三台 open-ledger.tsv 零未裁定清册；解除 pc2android runtime mount pending 占位并补齐三台资源推导与零 mock 合成夹具全链闭环。
- **04-rgss-unified-gate**（M4：RGSS1/2/3 全扩、断点续跑、Studio cheat 与统一 TSV 交付门禁）：全扩 RGSS 管线至 RGSS1（.rgssad/.rxdata/散装 Data/）、RGSS2（.rgss2a/.rvdata/散装 Data/）与 RGSS3（.rgss3a/.rvdata2/散装 Data/），补齐 RGSSAD v1 写回器、Ruby 1.8/1.9 Marshal 兼容、pipeline_state 断点续跑与 Studio cheat/翻译暴露；接入 render_evidence 资源/帧推导与统一 TSV 交付门禁并完成 RGSS3 本机样本/RGSS1-2 合成夹具闭环。
- **05-godot-l10n-and-gate**（M5：Godot 4 与 Godot 3/C# 多版本兼容、通用触屏、本地化与统一门禁）：将 Godot 后端扩展支持 Godot 4、Godot 3（GLES2/GLES3、PoolStringArray、.import/、--no-window）与 Godot 3/4 C#（.csproj/Mono/.NET 工具链前置具名检查）及源码工程目录；落地通用 Android 触屏输入 Autoload 模板取代仅修补 2 个脚本名；新建 godot_localization 实现 .po/.csv/.tscn/.tres/.gd/.cs 文本抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio；接入 render_evidence 与统一 TSV 交付门禁，完成本机 Godot 4.7.2 实导出 + Godot 3/C# 零 mock 合成夹具闭环。
- **06-webview-preflight-and-e2e-closure**（M6：WebView 预检修复/原生插件阻断、引擎分级治理与全量真机总验收口）：修复 NW.js preflight 误落 run_rpgm_preflight 与 stage_electron 单作硬编码；落地原生 Node/二进制插件阻断诊断（webview_preflight）；建立权威引擎支持分层目录（engine_tiers，Tier 1/2/3 与 L0 显式边界）并通过 --list-engines 与 studio_inspect 对外暴露；将 RMMV/RMMZ/Electron 接入统一交付门禁，完成本机 RMMZ/Electron 及全家族真机样本总验闭环、首日症状锚全绿与文档/契约冻结。
