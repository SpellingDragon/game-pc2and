# Proposal: 00-glossary-language-agnostic

## 目标

将术语自举与脚本检测底座彻底升级为源语言无关实现：在 `localization_table.py` 单点定义目标语允许/主书写系统集合与非目标语脚本检测；在 `glossary.py` 落地全 Unicode 连续/空白分词双通道与大语料自适应边缘抑制、纯数学重复退化过滤、前置单邻锁死/自延展截断片过滤、通用结构化 `is_hint_term` 与 `clean_with_model` 目标语主书写系统正交性护栏，并升级 `CACHE_IDENTITY` 为 `[K1]`。

## 边界与依赖

- **父变更**：`language-agnostic-translation-v4`
- **依赖**：无（先行域，仅依赖 Python 标准库 `bisect`/`json`/`math`/`re`/`unicodedata`）
- **被依赖**：`01-hymt3-v4-pipeline-docs`（消费 `localization_table.has_foreign_script` / `foreign_script_segments` / `has_target_script` / `target_leaks_source_language` 及升级后的 `glossary.build` / `glossary.CACHE_IDENTITY` `[K1]`）
- **接口面**：
  - `skills/pc2android/scripts/localization_table.py`：导出 `TARGET_ALLOWED_SCRIPTS`、`TARGET_PRIMARY_SCRIPTS`、`CONTINUOUS_SCRIPTS`、`SYLLABIC_OR_LOGOGRAPHIC_SCRIPTS`、`char_script`、`is_continuous_script`、`canonical_language`、`allowed_scripts_for`、`foreign_script_runs`、`foreign_script_segments`、`has_foreign_script`、`has_target_script`、`target_leaks_source_language`；
  - `skills/pc2android/scripts/glossary.py`：导出 `CACHE_IDENTITY`（升级为 `[K1]`）、`EDGE_FUNC_DF`、`SAME_SCRIPT_LOCK_RATIO`、`SELF_EXTEND_RATIO`、`frequency_candidates`、`clean_with_model`、`build`、`is_hint_term`、`hint_terms`、`unigram_baseline`。
- **禁止**：
  - 禁止引入任何特定源语言助词表、停用词表、拟声词表、外部静态词典或第三方 Python 依赖；
  - 禁止触碰 `skills/pc2android/scripts/pc2android.py`、`AGENTS.md`、`docs/*.md` 或并行变更 `zero-named-open-m1` 的任何文件。
