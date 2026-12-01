# Design: 00-core

## 技术要点

- 报告 schema（D6 冻结）：`localization_core.validate_report(report)` 校验键集 `{engine, scripts_total, matched, multiline, unmatched, override_path, original_unchanged, encoding}`，缺失或类型不符即抛错；`original_unchanged` 必须为 True。
- dispatch：`localize_game` 按 engine 懒 import 四引擎模块并转调 `localize_<engine>_game`；engine 取值白名单 `{krkr, reallive, malie, siglus}`，未知值抛 `ValueError`。
- fixture 工具：每引擎一个最小合成档案构建器（确定性字节），产出含「命中条目 + 未命中条目 + 原始档案」的临时游戏根；提供 `hash_tree(game_root)` 供哈希不变断言。
- 交叉读探针：`run_crossread.sh` selftest 模式 exit 0 自检；正常模式构建一次性 Rust probe（引用 `~/.pc2android/crysirror` 对应引擎 reader crate，产出不入库）解析覆盖包，解析成功 exit 0。CrySirror 树只读——probe 放独立临时 crate 目录。
- 症状直译锚：`tests/test_localization_symptom.py` 断言四引擎端到端（fixture→覆盖包→译文回读一致→未命中保真→原始字节不变→零钩子）；实现完成前红（首日红日志入 `acceptance/red/`）。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`tests/test_localization_symptom.py::test_all_engines_roundtrip`（四引擎端到端直译测试）。
- α⁻（负锚）：`tests/test_localization_symptom.py::test_symptom_original_archive_hash_changed_rejected`、`test_symptom_unmatched_text_preserved`、`test_crossread_mismatch_rejected`（具名错误路径）。
- αᶜ（消费者锚）：`pc2android.py` 暂存路径生产调用 `localization_dispatch.localize_game`（grep 可证，非测试直调）。
