# 审核包络 r6（冻结于派发前，R41）—— r4/r5 处置后的最终态确认（末轮）

- changed: changes/02-bishop-adapter 与 changes/03-aoi-adapter 的 tasks.md / design.md / specs/<capability>/spec.md；changes/05-integration/design.md；一级 design.md、tasks.md、specs/orchestration/spec.md
- invariants: A 环境变量名单一真相——03 域全部 .md 中真实游戏目录的环境变量只有 `AOI_CENSUS_GAME` 一个名字；B 逐名非空判据——两域 tasks/design 中每条含 `cargo test` 的叶行/锚行，命令同时含 `test result: ok` 判据与对每个具名测试的 `^test NAME \.\.\. ok` 核对，且核对名单 ⊇ 命令中（或文件目标叶行正文中）列出的全部测试名；C 零改动断言防空转——每处 `test -z "$(git … diff … upstream/main` 之前都有 `git … rev-parse --verify -q upstream/main &&`；D 三锚与叶行同步——tasks.md 与 design.md 三锚节列出的每个测试名都在本域某条叶行中出现，且每个负锚名都出现在某叶行验证命令里（⊘ 只在三锚节）；E 不可测裁决只用于流程/诚实性条款——grep `不可测裁决` 的每一处，其所在句子约束的是人的行为或陈述诚实性，而非代码/产物行为；F 行级限定与计数词——一级三文件中「T 零相交」均带「行级」；活文档无把停用域当在范围的计数词（三份/三域/另两域/三适配器/02–04）
- exclusions: 实现代码；用户 WIP；acceptance/verification/ 历史报告；changes/04
- probe-budget: 每条不变量 ≤3 个探针；同根因合并计一条
- stop: 任一不变量不成立即 blocker；全过则 frontier 空
