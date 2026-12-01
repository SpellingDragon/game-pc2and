# Orchestration Spec: engine-localization-adapters

一级仅编排契约：域实现契约下沉各 `changes/<NN-domain>/specs/<capability>/spec.md`。

### Requirement: 启动门

W2/W3 引擎域启动门：00-core 的 `localization_core.py`/`localization_dispatch.py` 可 import 且 D6 接口常数已冻结；未满足则域代理只读设计不写码。

#### Scenario: 启动门未开不得写码

- Given 00-core 尚未产出可 import 的契约模块
- When 引擎域代理开始实施
- Then 代理停在读设计/写测试骨架，不得写实现文件；启动门由 Ω 在派发单中显式声明

### Requirement: 波次解锁语义

波次=汇报分组；解锁=依赖入 main。同波内文件簇零相交的叶全部并发派发（R28）。

#### Scenario: 释放事件当场消费

- Given 某叶完成并经 Ω 复验（R7）
- When 其依赖叶所在文件簇已解锁
- Then Ω 立即派发该叶所在就绪单，不等整波指令（R31）

### Requirement: 收口门

F3 收口必须含：症状直译锚红→绿双证据、回滚即红验证、独立验证报告末轮 frontier 空 + verdict 放行、原始档案哈希不变断言。

#### Scenario: 缺双证据不得归档

- Given 域测试全绿但症状直译锚无首日红日志
- When Ω 试图收口
- Then F3 判失败，补齐红日志（或回滚重验）后重走收口

### Requirement: 零钩子不变量

引擎侧零翻译钩子、原始档案零改写、无运行时翻译 JSON；覆盖包是唯一译文载体。

#### Scenario: 钩子与改写双禁

- Given 任一引擎域产出
- When 覆盖包生成
- Then 原始档案字节不变（哈希断言）∧ 产物仅为新增覆盖包/散文件 ∧ 无 `*-translations.json`
