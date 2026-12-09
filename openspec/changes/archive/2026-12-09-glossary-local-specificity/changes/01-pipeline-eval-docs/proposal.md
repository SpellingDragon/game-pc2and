# Proposal: 01-pipeline-eval-docs

## 目标

将 `00-local-term-discovery` 产出的纯本地特异性发现与单一真源常量接入主翻译流水线和离线评测工具：统一 `pc2android.py` 两处翻译缓存身份至 `glossary.CACHE_IDENTITY`（`[K3]`）、增强 `glossary_eval.py` 输出候选精度与长词发现统计并在仓外两套真实评测集实跑对比、同步更新策略与流程文档。

## 边界与依赖

- **父变更**：`glossary-local-specificity`
- **依赖**：`00-local-term-discovery`（硬依赖其导出的 `CACHE_IDENTITY`、`MAX_NGRAM`、`MAX_CANDIDATES`、新 `frequency_candidates` 与 `build` 统计摘要）
- **被依赖**：无（收尾汇总由顶层 F1–F4 消费本域的仓外实跑聚合指标与文档更新）
- **接口面**：
  - `skills/pc2android/scripts/pc2android.py`：`prepare_hymt3_catalog` 与 `run_hymt3_translation` 两处缓存身份列表改用 `glossary_lib.CACHE_IDENTITY`；并在 `prepare_hymt3_catalog` 检测 `glossary_meta.get('cleaning_failed')` 写出 `[remediation] hymt3 glossary cleaning failed ...` 修复日志（消除内捕静默，回应 r4 B1）；对外 CLI 参数与报告 schema 保持向后兼容；
  - `skills/pc2android/scripts/glossary_eval.py`：`score(...)` 返回字典保持原有键不变，新增 `candidate_precision`、`long_candidates`（长度大于 6 的候选数）与 `long_candidate_ratio`；
  - `docs/glossary-strategy.md` 与 `docs/translation-pipeline.md`：更新策略说明、缓存身份版本与仓外两套评测集的前后聚合指标对比。
- **禁止**：
  - 禁止修改 `skills/pc2android/scripts/glossary.py`（回写算法变更必须归回 `00-local-term-discovery`）；
  - 禁止在 `pc2android.py` 触碰缓存身份两处与 `cleaning_failed` 修复日志之外的翻译/打包逻辑；
  - 禁止将仓外评测集中的任何游戏原文、金标词条或对照译文写入仓库任何文件（含测试、文档与台账）；
  - 禁止修改 `requirements.txt` 或新增任何外部词频依赖。
