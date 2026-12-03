# Tasks: 02-save-restore

- [x] 02.1 恢复矩阵不变量：kind→Phases 表与 save 字段清单同源，缺项具名失败（枚举样例覆盖全部 kind）；格式与快照锚同叶冻结（`test_hardening_save_format_stable`、`test_hardening_snapshot_nesting_observed`） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- [x] 02.2 motion 时间线入档：补间不冻结、seek/时长恢复、?p 与绘制同钟 —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_motion_timeline_restored
- [x] 02.3 theora/media 与 capture 过渡恢复（Media Phase + transition 入档面） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_media_capture_restored
- [x] 02.4 generator 内容重放：Group 构建参数入档并同序重放；非相机 generator 绑定对象自身层（与原 generator 绑定实现对齐，禁空子层） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_generator_content_restored
- [x] 02.5 事务化读档：失败回滚上一可见状态、cover Drop 清理、日志含 step/id/kind；缓存/媒体时钟重建（B7）；cover 顶端权威（E2） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- [x] 02.6 缩略图可见根（Game+System）、id 稳定序（保存序号重分配）、相机/anchor 重挂（E3） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- [x] 02.7 域收口 + L2 load-window / load-object-set 转绿（黑帧=0 ∧ cover 窗 ∧ 对象集合一致；round-4 obs-16：cover 稳定窗判据须钉到含末帧/重建后的窗口，实现于 run_probe 的 rebuild_window 语义内） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed -v

## 三锚（冻结）

- α⁺（正锚）：test_hardening_restore_matrix_covers_saved_fields / test_hardening_load_roundtrip_object_set —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- α⁻（负锚）：test_hardening_load_failure_rolls_back / test_hardening_missing_phase_matrix_entry_fails / test_hardening_restore_id_order_stable —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- αᶜ（消费者锚）：load_reader 生产相位机调用 begin_restore/poll_rebuild + L2 load-window —— 验证：python3 tests/engine_acceptance/run_probe.py --binary /Users/pengweiye/.pc2android/crysirror/target/release/crysirror --game /tmp/qlie-run1 --scenario load-window --out /tmp/probe-02b
