# Proposal: 01-hymt3-v4-pipeline-docs

## 目标

基于域 `00-glossary-language-agnostic` 提供的目标语脚本正交性底座与去噪词表，在 `localization_adapters.py`、`rgss3_localization.py` 与 `pc2android.py`（仅 HYMT3 翻译管线段）落地按引擎适配器语义换行护栏、按需换行提示注入、词段级负例异构重试与同模型语境自译软引导、缓存零毒化与旧缓存复验重排及 `[K2]` 版本隔离，并同步更新 `AGENTS.md`、`skills/pc2android/README.md`（仅翻译段）及三份 `docs/` 翻译文档记录完整消融与 SBS 聚合实证。

## 边界与依赖

- **父变更**：`language-agnostic-translation-v4`
- **依赖**：`00-glossary-language-agnostic`（消费 `localization_table.has_foreign_script` / `foreign_script_segments` / `has_target_script` / `target_leaks_source_language` 及升级后的 `glossary.CACHE_IDENTITY` `[K1]` 与 `glossary.build`）
- **被依赖**：无（收口域，由顶层 W3 收尾验收）
- **接口面**：
  - `skills/pc2android/scripts/localization_adapters.py`：新增 `EngineAdapter.exact_newlines` 与单点查询函数 `requires_exact_newlines(adapter_name)`；
  - `skills/pc2android/scripts/rgss3_localization.py`：`reject_invalid_targets` 按 `table.locale` 调用 `target_leaks_source_language(source, target, language)`；
  - `skills/pc2android/scripts/pc2android.py`（HYMT3 翻译段）：升级 `HYMT3_PIPELINE_VERSION` 为 `[K2]`，更新 `hymt3_structured_prompt`（仅当批次含 `\n` 按需注入换行约束）、`hymt3_validation_issues`、`hymt3_acceptable`、`prepare_hymt3_catalog`（负例异构重试、同模型语境自译、批折半回退、尾轮有界回炉、未解决条目零落盘、旧缓存复验重排）与 `run_hymt3_translation`；
  - 规则与文档：`AGENTS.md`、`skills/pc2android/README.md`（仅翻译段）、`docs/auto-translation.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`。
- **禁止**：
  - 禁止更改默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 或引入硬编码词表/源语言规则/后置改写；
  - 禁止修改或提交工作区并行进行中的 `zero-named-open-m1` 文件及 `pc2android.py` / `skills/pc2android/README.md` 中的非翻译 hunk；
  - 禁止将任何游戏原文、角色名、金标或盲评原题写入仓库文档。
