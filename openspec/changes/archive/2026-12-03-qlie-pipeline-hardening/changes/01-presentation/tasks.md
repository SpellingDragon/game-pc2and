# Tasks: 01-presentation

- [x] 01.1 最小可证伪切片：fill 进度几何纯函数与 bar 拥有绘制（内容：水平/垂直裁剪、零值不绘、满值整段；重开一致性锚） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_volume_fill_geometry test_hardening_bar_fill_zero_and_full test_hardening_presentation_reopen_consistent
- [x] 01.2 bar 唯一渲染源完整化：track/fill/thumb 全部由 bar 输出（子对象自绘停用；零画布 thumb 中心锚定；反汇编核对回写 design） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_bar_fill_zero_and_full
- [x] 01.3 碰撞/UI rect 单一空间：collision quad 用本帧采样树、btn 控件 rect 与绘制同源；位姿查询空间收口（A5）；命中预算全局化（D4） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_title_button_hit_matches_draw test_hardening_position_query_space test_hardening_hit_budget_global
- [x] 01.4 fail-open 收敛：pending mask 不以全幅 AABB 代发布（fail-closed）、Layer() 空 spec 具名错误（区分 NotApplied 与缺失） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_hit_mask_pending_not_full_aabb test_hardening_missing_layer_named_error
- [x] 01.5 滚动条交互链与 L2 转绿：slider change→pending_change→列表滚动；CONFIG 音量区可达 —— 验证：python3 -m unittest tests.engine_acceptance.test_harness.TestProbe.test_config_scroll_probe -v
- [x] 01.6 域收口：L1 全绿重复 ≥10 次、L2 config-volume/config-scroll 回绿、零探针 grep —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_

## 三锚（冻结）

- α⁺（正锚）：test_hardening_volume_fill_geometry / test_hardening_title_button_hit_matches_draw（render.rs 内 `#[cfg(test)]` 模块，锚名逐字符冻结） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_volume_fill_geometry test_hardening_title_button_hit_matches_draw
- α⁻（负锚）：test_hardening_bar_fill_zero_and_full / test_hardening_hit_mask_pending_not_full_aabb / test_hardening_missing_layer_named_error —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_bar_fill_zero_and_full test_hardening_hit_mask_pending_not_full_aabb test_hardening_missing_layer_named_error
- αᶜ（消费者锚）：update_bars 由 render 生产路径调用 + L2 config-volume/config-scroll 场景消费 —— 验证：python3 tests/engine_acceptance/run_probe.py --binary /Users/pengweiye/.pc2android/crysirror/target/release/crysirror --game /tmp/qlie-run1 --scenario config-scroll --out /tmp/probe-01b
