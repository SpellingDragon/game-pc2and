<!-- 只编排：一级任务不产实现，实现与验证全部在 changes/ 域内 -->
<!-- 启动门：W2（01-hymt3-v4-pipeline-docs）前置为 00-glossary-language-agnostic 全部叶（00.1–00.3）经 leaf done 落账且导出 [K1] -->
<!-- 波次=汇报分组；解锁=依赖落账（⊘整波盲等）；严格隔离并行 zero-named-open-m1 改动 -->

# Tasks: language-agnostic-translation-v4

```mermaid
graph TD
  W1["W1 changes/00-glossary-language-agnostic/ 目标语脚本正交性与零词表术语去噪"]
  W2["W2 changes/01-hymt3-v4-pipeline-docs/ 按引擎换行+负例异构重试+缓存零毒化+实证文档"]
  W3["W3 收尾 F1-F4 契约/门禁/独立终审/归档与白名单提交"]
  W1 --> W2
  W2 --> W3
```

- [x] W1 changes/00-glossary-language-agnostic/ 落地目标语脚本正交性、全多语种零词表切分、纯数学重复退化过滤、前置单邻锁死过滤、清洗脚本护栏并升级 `CACHE_IDENTITY` 至 `[K1]`（叶 00.1–00.3） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] W2 changes/01-hymt3-v4-pipeline-docs/ 落地按引擎换行保护、按需换行提示注入、词段级负例异构重试与同模型语境自译软引导、缓存零毒化与 `[K2]` 隔离，并同步规则、策略、流程与 SBS 聚合实证文档（叶 01.1–01.4；前置：W1 启动门） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] F1 契约 diff=∅：核对全部 specs、D6 常数闭合与工作区翻译白名单边界 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/language-agnostic-translation-v4 && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh constants openspec/changes/language-agnostic-translation-v4
- [x] F2 全量门禁 exit 0：双域 closure、66 项翻译/术语单测与隔离提交树全量单元测试全绿（673 测 OK/42 跳） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/language-agnostic-translation-v4/changes/00-glossary-language-agnostic && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/language-agnostic-translation-v4/changes/01-hymt3-v4-pipeline-docs && python3 -m unittest tests/test_glossary_no_hardcoding.py tests/test_glossary_specificity.py tests/test_glossary_strategy.py tests/test_hymt3_language_gating.py tests/test_hymt3_respect_model.py tests/test_hymt3_translation.py
- [x] F3 DoD 收口：独立只读终审末轮（round-2.md）frontier 空且放行，仓外金标/1,920 行/81 回归/630 题 SBS 聚合实证齐备 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/language-agnostic-translation-v4 f
- [x] F4 归档与白名单推送（已获用户明示授权：三份主 spec 同步一致，归档至 `openspec/changes/archive/2026-12-13-language-agnostic-translation-v4/`，仅按 hunk 拆分提交翻译改动并推送 `origin/main`） —— 验证：openspec list --json && git status --short
