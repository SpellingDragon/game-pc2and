# 审核包络 r3（冻结于派发前，R41）—— 新增域 09-glyph-control-and-l10n-guard 规划修订复审

- changed: openspec/changes/zero-named-open-m1/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md,acceptance/DOD.md,acceptance/claims.tsv,acceptance/red-logs/C35.log,acceptance/red-logs/C36.log,acceptance/red-logs/C37.log}；changes/08-integration-and-delivery/{proposal.md,tasks.md}；changes/09-glyph-control-and-l10n-guard/{proposal.md,design.md,tasks.md,specs/glyph-control-and-l10n-guard/spec.md,acceptance/closure.tsv,acceptance/derived.tsv}；tests/test_glyph_control_l10n_guard.py
- invariants:
  - a 新增域 09-glyph-control-and-l10n-guard（09.1–09.4）与顶层 proposal/design(D1-D3)/tasks/ORCHESTRATION/specs/DOD/claims 及 08-integration-and-delivery 依赖全文档一致，资产卫生守卫零违规（无游戏原句、无 /Users/ 或 /tmp/wt- 硬编码）
  - b 零共享 crate 改动约束（不改 crysirror-{core,runtime,text,audio,image,scene,lua}）与既有资源纪律（单一集成树复用、禁子代理自行编译/打包/碰模拟器、由 Ω 串行调度）在 09 域与顶层文档完全一致
  - c 新增首日红锚 tests/test_glyph_control_l10n_guard.py 覆盖 HY-MT3 控制字符/结构化泄漏（09.1）、本地化表/回写适配器闸门（09.2）、crysirror-krkr/crysirror-willplus 控制字符渲染防御（09.3）与 KiriKiri 反馈样本真机 SHA-256 绑定（09.4），且 09.1–09.4 修前正锚全部真实红灯、负锚调用共享判定函数、红日志 C35/C36/C37 在档
  - d 全图 9 域 40 叶无环零悬挂，validate.sh review/constants/wave/claims s5 与 09 域 closure 全部 exit 0，08.1–08.7 依赖正确衔接 09.2/09.3/09.4
- exclusions: 09 域 S6 具体实现代码、KiriKiri 实机重打包结果与既有已勾域 01–07 的历史实施代码
- probe-budget: 每条不变量 ≤3 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量字母（a/b/c/d）+ 文件:行最小反例即停；包络外发现只入 observations
