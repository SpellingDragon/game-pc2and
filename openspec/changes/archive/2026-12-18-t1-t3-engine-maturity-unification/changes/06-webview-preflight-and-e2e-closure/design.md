# Design: 06-webview-preflight-and-e2e-closure

06.1 新建独立无反向依赖模块 webview_preflight.py 与 engine_tiers.py，在 Wave 6 与 04.2 并发执行；06.2 在 Wave 9 完成主脚本、显式声明出边 render_evidence→webview_preflight 与统一门禁接线；06.3 在 Wave 10 执行全量真机样本总验、首日症状锚复验与全文档冻结。

- `06.1` 触碰集：`skills/pc2android/scripts/webview_preflight.py`, `skills/pc2android/scripts/engine_tiers.py`, `tests/test_webview_preflight.py`
- `06.2` 触碰集：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/render_evidence.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_webview_preflight.py`, `tests/test_engine_tiers.py`
- `06.3` 触碰集：`docs/rendering-evidence-regression.md`, `docs/auto-translation.md`, `skills/pc2android/README.md`, `skills/pc2android/SKILL.md`, `skills/pc2android/CHANGELOG.md`, `tests/test_engine_maturity_unification.py`, `tests/test_localization_defaults.py`, `tests/test_localization_fixtures.py`
