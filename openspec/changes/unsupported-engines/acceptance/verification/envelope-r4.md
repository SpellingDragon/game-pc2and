# 审核包络 r4（冻结于派发前，R41）—— 契约与验收锚复审（r2 处置后的最终态）

- changed: changes/02-bishop-adapter 与 changes/03-aoi-adapter 的 tasks.md（叶行验证面重写 + 三锚节）、design.md（三锚节）、specs/<capability>/spec.md（逐行锚注）；一级 ORCHESTRATION.md 凭据条目（三条 Ω 口径）
- invariants: Ⅲ′ 两域 spec 每条含 MUST/MUST NOT 的句子，都能在本域 tasks.md 找到对应「—— 验证：」命令或具名测试，或句末带显式「不可测裁决」标注且该标注只用于流程条款（⊘ 用于行为/产物条款）；Ⅳ′ 每个叶行验证命令可 exit 0 判定、非空转（Rust 命令内建 `test result: ok` 且无 ` 0 passed` 的判据）、带 worktree 前缀 `cd /tmp/crysirror-<engine>`；文档型叶（02.1）以具名断言命令为锚；Ⅴ′ adopt 五项硬要求的锚在场（清单含未知分母 / 完整契约后进派发 / 能力入共享 API 且共享 crate 零改动断言 / README 记录模式 / 未知操作可见失败）
- exclusions: 范围收缩与 T 归属（r5 范围）；05-integration；changes/04；实现代码
- probe-budget: 每条不变量 ≤3 个探针；同根因合并计一条
- stop: 任一 MUST 无锚且无不可测裁决即 blocker；不可测裁决被用于非流程条款即 blocker
