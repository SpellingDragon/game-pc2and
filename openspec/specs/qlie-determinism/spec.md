# Capability Spec: qlie-determinism

### Requirement: RNG 状态入档 [C21]

两个随机环状态随存档保存并在 restore 还原；同输入复跑输出一致（≥10 次）。

#### Scenario: 存档点后随机一致

- Given 存档于动画中
- When restore 后继续运行
- Then 与未读档连续运行的同帧随机采样一致

### Requirement: 随机环分离 [C22]

帧驱动抖动与时间驱动动画延时使用独立环；改变帧步长不改变事件时刻分布（时间基不变）。

#### Scenario: 步长变化时刻不漂

- Given 同场景不同 step_ms
- When 采样事件时刻
- Then 时间驱动事件时刻一致（容差 1ms），无环间串扰

### Requirement: 旧档兼容 [C23]

无 RNG 字段的旧档可读，使用确定性默认并留日志；不得因缺键失败。

#### Scenario: 旧档读取成功

- Given 修复前存档
- When load
- Then 成功恢复且日志含默认种子说明
