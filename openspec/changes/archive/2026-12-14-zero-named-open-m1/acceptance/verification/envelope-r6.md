# 审核包络 r6（冻结于派发前，R41）—— zero-named-open-m1 F3 round-5 阻断项修复与终态放行复审

- changed: openspec/changes/zero-named-open-m1/{ORCHESTRATION.md,acceptance/anti-patterns.tsv,acceptance/verification/envelope-r5.md,acceptance/verification/round-5.md,acceptance/verification/envelope-r6.md}；以及 round-5 已核验的全部交付面（tasks.md、acceptance/DOD.md、acceptance/claims.tsv、acceptance/ledger.tsv、acceptance/m2-backlog.md、acceptance/runtime-evidence*.tsv、skills/pc2android/{CHANGELOG.md,README.md,SKILL.md}、skills/pc2android/scripts/*、tests/test_{zero_open_gate,glyph_control_l10n_guard}.py 与 CRYSIRROR_SOURCE 集成树）
- invariants:
  - a round-5 唯一阻断项彻底闭环且 `validate.sh constants` 零违例：`acceptance/verification/envelope-r5.md`、`envelope-r6.md`、`round-5.md` 及全变更目录 `.md` 均不再外泄 `[K1]`/`[K2]` 定义点以外的字面值，也不在含 `[K1]`/`[K2]` 的引用行混入等号，`validate.sh constants openspec/changes/zero-named-open-m1` 返回 exit 0 且 0 FAIL
  - b 全量 OpenSpec 机检闭合与完成期反模式报告哈希绑定：带 `CLOSURE_EXTRA_ROOTS` 与 `CRYSIRROR_SOURCE` 实跑 `validate.sh` 的 `review`、`leaf status`、`constants`、`wave`、`witness`、`comments`、`claims f`、`antipattern coverage`、`runtime-evidence`（7 份）与全部 9 域 `closure` 全部 `exit=0` 且 0 FAIL；`acceptance/anti-patterns.tsv` 最新批次含 `zero-named-open-m1` 全量 43 项反模式零命中记录，且内容 SHA-256 与末轮验证报告 `completion` 指针逐字符一致
  - c round-5 观察项处置与核心交付不变量零回退：`ORCHESTRATION.md` 台账已补记 `~/.pc2android/[K1]/` 当前保留 `staged-manifest.tsv` 清册的事实及 `round-5`→`round-6` 修复记录；`CRYSIRROR_SOURCE` 7 个共享 crate 仍严格 0 字节 diff，主仓无临时残留文件，活性规划文档无违规本机路径泄漏；`tests/test_zero_open_gate.py` 与 `tests/test_glyph_control_l10n_guard.py` 回归全绿
- exclusions: F4 二级域 delta spec 转正与 `openspec archive zero-named-open-m1` 归档操作（属人类明示确认法定停点）、两仓 git commit/push、M2 结转清册中明确延后至下档的非 M1 长尾项，以及重跑耗时 20+ 分钟的 `cargo test --release` 全量编译（round-5 已核验 7 引擎 1022 passed / 0 failed 且本轮未改动任何 Rust 源码）
- probe-budget: 每条不变量 ≤4 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量字母（a/b/c）+ 文件:行最小反例即停；包络外发现只入 observations
