# Design: 04-determinism

## 技术要点

- RNG 入档：SavedState 增可选键 `random_state`/`frozen_random_state`（VM 状态 JSON 内，不动 IMOSAVE110 外壳）；restore 读入并还原两个环。
- 环分离：`vm.random`（帧驱动抖动）与动画延时采样改用独立 `animation_random` 环；两者均入档。
- 时钟对齐：restore 后 `game_pause_ms/visual_time` 基准与存档点一致（与 02 的事务化共用）。
- 旧档：缺键→确定性默认种子 + `append_log` 说明；不失败。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`test_hardening_rng_state_roundtrip`、`test_hardening_random_rings_separated`。
- α⁻（负锚）：`test_hardening_old_save_without_rng_loads`、`test_hardening_restore_clock_aligned`。
- αᶜ（消费者锚）：adapter 帧循环生产调用两环；save/load 相位机读写 RNG 字段。

## 裁决记录

- （实施期回写：两环职责边界与原生随机语义核对。）

## 裁决记录

- 实施裁决：RandomTable 携 seed+双环游标（0=帧驱动抖动、1=时间驱动延时，`sample_ring`），save 携 (seed,cursors) 可选键（IMOSAVE110 不变）；旧档缺键走固定种子 0x51494551 确定性默认并以 RUST_LOG 行留痕；restore_clock(saved,host)=saved 即「视觉时钟自存档瞬时继续」，接入 restore_motion_timeline 的 seek 位。