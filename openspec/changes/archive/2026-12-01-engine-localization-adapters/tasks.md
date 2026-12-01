<!-- 只编排：一级任务不产实现，实现全部在 changes/ 域内 -->
<!-- 启动门：W2/W3 启动门 = 00-core 契约模块可 import ∧ design D6 接口常数冻结，由 Ω 派发单显式声明 -->
<!-- 波次=汇报分组；解锁=依赖入 main（⊘整波等待）；同波文件簇零相交全并发 -->

# Tasks: engine-localization-adapters

```mermaid
graph TD
  W1["W1 changes/00-core/ 契约+fixture+探针+症状锚(红)"]
  W2a["W2 changes/01-krkr/"]
  W2b["W2 changes/02-reallive/"]
  W3a["W3 changes/03-malie/"]
  W3b["W3 changes/04-siglus/"]
  W4["W4 收尾 F1-F4"]
  W1 --> W2a
  W1 --> W2b
  W1 --> W3a
  W1 --> W3b
  W2a --> W4
  W2b --> W4
  W3a --> W4
  W3b --> W4
```

- [x] W1 changes/00-core/ 契约+fixture+交叉读探针+症状直译锚（首日红） —— 验证：python3 -m unittest tests.test_localization_symptom -v
- [x] W2a changes/01-krkr/ KiriKiri 适配器（叶 01.1–01.5；前置：W1 启动门） —— 验证：域 tasks 各叶命令全 exit 0
- [x] W2b changes/02-reallive/ RealLive 适配器（叶 02.1–02.5；前置：W1 启动门） —— 验证：域 tasks 各叶命令全 exit 0
- [x] W3a changes/03-malie/ Malie 适配器（叶 03.1–03.5；前置：W1 启动门） —— 验证：域 tasks 各叶命令全 exit 0
- [x] W3b changes/04-siglus/ Siglus 适配器（叶 04.1–04.5；前置：W1 启动门） —— 验证：域 tasks 各叶命令全 exit 0
- [x] F1 契约 diff=∅：specs 与实现对照无未落断言（R36 逐句对账） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/engine-localization-adapters
- [x] F2 全量门禁 exit 0：python3 -m unittest discover tests 与 validate.sh claims/verify/closure 全绿 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/engine-localization-adapters f
- [x] F3 DoD 收口：症状直译锚红→绿双证据 ∧ 回滚即红 ∧ 独立验证末轮 frontier 空+放行 ∧ 原始档案哈希不变断言 ∧ 实机钩子清单在档 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/engine-localization-adapters f
- [x] F4 归档 openspec archive + 导览（run-id 逐字符核对） —— 验证：openspec archive engine-localization-adapters --yes
