# Capability Spec: qlie-presentation

### Requirement: 音量条进度按值渲染 [C5]

`bar` 部件的 track/fill/thumb 由 bar 拥有绘制（子对象自绘停用）；水平/垂直 fill 宽度=extent×value/max（零值不绘、满值整段），零画布 thumb 保持中心锚定。

#### Scenario: 三值行进度正确

- Given CONFIG sound & voice 三行值 70/30/100
- When headless config-volume 场景采样
- Then 各行 fill 宽度相对 track 误差 ≤2px 且顺序与值一致

### Requirement: 命中与绘制同源 [C6]

btn 控件 rect、碰撞 quad 与绘制使用同一次世界变换；title 按钮中心命中各自对象（四按钮互不串扰）。

#### Scenario: 标题按钮点哪哪亮

- Given title 四按钮可视位置
- When 指针命中各自中心
- Then 激活对象与可视按钮一一对应

### Requirement: 滑条交互链 [C7]

scrollbar slider 拖动必须产生 change→`bar/pending_change`→脚本滚动列表；thumb 位置与 value 一致。

#### Scenario: 拖动滚动到底可到达 sound & voice

- Given CONFIG 首屏
- When 拖动滚动条到底
- Then 视口出现 sound & voice 区且 thumb 位于轨道末端

### Requirement: 命中 fail-open 收敛 [C8]

pending mask（未就绪）不得以全幅 AABB 发布；`Layer()` 语义类型化为 `Option<LayerSpec>`/`NotApplied`：未应用（本帧新建节点）按调用点显式容忍，真缺失必须具名错误（含 object/asset 上下文）。既有 `patch_crysirror_qlie_collision_placeholder` 注入的全幅 AABB 语义必须被取代，不得保留。

#### Scenario: 掩码未就绪不可交互

- Given 掩码任务 pending
- When 用户点击
- Then 该控件不激活且不产生全幅误命中

#### Scenario: 空图层具名报错

- Given EngineQuery::Layer 返回空
- When 命中路径读取 rect
- Then 错误消息包含 object 与 asset 标识

### Requirement: 位姿查询空间收口 [C27]

`?p`/`?p4` 与 bar `?p` 的返回值空间与时间点必须显式择一并冻结：读 adapter 本帧位姿表（目标位姿或中间值按原生语义二者择一），消除同 ABI 两空间两时间点（锚：`test_hardening_position_query_space`）。

#### Scenario: 同 ABI 同语义

- Given 同一对象动画进行中
- When 脚本查询 ?p 与 ?p4
- Then 返回空间与时间点一致且与绘制位姿对账通过

### Requirement: 命中预算全局化 [C29]

hit mask 覆盖内存预算必须全局计数（非每对象 128 MB），超限具名失败（锚：`test_hardening_hit_budget_global`）。

#### Scenario: 多全屏按钮不超全局预算

- Given N 个全屏按钮同时建 mask
- When 累计覆盖超全局上限
- Then 具名错误而非 OOM

### Requirement: 零探针与不弱化 [C9]

本域交付不得含调试开关/临时打印；既有 01.1 引入的行为不得在后续叶减弱（fill 三值断言保持）。

#### Scenario: 探针残留即红

- Given crates/crysirror-qlie 下 grep QLIE-DEBUG
- When 域收口
- Then 计数为 0 方可勾选

### Requirement: 域收口 [C10]

L1 全绿重复 ≥10 次无 flaky；L2 config-volume/config-scroll 场景绿；改锚或减断言即重开。

#### Scenario: 重复稳定

- Given 域测试集
- When 连续运行 10 次
- Then 每次全绿且耗时波动正常
