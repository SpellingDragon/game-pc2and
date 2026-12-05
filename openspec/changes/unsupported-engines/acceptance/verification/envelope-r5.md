# 审核包络 r5（冻结于派发前，R41）—— 残留复审与收敛（末轮）

- changed: 一级 {proposal,design,tasks,ORCHESTRATION}.md、README.md；changes/{02-bishop-adapter,03-aoi-adapter,05-integration} 全部 .md 与 closure.tsv；tests/test_engine_onboarding.py；acceptance/red/day1-engine-onboarding.log
- invariants: Ⅰ″ 活文档中不存在把 Unity/cabi/04 当作在范围引擎的引用（含「三份/三个/三域/另两域/三适配器/02–04」计数词与域名枚举）；Ⅱ″ 触碰集两源一致——D2 与各域 proposal/tasks/design 对每个文件的归属相同，注册行一律「自含于本域 PR」口径，05 的 T 不含任何 crates/crysirror-launch 文件；Ⅲ″ 验证命令一律指向 worktree（`/tmp/crysirror-<engine>`）而非主检出；Ⅳ″ 文件名与错字：`README.md`、`README.zh-CN.md` 写法一致，无「泮」字，「T 零相交」已限定到行级；Ⅵ″ 首日红日志与当前失败集一致（排除计时字段）；台账中关于残留的陈述与实测一致
- exclusions: 域 spec 的 MUST→锚质量（r4 范围）；实现代码；用户 WIP；acceptance/verification/ 下的历史报告
- probe-budget: 每条不变量 ≤3 个探针；同根因合并计一条
- stop: 任一残留即 blocker；全部通过则 frontier 空
