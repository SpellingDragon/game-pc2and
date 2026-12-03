# Proposal: 04-determinism（F 族确定性）

## 边界与依赖

- 依赖：00-harness；02-save-restore 合入（save_state.rs 字段矩阵定稿后才加 RNG 字段）。
- 被依赖方：05-submission。
- 接口面：adapter.rs `vm.random`/`frozen_random` 两处 RNG、animation_clock.rs 随机环、save_state.rs SavedState 字段表。
- 禁止事项：不改存档外部格式（RNG 字段走 VM 状态 JSON 体内可选键，旧档缺键按确定性默认并留日志）；不改变可见动画语义（仅分离随机源）。

## 目标

1. 存档携带两处 RNG 状态；restore 后随机序列与存档点一致。
2. 帧驱动抖动与时间驱动动画延时使用不同随机环（帧率变化不再漂移事件时刻）。
3. 旧档（无 RNG 字段）仍可读（日志说明默认值）。
