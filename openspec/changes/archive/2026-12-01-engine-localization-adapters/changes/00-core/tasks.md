# Tasks: 00-core

- [x] 00.1 冻结契约基元：产出 skills/pc2android/scripts/localization_core.py（报告 schema 校验 validate_report，缺失键即抛错） —— 验证：python3 -m unittest tests.test_localization_core -v
- [x] 00.2 产出 dispatch：写 skills/pc2android/scripts/localization_dispatch.py（懒 import 白名单路由）并在 pc2android.py 暂存路径接线 localize_game（消费者锚） —— 验证：python3 -m unittest tests.test_localization_dispatch -v
- [x] 00.3 产出合成 fixture 基座 tests/localization_fixtures.py（引擎无关断言工具 hash_tree/报告校验/交叉读调用，按名路由到各域 tests/fixtures_<engine>.py） —— 验证：python3 -m unittest tests.test_localization_fixtures -v
- [x] 00.4 产出交叉读探针 tests/crossread/run_crossread.sh（CrySirror reader 只读 probe，selftest 模式自检） —— 验证：bash tests/crossread/run_crossread.sh selftest
- [x] 00.5 写症状直译锚 tests/test_localization_symptom.py（四引擎端到端，首日红）并归档红日志到 acceptance/red/（◉ 裁决：assert_symptom_red.py 门禁只在首日/回滚态执行；终态以 DoD D1 红→绿双证据收口） —— 验证：python3 -m unittest tests.test_localization_symptom -v

## 三锚（冻结）

- α⁺（正锚）：tests/test_localization_symptom.py::test_all_engines_roundtrip —— 验证：python3 -m unittest tests.test_localization_symptom -v
- α⁻（负锚）：test_symptom_original_archive_hash_changed_rejected / test_symptom_unmatched_text_preserved / test_crossread_mismatch_rejected —— 验证：python3 -m unittest tests.test_localization_symptom -v
- αᶜ（消费者锚）：pc2android.py 生产调用 localization_dispatch.localize_game —— 验证：grep -n "localize_game" skills/pc2android/scripts/pc2android.py
