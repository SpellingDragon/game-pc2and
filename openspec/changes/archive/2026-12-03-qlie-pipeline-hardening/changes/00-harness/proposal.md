# Proposal: 00-harness（验收工具与症状锚，启动门）

## 边界与依赖

- 依赖：无（本域为全案启动门）。可用既有资产：`~/.pc2android/crysirror` release 二进制构建流程、`/tmp/qlie-run1` 干净运行目录、既有输入轨道样例（键盘导航/指针）。
- 被依赖方：01-presentation、02-save-restore、03-pacing、04-determinism、05-submission（全部使用本域 probe 与症状锚）。
- 接口面：`tests/engine_acceptance/run_probe.py`（D6 CLI 与 report.json schema）、`tests/engine_acceptance/test_harness.py`、`tests/engine_acceptance/baselines/`（清单与重录工具）、`tests/engine_acceptance/emulator.md`（模拟器流程）、`tests/engine_acceptance/runtime_evidence.py`。
- 禁止事项：不改引擎代码；不引入引擎侧调试开关（探针零入库）；不依赖 /tmp 未登记产物；症状锚不得以布尔状态代替帧证据。

## 目标

1. 建立可复跑的 L2 帧基准工具：输入轨道回放、逐帧采集、黑帧扫描、稳定窗与 digest 报告、区域像素断言。
2. 三症状直译锚先红：`test_config_volume_fill_progress`、`test_load_window_no_black`、`test_load_restores_object_set`、`test_save_blocking_budget`。
3. 模拟器验收流程与 runtime-evidence 生成器落地。

## 非目标

- 不修引擎（这里是红锚与工具）。
- 不做视觉回归的全量截图库（仅冻结 D6 列出的场景）。
