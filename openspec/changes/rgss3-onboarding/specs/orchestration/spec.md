# Spec: orchestration

## ADDED Requirements

### Requirement: 域依赖与波次解锁 [C1]

一级变更 MUST 只在依赖**叶**的产物入 main 后解锁下游叶（叶粒度；探测/骨架叶可无上游依赖）；波次是汇报分组，MUST NOT 整波等待。

#### Scenario: 下游域提前开工

- Given W1 麻雀未通过
- When 03 域试图组装 APK
- Then 派发单被拒绝，并具名阻塞域与缺失产物

### Requirement: GPL 全栈与源码入口 [C2]

RGSS 引擎与 Android 应用层（reworked fork 全栈）MUST 以 GPL-3.0 分发，源码入口与
GPL-3.0 文本 MUST 随 APK；pc2android 打包器 MUST NOT 链接或包含引擎代码（仅装配产物）。

#### Scenario: 源码入口缺失

- Given APK 分发产物检查
- When 核对 `assets/licenses` 与源码入口地址
- Then 缺失项判红，拒绝发布

### Requirement: 翻译零原目录改写 [C3]

翻译 MUST 写入产物（重打包 `Game.rgss3a` 或覆盖包），非文本单元 MUST 逐字节保真；
游戏原目录 MUST 零改写。

#### Scenario: 原目录哈希漂移

- Given 翻译构建完成
- When 对比游戏原目录哈希
- Then 任何改写判红并拒绝交付

### Requirement: 验收证据绑定构建 [C4]

真机验收 MUST 记录 source/artifact/installed 的 SHA-256 并绑定同一次构建；
桌面证据 MUST NOT 替代真机互动路径验收。

#### Scenario: 桌面截图冒充真机

- Given 验收报告只含桌面截图
- When ⚙runtime-evidence 校验
- Then 证据项缺失，验收不通过
