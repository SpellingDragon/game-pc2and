# Design: 05-godot-l10n-and-gate

05.1 仅改 godot_backend.py、templates/godot/、tests/test_godot_backend.py（适配既有 GodotBackendTests）并新增 tests/test_godot_multi_version.py（TestGodotMultiVersion 满足 closure.py Test* 索引规则），在 Wave 5 与 03.3 并行；05.2 在 04.2 后于 Wave 7 新增 godot_localization.py 并接入适配器与 Studio（与 04.3 文件零重叠同波并行）；05.3 在 Wave 8 由 render_evidence.py 以纯标准库自包含只读解析 Godot PCK/工程目录（严禁反向导入 godot_backend，单向由 godot_backend→render_evidence 接入统一交付门禁）。

- `05.1` 触碰集：`skills/pc2android/scripts/godot_backend.py`, `skills/pc2android/templates/godot/export_presets.cfg`, `skills/pc2android/templates/godot/export_presets_v3.cfg`, `skills/pc2android/templates/godot/pc2a_touch_overlay.gd`, `tests/test_godot_backend.py`, `tests/test_godot_multi_version.py`
- `05.2` 触碰集：`skills/pc2android/scripts/godot_localization.py`, `skills/pc2android/scripts/godot_backend.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_godot_l10n_and_gate.py`
- `05.3` 触碰集：`skills/pc2android/scripts/render_evidence.py`, `skills/pc2android/scripts/godot_backend.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_godot_l10n_and_gate.py`
