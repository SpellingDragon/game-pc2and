# Proposal: 02-save-restore（B 族恢复矩阵 + 症状 2）

## 边界与依赖

- 依赖：00-harness（probe/症状锚）；基线实现=当前树内的 LoadCover 与非相机 generator 容器重建（本域在其上把「容器」升级为「内容重放」并把读档事务化）。
- 被依赖方：03-pacing（save_metadata.rs 串行）、04-determinism（save_state.rs RNG 字段串行）、05-submission。
- 接口面：`QlieVm::begin_restore`、`poll_rebuild`、`rebuild_step`（save_state.rs）；`load_reader`/`save_job` 相位机（save_metadata.rs）；快照捕获 `capture_scene`（capture.rs）；存档格式不变量 IMOSAVE110。
- 禁止事项：不改存档外部格式；不跳过任何对象 kind 的恢复覆盖（矩阵式补齐）；读档失败不得留黑层或杀死 VM（须回滚）；不新增调试开关。

## 目标

1. **矩阵不变量**：save 序列化的全部对象字段/kind ↔ restore Phase 覆盖矩阵一一对应，缺项必须具名失败（测试枚举）。
2. 症状 2 转绿：读档首帧后对象/素材集合 ⊇ 存档时集合（motion/theora/media/capture/generator 内容全部重建），无需「过几个场景」自愈。
3. 读档事务化：任一步失败回滚上一可见状态并留日志；缩略图捕获读可见根（含系统层）；恢复后 id 顺序稳定（同优先级 z 不翻转）。
