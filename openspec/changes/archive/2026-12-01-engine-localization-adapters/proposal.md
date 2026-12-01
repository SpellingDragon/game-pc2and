# Proposal: engine-localization-adapters

## Why

QLIE 项目侧本地化（生成覆盖 `dataN.pack`、原始档案零改写、引擎无钩子）已交付并实机验收。用户裁定下一步：为可优先试点的引擎准备本地化适配器——KiriKiri、RealLive、Malie、Siglus。四个引擎均为项目侧适配器（提取→注入→重打包→校验），无游戏语料，先静态分析逻辑正确性；实机验收只留钩子不强制。

## What Changes

- 00-core：适配器契约、合成 fixture 工具、CrySirror reader 交叉读探针、症状直译锚（红）。
- 01-krkr：KiriKiri（`.ks` 文本 + XP3 覆盖包 writer）。
- 02-reallive：RealLive（Seen 文本 + NLS/编码重编码 + 覆盖包）。
- 03-malie：Malie（pack 档案 + 文本）。
- 04-siglus：Siglus（Scene.pck + 文本）。

## Non-Goals

- 不改 CrySirror 引擎侧（无翻译钩子、无运行时 JSON）。
- 不重写 QLIE 适配器（`qlie_localization.py` 保持现状，仅作契约参照）。
- 不做实机验收（留钩子与清单，待语料）。
- 不做 NScripter/Majiro/AVG32 等硬骨头引擎（编码封锁，另行立案）。

## Impact

- Affected specs: 新增 orchestration 与五个域 capability spec。
- Affected code: `skills/pc2android/scripts/`（新增 5 模块 + dispatch）、`tests/`（新增域测试与症状直译锚）。
- Risks: 格式理解偏差（交叉读探针对冲）；共享层过度抽象（四独立使用方约束）。
