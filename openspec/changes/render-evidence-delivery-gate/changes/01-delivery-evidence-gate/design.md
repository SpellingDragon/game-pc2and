# Design: 01-delivery-evidence-gate

render_evidence 为纯标准库脚本；SRPG 期望素材由 runtime.rts PoolSet A slot 11 record 0 实测推导；其他引擎先落近黑/重复帧硬门与 manifest 契约，具体素材 registry 可扩展。

- `01.1` 触碰集：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`
- `01.2` 触碰集：`tests/test_delivery_path.py`
- `01.3` 触碰集：`tests/test_zero_open_gate.py`, `skills/pc2android/scripts/pc2android.py`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`
- `01.4` 触碰集：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `skills/pc2android/scripts/pc2android.py`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`
