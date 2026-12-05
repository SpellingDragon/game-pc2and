# 审核包络 r1（冻结于派发前，R41）—— 结构与范围

- changed: openspec/changes/unsupported-engines 一级四件套 + ORCHESTRATION.md + acceptance/{DOD.md,red/day1-engine-onboarding.log}；changes/{02-bishop-adapter,03-aoi-adapter,05-integration} 的 proposal/design/tasks/spec/closure；changes/04-nekopack-adapter/proposal.md（仅审其停用声明）；tests/test_engine_onboarding.py
- invariants: Ⅰ Unity 与 cabi 在活文档（一级四件套 + 02/03/05 域全部文件）中只以「移出/证据」身份出现——无任何叶行、锚、T 行、mermaid 节点把它们当作在范围引擎；Ⅱ 三活域触碰集两两零相交（以一级 design D2 与各域 proposal「接口面」为源），PR 级共享面（launch 三文件、根 Cargo.toml、Cargo.lock、docs/native-api/README.md、NATIVE_ADAPTERS.md）只许「各域只追加自己的行/段」形态；Ⅵ 首日红：`tests/test_engine_onboarding.py` 当前运行结果为 FAILED 且失败用例恰为识别/下探类，`acceptance/red/day1-engine-onboarding.log` 在档并与当前失败集一致
- exclusions: 各域 spec 的 MUST→锚映射与 adopt 契约一致性（归 r2）；既有适配器实现；已归档变更；game-pc2and 工作区中非本变更的改动（用户 WIP）
- probe-budget: 每条不变量 ≤3 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量编号 + 文件:行最小反例即停；包络外发现只入 observations
