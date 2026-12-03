# Design: qlie-pipeline-hardening

## D1 决策表（族 → 修法；含替代方案与未采用原因）

| 族 | 修法（采纳） | 替代方案 / 未采用原因 |
|---|---|---|
| A 坐标/投影 | 唯一渲染源：bar 部件、btn 命中矩形、碰撞 quad 全部由同一采样树派生（绘制、UI rect、碰撞共用一次世界变换计算）；本帧提交 spec 留档，命中/`?p`/`?p4` 读 adapter 表而非 `Layer()` 引擎查询；`hit_bounds` 空间类型化（world/local 由类型承载，不靠 bool 约定） | 逐处打补丁修正 rect：违反「单一真相」，同族复发（审计已证中心聚拢+逐帧漂移） |
| B 恢复矩阵 | 以「save 对象字段矩阵 ≡ restore Phase 覆盖矩阵」为不变量补齐：motion 时间线、theora/media、capture 过渡、generator 内容重放、id 稳定序（creation_seq，禁字典序重排）；**非相机 generator 绑定对象自身层（与活路径 generator.rs:191-198 对齐，禁建空子层）**；Present 失败即回滚（事务化） | 只补观测到的 kind：矩阵式遗漏会继续漏（theora/capture 已在审计清单） |
| C 帧内阻塞 | 快照/序列化/JSON 编解码移出帧线程（复用现成 pool）；restore 父链查询改为按存档 parent 关系预取（不再逐层 `Layer()`）；rebuild 层命令按帧合并成批；`l` 指令现状已 WaitUntil pending（审计 C5 实测），不重复实现 | 缩短阻塞：时序不变仍卡帧（审计给的是路径不在线程） |
| D 每帧成本 | 绘制树/碰撞/bar 子件命令 dirty-tracking：输入（值、动画时钟、可见性）不变则跳过重建；每帧 Layer 查询设预算与缓存；命中覆盖预算全局化（非每对象 128 MB） | 全量重采样保持：静止场景 CPU 恒定浪费，且与 C 放大叠加 |
| E 线程/状态机 | 缩略图捕获改读可见根（含系统层）；cover 捕获在 teardown **之前**（LoadCover 已实现，B6 的原「teardown 后采集」判据作废）且 z 设唯一权威；系统按钮走 frame_event 闸门；`system_input_active` 在全部退出路径复位 | 维持现状：读档缩略图空白即缺陷 |
| F 确定性 | 存档携两处 RNG 状态；时间驱动动画与帧驱动抖动分离随机环；restore 后时钟对齐 | 单随机环：帧率变化即事件漂移（审计实证） |
| G 失败开放 | `Layer()` 改 `Option<LayerSpec>`/`NotApplied` 类型化：**未应用（本帧新建节点）按调用点显式容忍，真缺失 fail-loud 具名**（区分审计 G1 两种语义，禁一律上抛）；pending mask 不发布全幅 AABB（未就绪则不可交互，fail-closed）；读档事务化 + cover Drop 释放 + `append_log`；吞错点逐个具名 | fail-open 降级：误点击与黑层常驻（审计实证） |

审计覆盖映射（审计条目 → 叶/锚；claims 只作补充不承担逐条映射）：

- A1/A2/A3 → 01.1/01.3（fill/title 锚），A4 → 01.4 负锚（`test_hardening_hit_mask_pending_not_full_aabb`），A5（`?p`/`?p4` 空间与 ABI 二义）→ 01.3 `test_hardening_position_query_space`。
- B1/B2/B3 → 02.2/02.3（`test_hardening_motion_timeline_restored` / `test_hardening_media_capture_restored`），B4 → 02.4（`test_hardening_generator_content_restored`，绑定对象层），B5 → 02.6（`test_hardening_restore_id_order_stable`），B6 → 本表 E 行裁定（cover 先于 teardown），B7 → 02.5（`test_hardening_media_cache_rebuild`）。
- C1/C3/C4 → 03.1/03.2/03.3；C2（system_data 帧线程）→ 03.2（并入卸载面）。
- D1–D3 → 03.4（`test_hardening_idle_frames_skip_rebuild`），D4 → 01.3（`test_hardening_hit_budget_global` 全局覆盖预算）。
- E1 → 02.6（`test_hardening_thumbnail_visible_root`），E2 → 02.5（`test_hardening_cover_order_authoritative`），E3 → 02.6（`test_hardening_camera_reattach`），E4 → B0 基线（pending_system_button 属既有本地补丁，03 域仅审计注记，不新增锚），E5 → 03.6（`test_hardening_system_input_reset_paths`），E6 → 02.1（`test_hardening_snapshot_nesting_observed`）。
- F1–F4 → 04.1/04.2/04.3（`test_hardening_rng_state_roundtrip` / `test_hardening_random_rings_separated` / `test_hardening_restore_clock_aligned`）。
- G1 → 01.4（typed Layer），G2 → 01.4（fail-closed 锚），G3 → 02.5（`test_hardening_load_failure_rolls_back`），G4/G6 → 02.5（`test_hardening_load_failure_logged`）。
- 「其他适配器零行为变更」→ 05.3（check_pr_scope 精确白名单 + `test_check_pr_scope_nonempty`）。

## D2 域表

| 域 | 触碰面（文件簇） | 依赖 | 波次 |
|---|---|---|---|
| 00-harness | game-pc2and: tests/engine_acceptance/**（输入轨道、帧采集、黑帧扫描、区域断言、报告 schema、baselines）；症状锚测试（先红） | 无 | W1 |
| 01-presentation | crysirror: crates/crysirror-qlie/src/adapter/render.rs（bar/btn/UI rect/collision 段落）、adapter/objects/bar.rs、adapter/objects.rs（`?p`/`?p4` 段）、pointer_pick.rs；crysirror-scene 仅在 D6 允许的新增可选字段；Rust 测试 crates/crysirror-qlie/tests/**（含门内 `#[cfg(test)]` 单测） | 00 | W2 |
| 02-save-restore | crysirror: save_state.rs、save_metadata.rs、capture.rs、adapter.rs（restore/thumbnail 钩）；Rust 测试同域目录 | 00 | W2 |
| 03-pacing | crysirror: render.rs（每帧更新循环段，W2a 之后）、save_metadata.rs（W2b 之后）、**save_state.rs（capture_state/begin_restore 段）**、**system_data.rs**、thread.rs、visual.rs；测试同域 | 00,01,02 | W3 |
| 04-determinism | crysirror: adapter.rs、animation_clock.rs、save_state.rs（RNG 字段段，W3 之后）、native_motion.rs | 00,02,03 | W4 |
| 05-submission | game-pc2and: skills/pc2android/scripts/pc2android.py（patch 函数簇）、SKILL.md/CHANGELOG；crysirror fork 分支与 PR 描述 | 全部 | W5 |

文件簇不相交约束：W2a(01)∥W2b(02) 不共文件；W3(03) 触碰的 render.rs/save_metadata.rs 在 W2 对应域完成后串行、save_state.rs 在 W2b 后串行；W4(04) 触碰 save_state.rs 与 adapter.rs，在 W3 完成后串行（03 与 04 不得并行）。基线文件（非本变更新增，见 proposal B0）：crysirror-scene/src/layer.rs 常量、crysirror-audio/**、crysirror-desktop/**、adapter/animation.rs、adapter/objects/bar.rs 既有段、adapter.rs pending_system_button——按 C32/C34 处理并在 05.3 白名单显式列示。

## D3 波次表（波次=汇报分组，解锁=依赖入 main）

- W1：00-harness（启动门：harness 可复跑且四症状锚已存在且红）。
- W2：01-presentation（W2a）∥ 02-save-restore（W2b）。
- W3：03-pacing（串行；save_state.rs 与 W2b 同文件，必须等 W2b 完成）。
- W4：04-determinism（串行于 W3；save_state.rs 同文件）。
- W5：05-submission（收尾统一提交；◉ 提交需明示）。

## D4 合并规则

- 同文件必合单（R28）；Ω 负责跨域集成、L2/L3 门与台账。
- 每域 DoD：L1 域测试绿 + L2 对应 scenario gate 绿 + 该域 α⁺/α⁻/αᶜ 冻结。
- 引擎侧改动以「最小可证伪切片」先行（如 01 的 fill 进度片段）再扩族。

## D5 三级验收

- L1 Rust：cargo test -p crysirror-qlie（域测试；验收命令一律带测试名过滤，禁 0 测试假绿）。
- L2 headless 帧基准：`python3 tests/engine_acceptance/run_probe.py --binary <crysirror> --game <dir> --scenario {config-volume,config-scroll,load-window,load-object-set,save-blocking} --out <dir>` → exit 0；判据：load-window 黑帧=0 ∧ cover 稳定窗含重建末帧且均值非黑；load-object-set 恢复对象集 ⊇ 存档集；config-volume 各行 fill 进度像素与值比例一致（70/30/100 容差 ±2px）；config-scroll thumb 位置与值一致；save-blocking 阻塞帧数 ≤ 预算常数。
- L3 模拟器/真机：模拟器按 tests/engine_acceptance/emulator.md 拾取 CONFIG 音量区与 save/load 流程截图；真机由用户装机执行（钩子清单在档）；runtime-evidence manifest（source/artifact/installed SHA-256）绑定当前构建。

## D6 冻结接口（签名级，改=重开）

- harness CLI：`run_probe.py --binary <path> --game <dir> --scenario <name> --out <dir>`；模块 API：`probe(binary, game, scenario) -> dict`、`assert_fill_progress(report)`、`has_stable_cover_window(report)`、`object_set_superset(report)`、`SAVE_BLOCKING_BUDGET_MS`；测试类名冻结：`TestTracks`、`TestProbe`、`TestSymptomAnchorsRed`、`TestBaselines`。
- report.json schema：{scenario, frames, binary_sha256, black_frames, blocking_frames:[{phase,ms}], object_set:{saved:[id],restored:[id]}, windows:[{start,end,digest,mean}], rebuild_window:{start,end}|null, fill_progress:[{object,value,expect_px,actual_px}], assertions:[{name,pass,detail}]}。字段来源分两类并在运行方式中固定：黑帧/稳定窗/fill_progress 由 harness 以**固定内部采样节奏**截帧计算（`run_probe` 自行设置 `CRYSIRROR_HEADLESS_CAPTURE_EVERY`，不接受外部环境覆盖，采样节奏是 harness 内部协议而非调试开关）；blocking_frames/object_set 由引擎进程内插桩的结构化日志产出（禁以 PNG 代理）。`has_stable_cover_window` 判定语义：`rebuild_window` 存在且非零宽（end > start），并存在稳定窗 w 满足 `w.start ≤ rebuild.end ≤ w.end` 且 `w.mean ≥ 5`（与黑帧阈值同源）；覆盖以含重建末帧为准，前置过场/主菜单窗与黑窗均不合格。帧号基准：窗口帧号取 host 循环帧号（`launch.rs` 写出的 capture 文件名 `<output>-<frame:06>.png`），`qlie-load-begin/end frame=N` 取 QLIE 适配器 render-update 计数（`render.rs` 的 `update`，随 draw/zero syscall 推进、适配器未步进的 host tick 不计数）；两时钟双向漂移、无常数换算（实测 begin=2996 对应 host 帧约 3030），判据按本冻结语义直接比较两时钟。
- 症状锚测试名（headless，python）：`test_config_volume_fill_progress`、`test_load_window_no_black`、`test_load_restores_object_set`、`test_save_blocking_budget`。
- Rust 测试锚（每域冻结，见域 tasks）。
- pc2android 补丁函数名：`patch_crysirror_qlie_presentation`、`patch_crysirror_qlie_save_restore`、`patch_crysirror_qlie_pacing`、`patch_crysirror_qlie_determinism`（marker 常量逐一显式；应用顺序固定：presentation→save_restore→pacing→determinism）。`patch_crysirror_qlie_presentation` 必须同时替换既有 `patch_crysirror_qlie_collision_placeholder` 注入的全幅 AABB 语义为 fail-closed（旧 fail-open 语义不保留）。
- 不变量：IMOSAVE110 字节兼容（锚：`test_hardening_save_format_stable`，旧档夹具可读 + 新档版本不变 + 自产档回读一致）；其他适配器 crates 行为不变（锚：05.3 check_pr_scope 精确白名单，非空 PR 结果）；scene crate 仅允许新增可选字段，唯一例外为基线已有的 `MAX_SNAPSHOT_NESTING` 3→8（锚：`test_hardening_snapshot_nesting_observed` 记录 QLIE config/save 实测嵌套深度并冻结观测值）。

## D7 禁止事项

- 调试探针/临时开关零入库（grep QLIE-DEBUG/CRYSIRROR_QLIE_DEBUG 必须 0；L2 报告不得依赖外部开关——采样节奏由 harness 内部固定常量决定，见 D6 口径）。
- 不引入 fail-open 新降级；不新增未验证默认分支。
- 不改 qlie_localization/pc2android 无关面；不改其他引擎 crates（以 05.3 白名单为准）。
- openspec/ 与 /tmp 证据不得随上游 PR 入库（PR 仅引擎代码）。

## D8 数字门槛

- load-window：**自 load 指令触发起**黑帧=0（mean<5 判黑；启动过场黑屏不属本判据）；cover 稳定窗须含重建末帧（存在 w: `w.start ≤ rebuild.end ≤ w.end`，`w.mean ≥ 5`；零宽重建不成立）；恢复对象集按视觉 kind 计数 ⊇ 存档集（id 因身份重映射不作逐 id 比对）。
- load-object-set：restored ⊇ saved（无缺失 id/kind）。
- config-volume：70/30/100 三值行 fill 宽度相对 track 误差 ≤2px。
- save-blocking：单次 save 帧线程阻塞 ≤ 冻结预算（03.1 实测后写入 `SAVE_BLOCKING_BUDGET_MS`）。
- L1 重复运行 ≥10 次无 flaky；L2 同参复跑 3 次 digest 一致（除动画态帧）。
