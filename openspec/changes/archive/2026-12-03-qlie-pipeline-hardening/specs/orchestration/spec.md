# Capability Spec: orchestration（qlie-pipeline-hardening 一级编排契约）

### Requirement: 启动门

W2 起各域派发单必须声明启动门（00-harness 合入且症状锚已红）；门未开时域代理只读设计、不得写码。

#### Scenario: 门未开不写码

- Given 00-harness 未合入
- When 域代理收到派发单
- Then 单首行注明启动门未开，代理仅产测试骨架

### Requirement: 波次与解锁

波次是汇报分组，解锁条件是依赖域合入；同文件簇的域必须串行（W2a∥W2b → W3a∥W3b → W4）。

#### Scenario: 同文件域串行

- Given W2a 触碰 render.rs
- When 派发 W3a（同样触碰 render.rs）
- Then W3a 在 W2a 回收后才派

### Requirement: 验收三级

每域 DoD = L1 Rust 测试绿 ∧ L2 对应 scenario gate 绿 ∧ 三锚冻结；收尾另需 L3 模拟器/真机证据与 runtime-evidence 绑定。

#### Scenario: 门禁不可替代

- Given 某域 L1 绿但 L2 红
- When 申请勾选该域
- Then 拒绝勾选并列 L2 失败项

### Requirement: 零探针与格式不变量

上游可交付代码不得含调试探针/临时开关；IMOSAVE110 字节兼容与「其他适配器行为不变」为不可协商不变量。

#### Scenario: 探针残留即红

- Given crysirror 树 grep QLIE-DEBUG/CRYSIRROR_QLIE_DEBUG 非零
- When F2 全量门禁
- Then 判失败并阻止提交

### Requirement: 收尾统一提交

全部域收尾后一次性提交上游（fork 分支 + PR，◉ 需明示）；openspec/ 与 /tmp 证据不随 PR。

#### Scenario: 提交前门序

- Given 提交请求
- When F1–F3 未全绿或 runtime-evidence 缺项
- Then 拒绝提交并列缺口
