# Design: 00-harness

## 技术要点

- probe：`python3 tests/engine_acceptance/run_probe.py --binary <path> --game <dir> --scenario <name> --out <dir>`；字段来源按 D6 分工：黑帧/稳定窗/fill_progress 由 harness 以内部固定采样节奏截帧计算（`run_probe` 自行设置 `CRYSIRROR_HEADLESS_CAPTURE_EVERY`，外部环境不可覆盖），blocking_frames/object_set 由引擎进程内结构化日志产出。稳定窗覆盖语义：`rebuild_window` 存在且非零宽（end > start），并存在稳定窗 w 满足 `w.start ≤ rebuild.end ≤ w.end` 且 `w.mean ≥ 5`（与黑帧阈值同源）。帧号基准：窗口帧号取 host 循环帧号（capture 文件名），`qlie-load-begin/end frame=N` 取适配器 render-update 计数，两时钟双向漂移、无常数换算，判据按该冻结语义直接比较。模块 API 冻结：`probe(binary, game, scenario) -> dict`、`assert_fill_progress(report)`、`has_stable_cover_window(report)`、`object_set_superset(report)`、`SAVE_BLOCKING_BUDGET_MS`。
- scenario（与顶层 D5/D6 一致）：`config-volume`（title→CONFIG→音量区，含滑条拖动）/ `config-scroll`（CONFIG 列表滚动与滑条变化事件）/ `load-object-set`（存档→主菜单→LOAD→首帧对象集） / `load-window`（同前，采样黑帧与稳定窗） / `save-blocking`（连存两次，阻塞帧预算）。
- test_harness.py 测试类冻结（W1 产出，文件内四类并存）：`TestTracks`（轨道 JSON 合法性/键名/帧序严格递增）、`TestProbe`（CLI 拒绝路径 + 黑帧阈值分类）、`TestSymptomAnchorsRed`（四症状锚，先红）、`TestBaselines`（清单契约 + 缺 baseline 不静默）。
- 黑帧判据：帧 mean<5 记黑；稳定窗：连续帧 digest 相同 ≥2 帧成窗。
- 区域断言：给定 rect 与采样点列表及期望 RGB/容差；对 config-volume 取每行 fill 左右两端点像素判定进度宽度。
- 红证据机制（可判定性）：症状锚红日志以**基线二进制**产生——`git archive 3d9c82a` 展开到 /tmp 独立目录后构建一次（不触碰工作树、不用 worktree）；当前树构建用于绿。每条红日志在 ORCHESTRATION 台账标注「基线 capture」或「首日实测」来源。load-window 若在基线即已由先期本地补丁部分修复，以基线二进制跑出的红日志为准并如实注明。
- 红日志入 `acceptance/red/`（本变更根目录）；baseline 数据在 01 验收后由 Ω 重录，本域只交付重录工具与清单契约。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`test_config_volume_fill_progress`（tests/engine_acceptance/test_harness.py 的 TestSymptomAnchorsRed 类内）。
- α⁻（负锚）：`test_probe_unknown_scenario_rejected`、`test_probe_missing_game_rejected`、`test_black_frame_detection_thresholds`。
- αᶜ（消费者锚）：01–03 域的 L2 验收命令（tasks.md 叶行「验证」）真实调用 `run_probe.py`，且 05 域回灌后使用同一 CLI。
