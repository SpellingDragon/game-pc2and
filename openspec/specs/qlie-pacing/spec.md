# Capability Spec: qlie-pacing

### Requirement: 帧线程不承担重活 [C17]

capture_state 序列化、envelope 编解码与 JSON 双解析必须在 pool 执行；帧线程仅移交/join。测试以线程身份断言。

#### Scenario: 序列化在线程池

- Given 保存指令
- When 抓取帧线程调用栈
- Then 编码/解析不出现于帧线程（日志段耗时来自 pool 线程）

### Requirement: 静止帧跳过重建 [C18]

输入指纹（对象表/时钟量化/值）不变时，绘制树重建、碰撞 pass 与 bar 命令重发被跳过；指纹变化必须强制刷新。

#### Scenario: 空闲帧零重建

- Given 静止场景连续帧
- When 运行
- Then 重建计数不增长且画面 digest 不变

#### Scenario: 变化即刷新

- Given 帧间值变化
- When 运行
- Then 重建计数增长且画面更新

### Requirement: 阻塞预算 [C19]

save/load 的帧线程阻塞帧数 ≤ 冻结预算（预算由 03.1 基线 + 原生语义确定，入 acceptance/measurements/）。

#### Scenario: 预算超限即红

- Given 预算数值
- When save-save 场景阻塞帧数超限
- Then 测试红并报分段耗时

### Requirement: 系统输入状态复位 [C31]

`system_input_active` 必须在 thrd 0 之外的全部退出路径（halt/return_call 回溯等）复位，避免系统菜单输入态泄漏到 Game 线程（锚：`test_hardening_system_input_reset_paths`）。

#### Scenario: halt 路径复位

- Given 系统线程持输入态后执行 halt
- When 下一帧开始
- Then system_input_active 已复位且 Game 输入可派发

### Requirement: 域收口 [C20]

L1 全绿重复 ≥10；L2 save-blocking 绿；改动不改变动画/绘制语义（digest 与 01/02 场景一致）。

#### Scenario: 语义不回退

- Given 01/02 的 L2 场景
- When 03 合入后复跑
- Then 全部保持绿
