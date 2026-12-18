# Design: 01-m2-carryover-and-render-derivation

01.1 与 01.2 无文件交集，可在 Wave 1 并发执行（CrySirror 侧仅 01.1 修改 crysirror-scene 并跑 cargo test，且后续 CrySirror 叶严格按波次串行避免同仓并发污染）；render_evidence 针对 CrySirror 五台保持纯标准库自包含归档解析；01.3 汇聚二者后完成五台真机重跑与 Downloads 产物 SHA 同步。

- `01.1` 触碰集：`crates/crysirror-scene/src/layer.rs`, `crates/crysirror-scene/tests/source_crop.rs`, `skills/pc2android/scripts/localization_adapters.py`, `tests/test_localization_adapters.py`
- `01.2` 触碰集：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`
- `01.3` 触碰集：`tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `docs/rendering-evidence-regression.md`
