# Design: 03-engine-regression

先跑各引擎 --release crate 测试与 Python 门禁单测，再用加固 harness 对每台最终 APK 做设备验收；无具体素材 registry 的引擎先以近黑/重复帧硬门+既有专项素材断言为准，并在回归文档具名说明。

- `03.1` 触碰集：`tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `docs/rendering-evidence-regression.md`
- `03.2` 触碰集：`docs/rendering-evidence-regression.md`, `skills/pc2android/README.md`, `skills/pc2android/CHANGELOG.md`
