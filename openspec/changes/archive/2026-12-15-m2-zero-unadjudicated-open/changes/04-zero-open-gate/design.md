# Design: 04-zero-open-gate

先立扫描器与红锚测试，再等 01/02 域落账后转绿，最后切入交付评估与真机证据绑定。c7 能力重叠裁决：扩展主 spec delivery-gate 的 MODIFIED delta——旧「零 M1 具名 Open 静态与证据硬门禁」升级为单层零未裁定五类裁定门禁（原 C5 语义被替代）；主 spec「未达标旧包可逆移出与文档延迟更新」（C4）与「五平面真机交互验收与 WillPlus 接入」（C6）条款保留不变。

- `04.1` 触碰集：`skills/pc2android/scripts/open_census.py`, `tests/test_open_census_core.py`
- `04.2` 触碰集：`tests/test_open_census_core.py`, `tests/test_zero_open_gate.py`
- `04.3` 触碰集：`skills/pc2android/scripts/resource_preprocess.py`, `skills/pc2android/scripts/open_census.py`, `tests/test_resource_preprocess.py`, `tests/test_open_census_preprocess.py`
- `04.4` 触碰集：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/open_census.py`, `tests/test_open_census_delivery.py`, `tests/test_delivery_path.py`
- `04.5` 触碰集：`skills/pc2android/CHANGELOG.md`, `skills/pc2android/README.md`, `tests/test_open_census_release.py`
- `04.6` 触碰集：`openspec/changes/m2-zero-unadjudicated-open/acceptance/runtime-evidence.tsv`, `tests/test_open_census_evidence.py`, `tests/test_delivery_path.py`
