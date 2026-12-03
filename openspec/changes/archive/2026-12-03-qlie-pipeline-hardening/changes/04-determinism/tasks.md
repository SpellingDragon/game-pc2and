# Tasks: 04-determinism

- [x] 04.1 RNG 两处状态入档与还原（VM 状态 JSON 可选键；旧档缺键确定性默认+日志） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism_rng_tests
- [x] 04.2 随机环分离：帧驱动抖动 vs 时间动画延时独立采样 —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism_tests
- [x] 04.3 restore 时钟对齐与确定性复跑（同输入 ≥10 次同输出） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism_tests
- [x] 04.4 域收口（L1 ×10、01–03 L2 场景不回退） —— 验证：cargo test -p crysirror-qlie

## 三锚（冻结）

- α⁺（正锚）：test_hardening_rng_state_roundtrip / test_hardening_random_rings_separated —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism_rng_tests
- α⁻（负锚）：test_hardening_old_save_without_rng_loads / test_hardening_restore_clock_aligned —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism_tests
- αᶜ（消费者锚）：adapter 帧循环与 save/load 相位机生产读写 —— 验证：grep -n "random_state" crates/crysirror-qlie/src/adapter/save_state.rs crates/crysirror-qlie/src/adapter.rs
