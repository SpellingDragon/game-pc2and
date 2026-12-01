# Tasks: 04-siglus

- [x] 04.1 打通最小可证伪路径：合成 pck fixture → 提取 → UTF-16LE 注入 → 覆盖产物 → 交叉读探针 exit 0（产出 skills/pc2android/scripts/siglus_localization.py 骨架与 tests/fixtures_siglus.py 合成档案构建器） —— 验证：python3 -m unittest tests.test_siglus_localization.TestMinimalPath -v
- [x] 04.2 实现提取器：Scene.pck 读取、场景文本提取、未命中条目字节保真（skills/pc2android/scripts/siglus_localization.py::extract_scripts） —— 验证：python3 -m unittest tests.test_siglus_localization.TestExtract -v
- [x] 04.3 实现注入器：catalog 精确匹配、多行计数（不注入）、UTF-16LE 编码（BOM 容忍，裁决 04#4）（skills/pc2android/scripts/siglus_localization.py::apply_catalog） —— 验证：python3 -m unittest tests.test_siglus_localization.TestApply -v
- [x] 04.4 实现覆盖产物：加密容器写侧复刻、命名常数、覆盖语义裁决回写 design（skills/pc2android/scripts/siglus_localization.py::build_override_pack） —— 验证：python3 -m unittest tests.test_siglus_localization.TestOverridePack -v
- [x] 04.5 收口入口 localize_siglus_game：报告 schema、哈希不变断言、失败锚三件（skills/pc2android/scripts/siglus_localization.py::localize_siglus_game） —— 验证：python3 -m unittest tests.test_siglus_localization -v

## 三锚（冻结）

- α⁺（正锚）：tests/test_siglus_localization.py::TestMinimalPath::test_siglus_roundtrip —— 验证：python3 -m unittest tests.test_siglus_localization.TestMinimalPath -v
- α⁻（负锚）：test_corrupt_pck_rejected / test_siglus_unmatched_text_preserved / test_siglus_original_hash_changed_rejected —— 验证：python3 -m unittest tests.test_siglus_localization -v
- αᶜ（消费者锚）：pc2android.py 生产调用 localize_siglus_game（经 dispatch） —— 验证：grep -n "localize_game" skills/pc2android/scripts/pc2android.py
