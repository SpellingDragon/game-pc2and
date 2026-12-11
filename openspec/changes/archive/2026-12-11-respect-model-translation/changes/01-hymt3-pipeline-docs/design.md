# Design: 01-hymt3-pipeline-docs

## 设计分段

### 1. 移除后置强制改写与默认模型锁死（叶 `01.1`）

- 删除 `normalize_hymt3_labels` 与 `enforce_hymt3_glossary` 及其全部 5 处调用（`hymt3_acceptable`、`hymt3_translation_confidence`、`prepare_hymt3_catalog` 的 `translator` 分支、`process_one` 返回值、`translations.setdefault` 兜底）。
- 清理 `hymt3_translation_confidence` 中对 `term.endswith('さん')` 称谓正则族与 `term == '若旦那'` / `'旦那'` 的硬编码特判，仅保留基于调用方传入 `glossary` 元组的通用原文未译检测（`term in prepared and expected not in restored and term in restored`）。
- 保持 `HYMT3_MODEL_NAME` 与 `hymt3_settings.HYMT3_MODEL_NAME` 均为 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变。
- 通过端到端直译症状测试（`test_symptom_e2e_respects_model_output_without_hardcoded_rewrites`）：不 mock `glossary.build`，经真实 `prepare_hymt3_catalog` / `run_hymt3_translation` 串联验证含 `【男子】`、`「日高さんが来た。」`、`若旦那`、`多分` 的输入行在基线下触发硬编码改写而在新实现下原样保留模型输出 `【男子】`、`日高先生`、`少东家`，且未注入任何硬编码词条。
- 同步对齐既有后置改写单测：`tests/test_hymt3_terms_pivot.py`（`test_explicit_terms_are_enforced_and_keyed_into_the_cache` 迁移为校验显式术语计入 `report['terms']`、`content_key` 及主批提示且原样尊重 `translator` 输出，不强行后置覆写）与 `tests/test_hymt3_translation.py` 中旧 `enforce_hymt3_glossary` / `若旦那` 特判断言。

### 2. 移除 B 类语义/语气正则，收紧结构/泄露/假名语言门控（叶 `01.2`）

- 删除 `HYMT3_NEGATIVE_SOURCE`、`HYMT3_NEGATIVE_TARGET`、`HYMT3_OBLIGATION_SOURCE`、`HYMT3_OBLIGATION_TARGET`、`HYMT3_OBLIGATION_BAD_TARGET`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive`，以及 `hymt3_acceptable` 和 `hymt3_translation_confidence` 中的 `隠/見えな` 反义词特判。
- 清理 `hymt3_output_sane` 中指向已删除 `HYMT3_NEGATIVE_EXTRA` 的 3 条过期提示片段，保留 JSON/转义/模板头/URL 泄露检测。
- 收紧 `hymt3_retry_prompt(text, terms, language=...)` 与 `hymt3_repair_prompt(source, target, terms, alternate=None, style=False, language=...)`，移除已废弃的 `negative` 参数与 `【补充要求】` 分支。
- `hymt3_acceptable(source, target, glossary=(), language=...)` 返回二元组 `(target, valid)`：
  - 全语言必检：`validate_hymt3_translation`（非空、控制标记/占位符守恒、换行数守恒）与 `think_leak.detect(target, prepared).leaked`；
  - `zh-Hans` 追加：`not hymt3_plain_kana(target)` 与 `hymt3_output_sane(target)`；非 `zh-Hans` 直接返回 `(target, valid)` 并在报告标 `experimental`。
- `hymt3_translation_confidence` 同步移除 `semantic_risk`、`negative_or_obligation` 与 `tone_sensitive`，保持既有返回结构不变：`reasons` 保留 `think_leak`、`unchanged`、`no_cjk` 及结构/假名/术语/长度原因，`signals` 保留 `valid`、`kana_residue`、`output_sane`、`unchanged`、`has_cjk`、`speaker_label_mismatch`、`glossary_variant`、`numeric_mismatch`、`length_ratio`、`agreement`。
- 同步对齐 `tests/test_hymt3_translation.py` 与 `tests/test_hymt3_language_gating.py`（保持 `test_hymt3_language_gating.py` 既有冻结测试方法名不变）。

### 3. 管线升版 `[K2]` 与有界流式原子落盘（叶 `01.3`）

- 将 `HYMT3_PIPELINE_VERSION` 升级为 `[K2]`，新增模块常量 `HYMT3_CACHE_FLUSH_ITEMS`（100）。
- `prepare_hymt3_catalog` 的 `translate_group` 改为有界流式批处理：
  - 单批函数 `translate_batch(batch)` 在同一工作线程中执行 `batch_translate(batch, target_server)`（异常时记录 `batch_failed = len(batch)` 并置 `[None] * len(batch)`），随即逐条调用 `process_one(text, target)` 完成校验与按需单条重试/修复，返回 `(batch_failed, results)`；
  - 主循环用 `concurrent.futures.wait(in_flight, return_when=FIRST_COMPLETED)` 与上限 `max_in_flight = max(workers * 2, 2)` 持续投喂并即时收割完成批次；收割同轮 `done` 集合时**先遍历合入全部无异常已完成批次**、暂存首个异常 `pending_error` 而不在中间提前抛出，避免乱序异常丢弃同轮已成功批次；
  - 每轮无异常批次合入 `translations` 与 `stats` 后，满足 `flushed == 0 or completed - flushed >= HYMT3_CACHE_FLUSH_ITEMS` 时立即调用 `write_json_atomic(cache, translations)` 并打印 `HYMT3: {completed}/{len(pending)} translated ({rate:.2f}/s)`（`flush=True`）；若存在 `pending_error` 或外层捕获中断/异常退出，在 `finally` 中只要 `completed > flushed` 必执行一次 `write_json_atomic(cache, translations)` 保护性原子刷盘并取消未启动 future 后再重抛异常；正常循环结束后若 `completed > flushed` 亦补刷一次原子落盘。
- 缓存路径由 `hymt3_cache_path` 使用 `[K2]` 前缀 + `cache_inputs`（含 `glossary_lib.CACHE_IDENTITY` `[K1]`）派生；
  `prepare_hymt3_catalog` 与 `run_hymt3_translation` 产出一致路径和内容键，与旧版 `glossary=hybrid-v2` / `hy-mt3-single-v2` 缓存彻底隔离且不修改旧缓存字节。

### 4. 原则与策略文档同步（叶 `01.4`）

- `AGENTS.md`：增加明确开发禁令——任何翻译与术语工作禁止硬编码词表、称谓映射、停用词表、语义正则或后置强制改写，默认模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf`，尊重模型输出。
- `skills/pc2android/README.md`：在「数据与本地化」节补齐「翻译尊重模型输出（零硬编码与零后置改写）」与流式原子落盘契约条款。
- `docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md`：同步删除旧 `enforce`、`PROPER_NOUN_STOPLIST`、`…さん` 规则映射与全批阻塞写盘现行描述，记录模型标签层、流式增量落盘与 `[K1]`/`[K2]` 缓存隔离（保留历史聚合评估数字与零外部词典声明以兼容既有文档契约测试；历史研究报告 `docs/auto-localization-methodology.md` 保留实验史料原貌）。

## 生命周期与三态不变量

- `post_disk`：`write_json_atomic` 经 `.tmp` + `os.replace` 原子落盘，任意中途中断后目标缓存 JSON 始终完整可解析；旧版 v2 缓存零修改。
- `post_memory`：无新增进程级全局可变状态，`ThreadPoolExecutor` 与在途 `in_flight` 字典局限于单次 `translate_group` 作用域并在退出时清理；异常不泄露残留子进程（原有 `finally` 保持不变）。
- `post_retry`：中断后以相同缓存路径重跑仅翻译未落盘的剩余 `pending` 条目，已落盘批次零重复请求且结果一致。
