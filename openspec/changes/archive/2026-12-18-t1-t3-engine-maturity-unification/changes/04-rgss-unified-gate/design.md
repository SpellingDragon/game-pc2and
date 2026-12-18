# Design: 04-rgss-unified-gate

04.1 聚焦底层归档与 Marshal 模块，在 Wave 4 与 02.3/03.2 并发执行；04.2 在 03.3 后于 Wave 6 完成主管线（扩展既有 run_rgss3_pipeline 接入 .pc2android-state.json 断点续跑）/Studio/适配器集成；04.3 在 Wave 7 通过显式声明出边 render_evidence→rgss_archive 复用 Archive 完成资源推导与统一 TSV 门禁闭环。

- `04.1` 触碰集：`skills/pc2android/scripts/rgss3_archive.py`, `skills/pc2android/scripts/rgss3_localization.py`, `tests/test_rgss3_pack.py`, `tests/test_rgss3_localization.py`
- `04.2` 触碰集：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_rgss3_engine.py`, `tests/test_studio_options_catalog.py`
- `04.3` 触碰集：`skills/pc2android/scripts/render_evidence.py`, `tools/rgss3_runtime_evidence.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_rgss3_device.py`
