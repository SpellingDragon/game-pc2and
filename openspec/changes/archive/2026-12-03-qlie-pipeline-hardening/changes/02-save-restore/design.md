# Design: 02-save-restore

## 技术要点

- 矩阵化：抽取 `restore_coverage(kind)` 表（kind → Phases 集合），save 侧字段清单由同一映射生成；`rebuild_step` 不再手写分支散落，缺 phase 即 `bail!` 具名错误。测试以「save 全 kind 样例 → 覆盖率=100%」断言。
- motion 时间线：save 存 `(motion, motion_seek, motion_duration, started/offset)` 语义组并在 restore 后重建 seek 起点；`?p` 查询返回与绘制同一时钟。
- theora/media：`asset` 为视频/媒体时进入 Media Phase（重新 lease/frame 恢复）；capture 过渡（transition 快照对象）纳入 Asset/Present 路径。
- generator 内容：Group 记录构建参数（ages/seed/操作序列摘要），restore 后以同一操作序列重放（同一参数→同一内容）。**绑定规则按活路径**：非相机 generator 的 `group.layer ≡ 对象自身层`（generator.rs:191-198；恢复时把 `generator.layer` 指回 `objects[id].layer`，禁建空子层——审计 B4 已证空子层使 offset 作用于无子节点组、波动不可见）；相机 generator 维持专属子层路径。
- 事务化：begin_restore 记录 rollback 快照（对象表 + layers 状态）；poll_rebuild 任一步 Err→回滚并重建上一可见状态（复用 LoadCover 为过渡），错误日志含 step/id/kind；cover 释放用 Drop guard（含失败路径）并 `append_log`。
- 缩略图：thumbnail capture 根 = 可见根集合（Game+System，按 z 合成），配置 UI 遮罩按原生规则决定是否入图。
- cover 权威（E2）：cover 层 order 设显式顶端（i32 高位）挂活动线程根，config UI 与其冲突时按原生规则隐藏 config；锚 `test_hardening_cover_order_authoritative`。
- id 稳定序：restore 重分配 id 按保存序（creation_seq 键），禁止字典序重排导致同优先级 z 翻转；相机选择与 anchor 代理在 priority 迁移后重挂（E3，锚 `test_hardening_camera_reattach`）。
- 缓存重建（B7）：`hit_mask_sources`/`embedded_media` 在对象重建后按存档时钟重建（不因 `preparing` 期 images 为空而永久丢失）；锚 `test_hardening_media_cache_rebuild`。
- 快照嵌套（E6 基线）：`MAX_SNAPSHOT_NESTING` 3→8 属 B0 既有改动；本域以 `test_hardening_snapshot_nesting_observed` 记录 QLIE config/save 实测嵌套深度并冻结观测值，超限即红。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`test_hardening_restore_matrix_covers_saved_fields`、`test_hardening_load_roundtrip_object_set`。
- α⁻（负锚）：`test_hardening_load_failure_rolls_back`、`test_hardening_missing_phase_matrix_entry_fails`、`test_hardening_restore_id_order_stable`。
- αᶜ（消费者锚）：`begin_restore/poll_rebuild` 由 `load_reader` 生产相位机调用；L2 `--scenario load-window` 消费。

## 裁决记录

- B6/A2 矛盾裁定：审计 B6 的「cover 必为黑帧」针对 teardown **之后**采集的旧实现；现基线 LoadCover 在 `begin_restore` 开头（teardown 之前）截取当前帧，实测黑帧=0（/tmp/qlie-issues-final-report.md A2），故以 A2 为准，B6 关闭。z 序问题另行由 E2 修。
- 实施裁决：①旧档兼容——恢复相由 SavedObject::restore_phases 按存档字段派生（asset 存在即 Asset，snd/theora 例外），矩阵表为各 kind 的最大覆盖（全部非声音 kind 均含 Asset）；旧档（无 creation_seq/motion 组）走文档序与 age 重基。②身份重映射——L2 object_set 以「Game 线程 created 视觉对象 kind 计数」比对（id 逐一对齐在重映射下无意义）；实测旧档 44/44 且分布一致（img23/sbtn13/btn6/msg2）。③黑帧判据自 load 触发帧起（启动过场黑屏不属症状）。④obs-16 落实：rebuild_window 由引擎帧计数插桩（qlie-load-begin/end frame=N）给出，cover 稳定窗须含重建末帧（存在 w: `w.start ≤ rebuild.end ≤ w.end`，`w.mean ≥ 5`；零宽重建不成立）；两处帧号来源不同（窗口为 host 循环帧号，marker 为适配器 render-update 计数），双向漂移且无常数换算，判据按冻结语义直接比较。
