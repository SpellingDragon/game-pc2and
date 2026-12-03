# Tasks: 00-harness

- [x] 00.1 产出输入轨道组 tests/engine_acceptance/tracks/（title→config、config-scroll-drag、save、load 四轨；坐标以 1280×720 画布为准，键盘导航优先） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestTracks -v
- [x] 00.2 产出 probe 主程序 tests/engine_acceptance/run_probe.py（D6 CLI、report.json schema、黑帧/稳定窗/digest/binary_sha256） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestProbe -v
- [x] 00.3 输出四症状锚（先红）并归档红日志到 acceptance/red/（test_config_volume_fill_progress / test_load_window_no_black / test_load_restores_object_set / test_save_blocking_budget） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed -v
- [x] 00.4 产出区域像素断言与 baselines 重录工具（清单契约 + rect/采样点判定；baseline 数据由 01 验收后重录） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestBaselines -v
- [x] 00.5 产出模拟器验收文档 tests/engine_acceptance/emulator.md 与 tests/engine_acceptance/runtime_evidence.py（manifest 生成 + --selftest） —— 验证：python3 tests/engine_acceptance/runtime_evidence.py --selftest

## 三锚（冻结）

- α⁺（正锚）：test_config_volume_fill_progress —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed -v
- α⁻（负锚）：test_probe_unknown_scenario_rejected / test_probe_missing_game_rejected / test_black_frame_detection_thresholds —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestProbe -v
- αᶜ（消费者锚）：01–03 域 L2 验收命令调用 run_probe.py（跨域引用见各域 tasks 行） —— 验证：grep -rn "run_probe.py" openspec/changes/qlie-pipeline-hardening/changes/01-presentation/tasks.md openspec/changes/qlie-pipeline-hardening/changes/02-save-restore/tasks.md openspec/changes/qlie-pipeline-hardening/changes/03-pacing/tasks.md
