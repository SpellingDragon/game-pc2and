# Tasks: 02-reallive

- [x] 02.1 打通最小可证伪路径：合成 Seen fixture → 提取 → GBK 注入 → 覆盖产物 → 交叉读探针 exit 0（产出 skills/pc2android/scripts/reallive_localization.py 骨架与 tests/fixtures_reallive.py 合成档案构建器） —— 验证：python3 -m unittest tests.test_reallive_localization.TestMinimalPath -v
- [x] 02.2 实现提取器：Seen 字节码文本字段提取、char_len 语法边界、未命中条目字节保真（skills/pc2android/scripts/reallive_localization.py::extract_scripts） —— 验证：python3 -m unittest tests.test_reallive_localization.TestExtract -v
- [x] 02.3 实现注入器：catalog 精确匹配、GBK 重编码、NLS 元数据路线裁决回写 design、跳转偏移重定位（skills/pc2android/scripts/reallive_localization.py::apply_catalog） —— 验证：python3 -m unittest tests.test_reallive_localization.TestApply -v
- [x] 02.4 实现覆盖产物：loose 映射或重打包路线裁决、命名常数、原始 .pk 零改写（skills/pc2android/scripts/reallive_localization.py::build_override_pack） —— 验证：python3 -m unittest tests.test_reallive_localization.TestOverridePack -v
- [x] 02.5 收口入口 localize_reallive_game：报告 schema、哈希不变断言、失败锚三件（skills/pc2android/scripts/reallive_localization.py::localize_reallive_game） —— 验证：python3 -m unittest tests.test_reallive_localization -v

## 三锚（冻结）

- α⁺（正锚）：tests/test_reallive_localization.py::TestMinimalPath::test_reallive_roundtrip —— 验证：python3 -m unittest tests.test_reallive_localization.TestMinimalPath -v
- α⁻（负锚）：test_corrupt_seen_rejected / test_reallive_unmatched_text_preserved / test_reallive_original_hash_changed_rejected —— 验证：python3 -m unittest tests.test_reallive_localization -v
- αᶜ（消费者锚）：pc2android.py 生产调用 localize_reallive_game（经 dispatch） —— 验证：grep -n "localize_game" skills/pc2android/scripts/pc2android.py
