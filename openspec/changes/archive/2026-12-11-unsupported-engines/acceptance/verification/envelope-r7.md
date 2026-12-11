# 审核包络 r7（冻结于派发前，R41）—— r6 六条观察的处置确认（末轮）

- changed: changes/03-aoi-adapter/specs/aoi-adapter/spec.md（L21/L75/L119 三块加锚注；L105/L116 零改动片段内建 guard；L131 追加锚；L153 真实目录 Scenario 加锚）；changes/02-bishop-adapter/specs/bishop-adapter/spec.md（L105 片段内建 guard）；changes/03-aoi-adapter/tasks.md 与 design.md（03.2 增正向锚 `test_box8_script_decrypts_to_aoiev8_header`；αᶜ 改写）；一级 design.md（D1 标题）；acceptance/verification/round-4.md（inputs 行去尖括号，格式性）与 round-6.md（补顶格 observations 字段，格式性）
- invariants: a 03 spec 每个 `### Requirement:` 块内至少一处「锚：」或「不可测裁决」；b 新锚 `test_box8_script_decrypts_to_aoiev8_header` 同时出现在 03.2 叶行的 `--exact` 名单与逐名核对循环中；c aoi 的 αᶜ（tasks.md 与 design.md 同文）含三条计数断言（`vfs_archives=19`、`vfs_entries=10599`、`box_scripts=352`）、只读证明（`find … -newer /tmp/p2a-aoi-ro.stamp` 为空）与 `rev-parse --verify -q upstream/main` 前置；d 两域 spec 内每一处 `test -z "$(git diff` 片段前都紧邻 `rev-parse --verify -q upstream/main &&`；e D1 标题不再用「互不相交」字样；f round-4.md 的 inputs 行无尖括号、round-6.md 有顶格 `observations:` 字段（两处为 Ω 的格式性修补，⊘ 改动结论——须核对修补行只做格式、不引入新判定）
- exclusions: r6 已确认的 A–F 不变量（除非本轮改动破坏它们）；实现代码；用户 WIP；其它轮次报告
- probe-budget: 每条不变量 ≤2 个探针
- stop: 任一不成立即 blocker；全过则 frontier 空
