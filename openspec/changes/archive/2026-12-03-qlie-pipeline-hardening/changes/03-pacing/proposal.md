# Proposal: 03-pacing（C 族帧内阻塞 + D 族每帧成本 + 症状 3）

## 边界与依赖

- 依赖：00-harness；02-save-restore 合入（save_metadata.rs 相位机与事务化读档定稿后才做卸载与缓存）。01-presentation 合入（render.rs 唯一源定稿后才做 dirty 化）。
- 被依赖方：05-submission。
- 接口面：save_metadata.rs 相位机（SavePhase）、save_state.rs capture_state、thread.rs 线程池句柄、render.rs 每帧更新循环（update_bars/collision/draw 重建入口）。
- 禁止事项：不改 GPU 呈现与窗口策略；不以「降低视觉更新频率」换性能（动画时钟语义不变）；不引入调试开关（测量走 RUST_LOG/既有 profile）。

## 目标

1. 症状 3：save/load 帧线程阻塞段消除或按原生语义量化（`test_save_blocking_budget` 红→绿）。
2. C 族：capture_state/persist_system_data/JSON 编解码移出帧线程；restore 父链查询一次性预取。
3. D 族：静止场景绘制树/碰撞/bar 命令 dirty-tracking（无输入变化不重建）。
