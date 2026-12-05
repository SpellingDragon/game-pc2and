# 审核包络 r3（冻结于派发前，R41）—— r1 两条 blocker 的修复验证

- changed: changes/05-integration/design.md（αᶜ 命令）；design.md（05 行依赖列、05 行 T 增 fork main 集成、D5 首日红描述）；README.md；changes/02-bishop-adapter/proposal.md（被依赖方、禁止事项、detect/bishop.rs 归属）；changes/03-aoi-adapter/proposal.md（禁止事项）；acceptance/red/day1-engine-onboarding.log（两引擎版）
- invariants: Ⅰ′ 活文档（一级四件套 + README.md + 02/03/05 全部文件）中不存在把 Unity/cabi/04 当作在范围引擎的引用——含验证命令、依赖列、禁止事项里的域名枚举；Ⅱ′ 触碰集两源一致——D2 与各域 proposal 对每个文件的归属相同（重点 `launch/src/detect/<engine>.rs` 归各适配器域；fork `main` 集成归 05），且 05 的 T 不含任何 launch 文件；Ⅵ′ 首日红日志与当前失败集逐字一致且日志为两引擎版
- exclusions: 域 spec 的 MUST→锚映射与 adopt 契约（r2 范围）；实现代码；用户 WIP；round-1.md 历史报告原文
- probe-budget: 每条不变量 ≤3 个探针；与 r1 同根因的变体合并计一条
- stop: 任一修复未落地或引入新不一致即 blocker；修复确认无误则 frontier 空
