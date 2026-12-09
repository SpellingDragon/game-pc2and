# Proposal: 00-local-term-discovery

## 目标

将 `skills/pc2android/scripts/glossary.py` 的冷启动术语候选层升级为零外部词典、含单字词频基线的纯项目本地发现与特异性筛选引擎：把候选上限由 6 扩至 `[K1]`，以单字基线凝聚度、边界邻接熵、C-value 嵌套扣减与分块突发性替代原始 DF 硬截断，并同步放宽 `is_hint_term` 与导出单一真源常量。

## 边界与依赖

- **父变更**：`glossary-local-specificity`
- **依赖**：无（本域为先行域，仅依赖 Python 标准库 `collections`/`json`/`math`/`re`）
- **被依赖**：`01-pipeline-eval-docs`（消费本域导出的 `CACHE_IDENTITY`、`MAX_NGRAM`、`MAX_CANDIDATES`、新 `frequency_candidates` 与 `build` 统计摘要）
- **接口面**：
  - `skills/pc2android/scripts/glossary.py` 公开符号保持向后兼容：`STRATEGIES`、`DEFAULT_STRATEGY`、`TOP_K`（指向 `MAX_CANDIDATES`）、`CLEAN_CHUNK`、`build`、`clean_with_model`、`frequency_candidates`、`hint_terms`、`is_hint_term`、`normalize_labels`；
  - 新增并导出单一真源契约常量与基线入口：`MAX_NGRAM`（`[K1]`）、`HINT_MAX_KANJI_LEN`（`[K1]`）、`MAX_CANDIDATES`（`[K2]`）、`CACHE_IDENTITY`（`[K3]`）、`unigram_baseline`。
- **禁止**：
  - 禁止引入任何外部静态词典文件或第三方 Python 包；
  - 禁止将单字直接输出为术语表或 `hint_terms` 条目；
  - 禁止触碰 `skills/pc2android/scripts/pc2android.py`、`skills/pc2android/scripts/glossary_eval.py` 或任何 `docs/*.md`；
  - 禁止引入跨调用共享可变全局缓存。
