<!-- 只编排：本文件仅列域与收尾项；启动门：逻辑执行计划签字且首日红在档；波次=汇报分组，解锁=依赖入 main -->

```mermaid
graph TD
  W0["W0: 逻辑计划签字与首日红"] --> W1["W1: 01-m2-carryover-and-render-derivation#01.1, 01-m2-carryover-and-render-derivation#01.2"]
  W1 --> W2["W2: 01-m2-carryover-and-render-derivation#01.3, 02-qlie-krkr-census-and-gate#02.1"]
  W2 --> W3["W3: 02-qlie-krkr-census-and-gate#02.2, 03-crysirror-t3-l10n-unification#03.1"]
  W3 --> W4["W4: 02-qlie-krkr-census-and-gate#02.3, 03-crysirror-t3-l10n-unification#03.2, 04-rgss-unified-gate#04.1"]
  W4 --> W5["W5: 03-crysirror-t3-l10n-unification#03.3, 05-godot-l10n-and-gate#05.1"]
  W5 --> W6["W6: 04-rgss-unified-gate#04.2, 06-webview-preflight-and-e2e-closure#06.1"]
  W6 --> W7["W7: 04-rgss-unified-gate#04.3, 05-godot-l10n-and-gate#05.2"]
  W7 --> W8["W8: 05-godot-l10n-and-gate#05.3"]
  W8 --> W9["W9: 06-webview-preflight-and-e2e-closure#06.2"]
  W9 --> W10["W10: 06-webview-preflight-and-e2e-closure#06.3"]
  W10 --> WF["F1-F4 收尾门禁"]
```

- [x] 01 域 changes/01-m2-carryover-and-render-derivation/：清零 CrySirror 上游 crysirror-scene 既有 source_crop 单测失败、修复 Artemis 动态分卷指纹与 krkr 显式适配器优先级；在 render_evidence 为结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）实现真实引擎期望素材与全资源清单推导；补齐五台帧/资源门禁绑定与 ~/Downloads SHA 清白门禁，完成五台真机重跑闭环、同步合格 APK（含 SRPG 合并渲染版）并纠偏回归文档。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] 02 域 changes/02-qlie-krkr-census-and-gate/：双仓联动补齐 QLIE 与 KiriKiri 的单层零未裁定 open-ledger.tsv 并纳入 open_census 与 CRYSIRROR_CENSUS_ENGINES；收敛 pc2android 中已全量合入 CrySirror fork 的 15 处寄生源码补丁为只读基线校验；补齐 QLIE/KiriKiri 资源与期望素材推导及 test_delivery_path 五平面步骤表，完成两套本机样本真机闭环。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] 03 域 changes/03-crysirror-t3-l10n-unification/：为 RealLive/Malie/Siglus 补齐标准 extract_units 并接入 localization_adapters（can_extract=True）与 Studio 暴露；在 CrySirror 实现 Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载（原档零改写）及三台 open-ledger.tsv 零未裁定清册；解除 pc2android runtime mount pending 占位并补齐三台资源推导与零 mock 合成夹具全链闭环。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] 04 域 changes/04-rgss-unified-gate/：全扩 RGSS 管线至 RGSS1（.rgssad/.rxdata/散装 Data/）、RGSS2（.rgss2a/.rvdata/散装 Data/）与 RGSS3（.rgss3a/.rvdata2/散装 Data/），补齐 RGSSAD v1 写回器、Ruby 1.8/1.9 Marshal 兼容、pipeline_state 断点续跑与 Studio cheat/翻译暴露；接入 render_evidence 资源/帧推导与统一 TSV 交付门禁并完成 RGSS3 本机样本/RGSS1-2 合成夹具闭环。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] 05 域 changes/05-godot-l10n-and-gate/：将 Godot 后端扩展支持 Godot 4、Godot 3（GLES2/GLES3、PoolStringArray、.import/、--no-window）与 Godot 3/4 C#（.csproj/Mono/.NET 工具链前置具名检查）及源码工程目录；落地通用 Android 触屏输入 Autoload 模板取代仅修补 2 个脚本名；新建 godot_localization 实现 .po/.csv/.tscn/.tres/.gd/.cs 文本抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio；接入 render_evidence 与统一 TSV 交付门禁，完成本机 Godot 4.7.2 实导出 + Godot 3/C# 零 mock 合成夹具闭环。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] 06 域 changes/06-webview-preflight-and-e2e-closure/：修复 NW.js preflight 误落 run_rpgm_preflight 与 stage_electron 单作硬编码；落地原生 Node/二进制插件阻断诊断（webview_preflight）；建立权威引擎支持分层目录（engine_tiers，Tier 1/2/3 与 L0 显式边界）并通过 --list-engines 与 studio_inspect 对外暴露；将 RMMV/RMMZ/Electron 接入统一交付门禁，完成本机 RMMZ/Electron 及全家族真机样本总验闭环、首日症状锚全绿与文档/契约冻结。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/t1-t3-engine-maturity-unification
- [x] F1 基线外零改动：写面仅允许 openspec, skills, tests, docs, tools —— 验证：test -z "$(git diff --name-only HEAD -- . ':!openspec' ':!skills' ':!tests' ':!docs' ':!tools')"
- [x] F2 全量门禁：结构审查与见证校验全绿 —— 验证：bash scripts/validate.sh review openspec/changes/t1-t3-engine-maturity-unification && bash scripts/validate.sh witness openspec/changes/t1-t3-engine-maturity-unification
- [x] F3 DoD 逐条：直译锚转绿、承诺表与独立验证放行 —— 验证：bash scripts/validate.sh claims openspec/changes/t1-t3-engine-maturity-unification f && bash scripts/validate.sh verify openspec/changes/t1-t3-engine-maturity-unification f
- [x] F4 归档待裁：生成完成导览并停于法定停点待用户明示 —— 验证：bash scripts/validate.sh review openspec/changes/t1-t3-engine-maturity-unification
