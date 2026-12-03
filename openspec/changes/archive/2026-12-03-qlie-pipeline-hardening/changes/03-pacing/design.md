# Design: 03-pacing

## 技术要点

- 测量先行：以既有 profile/CRYSIRROR_OFFSCREEN_PACING_MS 之外不新增开关——用 `RUST_LOG=qlie_pacing=info` 输出各段耗时（capture/serialize/parse/write），数值记 acceptance/measurements/ 台账（非代码开关，属日志级别）。
- 卸载：`capture_state` 的机器快照、envelope 编解码、JSON 双解析、`persist_system_data` 周期序列化（system_data.rs，审计 C2）全部进 pool；帧线程只做状态移交与 join 点；rebuild 层命令按帧合并成批（审计 C5）。
- restore 预取：begin_restore 前按存档 parent 关系一次批量解析（不再逐层 `Layer()`），总预算封顶；rebuild_step 不再逐对象现场查询。
- dirty-tracking：帧级输入指纹（对象表哈希 + 动画时钟量化 + 值域）不变则跳过绘制树重建/碰撞 pass/bar 命令重发；输入变化强制刷新（负锚）。
- 系统输入复位（审计 E5）：`system_input_active` 在 halt/return_call 等全部退出路径复位（锚 `test_hardening_system_input_reset_paths`）。
- 视觉语义保持：动画时钟与 seek 语义不变，仅去掉无变化帧的重复工作。
- 审计 E4 注记：`pending_system_button` 属 B0 基线既有本地补丁（行为已由 adapter.rs 实现），本域只审计其事件闸门开销，不新增锚。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`test_hardening_save_blocking_budget_recorded`、`test_hardening_idle_frames_skip_rebuild`。
- α⁻（负锚）：`test_hardening_idle_cache_invalidates_on_change`、`test_hardening_restore_prefetch_bounded`。
- αᶜ（消费者锚）：save_reader/load_reader 相位机生产调用 + L2 `--scenario save-blocking` 预算断言。

## 裁决记录

- 实施裁决：预算=50ms（capture 帧线程段实测 1ms，含余量；引擎常量 SAVE_BLOCKING_BUDGET_MS 与 run_probe 镜像）；卸载证据=qlie-save-pool 结构化行（system_data/serialize/write 均在 crysirror-qlie-resource-* 池线程）；脏帧指纹门覆盖 bar/Traversal/UI 全量重发（未变即整帧跳过）；E5 复位=Halted 路径与 thrd 0 双复位点。
