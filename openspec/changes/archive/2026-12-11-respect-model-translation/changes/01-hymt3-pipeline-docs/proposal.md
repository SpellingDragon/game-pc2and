# Proposal: 01-hymt3-pipeline-docs

## 目标

将 `skills/pc2android/scripts/pc2android.py` 的本地模型翻译管线彻底切换为「尊重模型输出」范式：保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，移除后置强制改写（`enforce_hymt3_glossary` / `normalize_hymt3_labels`）与 B 类语义/语气正则（否定/义务/反义词/语气），仅保留格式/标签/换行、`think_leak` 与 `zh-Hans` 限定的假名残留/提示语泄露护栏；升级管线版本至 `[K2]` 并改造批次调度为有界流式原子落盘与实时进度输出；同步更新 `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md`。

## 边界与依赖

- **父变更**：`respect-model-translation`
- **依赖**：`00-glossary-no-hardcoding`（硬依赖其清除硬编码后的 `glossary.build`、`glossary.is_hint_term` 与新版 `glossary.CACHE_IDENTITY` `[K1]`）
- **被依赖**：无（顶层收尾 F1–F4 消费本域全部代码、单测与文档契约）
- **接口面**：
  - `skills/pc2android/scripts/pc2android.py`：
    - 移除 `enforce_hymt3_glossary`、`normalize_hymt3_labels`、`HYMT3_NEGATIVE_SOURCE`、`HYMT3_NEGATIVE_TARGET`、`HYMT3_OBLIGATION_SOURCE`、`HYMT3_OBLIGATION_TARGET`、`HYMT3_OBLIGATION_BAD_TARGET`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive`；
    - `HYMT3_MODEL_NAME` 保持 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，`HYMT3_PIPELINE_VERSION` 升级为 `[K2]`，新增导出常量 `HYMT3_CACHE_FLUSH_ITEMS`（100）；
    - `hymt3_acceptable(source, target, glossary=(), language=...)` 返回二元组 `(target, valid)`；`hymt3_retry_prompt` 与 `hymt3_repair_prompt` 移除无效的 `negative` 参数；`hymt3_translation_confidence` 移除 `semantic_risk` / `tone_sensitive` 及硬编码称谓/`若旦那`特判；
    - `prepare_hymt3_catalog` 批次调度改为有界流式批处理，首批完成即原子写盘并打印进度，中断后重跑跳过已落盘批次；`prepare_hymt3_catalog` 与 `run_hymt3_translation` 共同消费 `[K1]` 与 `[K2]` 隔离旧缓存；
  - `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`、`docs/auto-translation.md`：同步写入尊重模型输出原则、流式落盘机制与新版缓存/管线身份。
- **禁止**：
  - 禁止修改 `skills/pc2android/scripts/glossary.py`（术语层改动归属 `00-glossary-no-hardcoding`）；
  - 禁止更换默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 或修改 `hymt3_settings.MODEL_SOURCES` / 采样参数；
  - 禁止在 `pc2android.py` 触碰 HYMT3 翻译管线段之外的打包/适配器/宿主逻辑；
  - 禁止修改 `openspec/changes/unsupported-engines/`、`requirements.txt` 或在途外部构建缓存。
