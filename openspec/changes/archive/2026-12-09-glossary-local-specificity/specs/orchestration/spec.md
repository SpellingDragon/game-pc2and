# Orchestration Spec: glossary-local-specificity

一级仅编排契约：域功能与验证承诺全部下沉至 `changes/00-local-term-discovery/specs/local-term-discovery/spec.md` 与 `changes/01-pipeline-eval-docs/specs/glossary-pipeline-eval/spec.md`。

## ADDED Requirements

### Requirement: 本地术语特异性启动门

`01-pipeline-eval-docs` 的启动门 MUST 满足：`00-local-term-discovery` 全部叶（00.1–00.4）经 `leaf done` 勾选落账且 `glossary.py` 已导出 `[K1]`/`[K2]`/`[K3]` 常量与单字基线/特异性筛选入口。未开启动门前 MUST NOT 改动 `pc2android.py` 缓存身份或撰写最终评测对比文档。

#### Scenario: 前置域未就绪阻止越序接线

- Given `00-local-term-discovery` 中仍有未通过的叶
- When 调度器计算就绪叶集合
- Then `01-pipeline-eval-docs` 的叶不得出现在就绪派发集合中

### Requirement: 零外部词典与零游戏数据入仓不变量

本变更全链路 MUST NOT 新增外部静态词频词典文件或第三方 Python 依赖，且仓外评测集中的游戏原文、金标词条与对照译文 MUST NOT 写入任何受版本控制文件。

#### Scenario: 仓内只留方法与聚合指标

- Given 仓外两套评测集完成前后对比实跑
- When 回写文档与台账
- Then 仓库内仅出现行数、金标数、候选数、召回率、精确率与耗时等聚合数字，不出现游戏原词或金标词条

### Requirement: 本地术语特异性收口与归档门

F3 收口 MUST 同时具备：症状直译锚红→绿双证据、完整回滚即红验证、`claims`/`closure`/`constants`/`review`/`verify` 全部机判 exit 0、末轮独立只读审校报告 frontier 为空且 verdict 为放行、以及仓外两套评测集实跑对比记录；归档为法定停点，MUST 获用户明示确认后方可执行。

#### Scenario: 缺少首日红证据或独立放行不得收口

- Given 所有单元测试已通过但缺少首日红日志或独立审校放行报告
- When 编排者尝试进入 F4 归档
- Then F3 判定阻断，必须补齐凭据并复跑全量门禁后再停线请示归档
