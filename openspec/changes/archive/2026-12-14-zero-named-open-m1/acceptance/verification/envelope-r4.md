# 审核包络 r4（冻结于派发前，R41）—— 域 09 规划修订 round-3 五项 frontier 与五项 observations 修复复验

- changed: openspec/changes/zero-named-open-m1/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md,acceptance/verification/round-3.md,acceptance/red-logs/C35.log,acceptance/red-logs/C36.log,acceptance/red-logs/C37.log}；changes/08-integration-and-delivery/proposal.md；changes/09-glyph-control-and-l10n-guard/{proposal.md,design.md,tasks.md,specs/glyph-control-and-l10n-guard/spec.md}；tests/test_glyph_control_l10n_guard.py
- invariants:
  - a 全部 round-3 不变量 a 阻断项已闭环：活性规划文档零 `/tmp/wt-` 与 `/tmp/*.log` 硬编码残留（除 `design.md` 守卫规则示例外零 `/Users/`），顶层 `design.md` D2 表与注释、`08`/`09` `proposal.md`、`ORCHESTRATION.md`、`tasks.md` 及 `specs/orchestration/spec.md` 在 `08`/`09` 依赖、写集错峰及 `09.4` 更新 `CHANGELOG.md` 门禁上完全一致；`09/design.md` 与 `09/proposal.md` 已彻底移除冲突 `AGENTS.md` 的循环复读/拟声词表白名单设计
  - b 零共享 crate 改动约束（`crates/crysirror-{core,runtime,text,audio,image,scene,lua}` 零 diff）与单一集成树 `CRYSIRROR_SOURCE`（含 `krkr` 白名单）资源纪律在全部文档与源码实测中保持一致
  - c 全部 round-3 不变量 c 阻断项与观测项已闭环：`09.3` 正负锚共用顶层 `check_engine_glyph_control_guard`（同时校验 `krkr` `layer_draw_text` `is_control`+`multiline Layer.drawText`、`willplus` `layout_glyphs` 与 `with_ruby` `is_control` 及双 crate `0x08` 回归测试，负锚喂入逐项违规合成样本全部判红）；`09.2` 补齐 `krkr_localization.apply_script` 原文回退与 `localization_table.REMEDIATION` 具名记录断言；`09.4` 统一 `runtime-evidence.tsv` 8 列头序 `engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes` 并复用 `test_zero_open_gate.evaluate_runtime_evidence_bound`；`09/design.md` 与 `09/spec.md` 明确区分单包清单 `runtime-evidence-krkr.tsv` 与多引擎汇总表 `runtime-evidence.tsv`；`C35`–`C37` 红日志已重采对齐当前测试行号
  - d 全图 9 域 40 叶无环零悬挂，`validate.sh review/constants/wave/claims s5/verify s5` 与 `09` 域 `closure` 全部 exit 0 且 0 FAIL
- exclusions: 09 域 S6 具体实现代码、KiriKiri 实机重打包结果与既有已勾域 01–07 的历史实施代码
- probe-budget: 每条不变量 ≤3 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量字母（a/b/c/d）+ 文件:行最小反例即停；包络外发现只入 observations
