# Tasks: 03-pacing

- [x] 03.1 阻塞测量：RUST_LOG 级分段耗时（capture/serialize/parse/write/system_data）入 acceptance/measurements/ 并冻结预算常数 —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests
- [x] 03.2 卸载：capture_state/序列化/JSON 编解码/persist_system_data 移入线程池（帧线程仅移交与 join）；rebuild 层命令按帧合并 —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests
- [x] 03.3 restore 父链预取（按存档 parent 关系批量解析、预算封顶、缺层具名） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_restore_prefetch_bounded
- [x] 03.4 dirty-tracking：绘制树/碰撞/bar 命令失效条件与跳过（输入指纹不变则跳过） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests
- [x] 03.5 域收口 + L2 save-blocking 预算转绿（阻塞帧数 ≤ 预算） —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed.test_save_blocking_budget -v
- [x] 03.6 系统输入状态复位：system_input_active 全退出路径复位（E5） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_system_input_reset_paths

## 三锚（冻结）

- α⁺（正锚）：test_hardening_save_blocking_budget_recorded / test_hardening_idle_frames_skip_rebuild —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests test_hardening_idle_frames_skip_rebuild
- α⁻（负锚）：test_hardening_idle_cache_invalidates_on_change / test_hardening_restore_prefetch_bounded —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests
- αᶜ（消费者锚）：save_reader/load_reader 相位机调用 + L2 save-blocking —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed.test_save_blocking_budget -vb
