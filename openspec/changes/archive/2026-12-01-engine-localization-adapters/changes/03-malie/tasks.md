# Tasks: 03-malie

- [x] 03.1 打通最小可证伪路径：合成 pack fixture → 提取 → UTF-8 注入 → 覆盖包 → 交叉读探针 exit 0（产出 skills/pc2android/scripts/malie_localization.py 骨架与 tests/fixtures_malie.py 合成档案构建器） —— 验证：python3 -m unittest tests.test_malie_localization.TestMinimalPath -v
- [x] 03.2 实现提取器：pack 档案读取、文本条目提取、未命中条目字节保真（skills/pc2android/scripts/malie_localization.py::extract_scripts） —— 验证：python3 -m unittest tests.test_malie_localization.TestExtract -v
- [x] 03.3 实现注入器：catalog 精确匹配、多行计数（不注入）、UTF-8 编码（skills/pc2android/scripts/malie_localization.py::apply_catalog） —— 验证：python3 -m unittest tests.test_malie_localization.TestApply -v
- [x] 03.4 实现覆盖包 writer：加密/压缩复刻、命名常数 <game>-loc.pack、覆盖语义裁决回写 design（skills/pc2android/scripts/malie_localization.py::build_override_pack） —— 验证：python3 -m unittest tests.test_malie_localization.TestOverridePack -v
- [x] 03.5 收口入口 localize_malie_game：报告 schema、哈希不变断言、失败锚三件（skills/pc2android/scripts/malie_localization.py::localize_malie_game） —— 验证：python3 -m unittest tests.test_malie_localization -v

## 三锚（冻结）

- α⁺（正锚）：tests/test_malie_localization.py::TestMinimalPath::test_malie_roundtrip —— 验证：python3 -m unittest tests.test_malie_localization.TestMinimalPath -v
- α⁻（负锚）：test_corrupt_pack_rejected / test_malie_unmatched_text_preserved / test_malie_original_hash_changed_rejected —— 验证：python3 -m unittest tests.test_malie_localization -v
- αᶜ（消费者锚）：pc2android.py 生产调用 localize_malie_game（经 dispatch） —— 验证：grep -n "localize_game" skills/pc2android/scripts/pc2android.py
