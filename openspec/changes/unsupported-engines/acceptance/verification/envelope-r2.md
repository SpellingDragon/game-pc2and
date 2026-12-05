# 审核包络 r2（冻结于派发前，R41）—— 契约与验收锚

- changed: changes/02-bishop-adapter 与 changes/03-aoi-adapter 的 specs/<capability>/spec.md、tasks.md、design.md；一级 tasks.md 的叶行；tests/test_engine_onboarding.py；对照源 /Users/pengweiye/Documents/codes/crysirror/docs/ENGINE_ONBOARDING.md（Adopt 节）
- invariants: Ⅲ 两域 spec 中每条含 MUST/MUST NOT 的句子都能映射到本域 tasks.md 某条「—— 验证：」命令或具名测试（✗R36：缺锚即 blocker）；Ⅳ 每个叶行三要素齐——编号、动词开头产出+关键约束、「—— 验证：」且命令可 exit 0 判定并点名测试（非空转）；Ⅴ 两域 spec 覆盖 adopt 硬要求——操作码/syscall 全量清单含未知分母、每个 syscall 完整原生契约后才进正常派发、能力提取到共享 API（⊘ 私有）、crate README 记录模式与 ABI profile、未知操作码可见失败
- exclusions: 范围收缩与 T 相交（归 r1）；05-integration 域；changes/04；实现代码
- probe-budget: 每条不变量 ≤3 个探针；同一缺失的多个 MUST 合并为一条
- stop: frontier 逐条挂不变量编号 + 文件:行最小反例即停；包络外发现只入 observations
