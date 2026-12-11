# Proposal: 00-glossary-no-hardcoding

## 目标

彻底清除 `skills/pc2android/scripts/glossary.py` 中所有硬编码译名词表、称谓映射、标签改写与常用词停用表，使冷启动术语自举完全尊重模型输出与纯本地统计特异性发现，并将 `CACHE_IDENTITY` 升级为单一真源常量 `[K1]` 以隔离旧缓存产物。

## 边界与依赖

- **父变更**：`respect-model-translation`
- **依赖**：无（先行域，仅依赖 Python 标准库 `bisect`/`json`/`math`/`re`）
- **被依赖**：`01-hymt3-pipeline-docs`（消费本域去硬编码后的 `glossary.build`、`glossary.is_hint_term` 与升级后的 `glossary.CACHE_IDENTITY` `[K1]`）
- **接口面**：
  - `skills/pc2android/scripts/glossary.py`：
    - 移除硬编码函数/常量：`normalize_labels`（含 `__all__` 导出）、`PROPER_NOUN_STOPLIST`、`_NAME`、`_names` 及 `_rules_glossary` 内的亲族/角色/12 词固定译名表；
    - 保持公开入口签名兼容：`STRATEGIES`、`DEFAULT_STRATEGY`、`MAX_NGRAM`、`HINT_MAX_KANJI_LEN`、`MAX_CANDIDATES`、`TOP_K`、`CLEAN_CHUNK`、`CACHE_IDENTITY`（升级为 `[K1]`）、`build`、`clean_with_model`、`frequency_candidates`、`hint_terms`、`is_hint_term`、`unigram_baseline`；
    - `_rules_glossary` 仅抽取 `【…】` 说话人标签并经 `translate_label` 模型翻译，原样保留模型译文（失败回退原标签）；
    - `is_hint_term` 仅按结构化字形、连接符与长度守卫判定资格。
- **禁止**：
  - 禁止保留或新增任何硬编码源词→译名映射、称谓后缀映射或固定常用词停用表；
  - 禁止破坏既有的纯本地单字词频基线与四维特异性发现算法（`unigram_baseline` / `frequency_candidates`）；
  - 禁止引入任何外部词典或第三方 Python 依赖；
  - 禁止触碰 `skills/pc2android/scripts/pc2android.py`、`AGENTS.md`、`skills/pc2android/README.md` 或 `docs/*.md`。
