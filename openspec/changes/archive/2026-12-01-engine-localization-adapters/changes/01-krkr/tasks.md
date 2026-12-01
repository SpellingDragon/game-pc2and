# Tasks: 01-krkr

- [x] 01.1 打通最小可证伪路径：合成 XP3+.ks fixture → 提取 → 注入 → 覆盖包 → 交叉读探针 exit 0（产出 skills/pc2android/scripts/krkr_localization.py 骨架与 tests/fixtures_krkr.py 合成档案构建器） —— 验证：python3 -m unittest tests.test_krkr_localization.TestMinimalPath -v
- [x] 01.2 实现提取器：.ks 文本单元提取、控制码/标签保真、未命中条目字节保真（skills/pc2android/scripts/krkr_localization.py::extract_scripts） —— 验证：python3 -m unittest tests.test_krkr_localization.TestExtract -v
- [x] 01.3 实现注入器：catalog 精确匹配、多行计数（不注入）、UTF-8 BOM 编码（skills/pc2android/scripts/krkr_localization.py::apply_catalog） —— 验证：python3 -m unittest tests.test_krkr_localization.TestApply -v
- [x] 01.4 实现 XP3 覆盖包 writer：命名常数 <game>-loc.xp3、覆盖语义裁决回写 design（skills/pc2android/scripts/krkr_localization.py::build_override_pack） —— 验证：python3 -m unittest tests.test_krkr_localization.TestOverridePack -v
- [x] 01.5 收口入口 localize_krkr_game：报告 schema、原始档案哈希不变断言、失败锚三件（skills/pc2android/scripts/krkr_localization.py::localize_krkr_game） —— 验证：python3 -m unittest tests.test_krkr_localization -v

## 三锚（冻结）

- α⁺（正锚）：tests/test_krkr_localization.py::TestMinimalPath::test_krkr_roundtrip —— 验证：python3 -m unittest tests.test_krkr_localization.TestMinimalPath -v
- α⁻（负锚）：test_corrupt_xp3_rejected / test_krkr_unmatched_text_preserved / test_krkr_original_hash_changed_rejected —— 验证：python3 -m unittest tests.test_krkr_localization -v
- αᶜ（消费者锚）：pc2android.py 生产调用 localize_krkr_game（经 dispatch） —— 验证：grep -n "localize_game" skills/pc2android/scripts/pc2android.py
