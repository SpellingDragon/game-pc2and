# Proposal: 01-delivery-gate

## Why

旧版 `skills/pc2android/README.md` 与 `tests/test_delivery_path.py` 的四面验收不含音频面、只验跨过首场景且允许把引擎未实现项记为可放行 `gap`，导致带大量具名 Open 与静音/停机缺陷的 APK 流入 `~/Downloads`。本域先将六台未达标旧包可逆移出 `~/Downloads`，并建立「零 M1 具名 Open + 五平面实机验收（含音频非静音）」的硬门禁。

## 边界与依赖

- **依赖**：无（W0 首发，零上游依赖）。
- **被依赖**：`08-integration-and-delivery`（`08.1`–`08.6` 依赖 `01.3` 五平面 harness 与 `01.2` 门禁脚本）；W1 引擎域启动门参考 `01.2` 首日红锚。
- **接口面**：`tests/test_zero_open_gate.py`（提供 `evaluate_engine_m1_gate`、`assert_downloads_clean`、`verify_audio_evidence` 与六台 M1 门禁直译测试）、`tests/test_delivery_path.py`（新增 `test_willplus_delivery_path`、五平面音频非静音校验与引擎侧 `gap` 阻断）、`skills/pc2android/README.md`（升级验收与交付门禁条款；不提前写 `CHANGELOG.md` 对外交付声明）。
- **禁止**：严禁删除未达标旧 APK（仅可逆移动至 `~/.pc2android/[K1]/` 并记 SHA-256）；严禁修改 `skills/pc2android/CHANGELOG.md` 宣称已达标；严禁触碰 CrySirror 仓库文件或用户未提交的 `desktop/Launch.py` 等 studio WIP。
