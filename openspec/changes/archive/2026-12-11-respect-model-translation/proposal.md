# Proposal: respect-model-translation

## Why

当前本地模型翻译管线（[skills/pc2android/scripts/glossary.py](../../../../skills/pc2android/scripts/glossary.py) 与 [skills/pc2android/scripts/pc2android.py](../../../../skills/pc2android/scripts/pc2android.py)）在默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 之上叠加了多处硬编码词表、称谓规则、后置强制改写与中文语义正则，并存在批处理全量阻塞才首次落盘的问题，导致四类明确症状：

1. **硬编码词表与称谓映射越权篡改译名**：`glossary.py` 的 `_rules_glossary` 强行注入 `Xさん→X同学`、亲族/角色映射及 12 词固定映射表（`若旦那→小少爷`、`多分→大概` 等），`normalize_labels` 硬改模型译出的说话人标签（如 `男子→男生`），`PROPER_NOUN_STOPLIST` 维护 30 词硬编码停用表。
2. **后置强制覆写破坏上下文合法译文**：`pc2android.py` 的 `enforce_hymt3_glossary` 与 `normalize_hymt3_labels` 在模型输出后暴力替换称谓与词表条目（如把模型依语境译出的 `日高先生` 强改为 `日高同学`、把 `男子` 强改为 `男生`），并在 `hymt3_translation_confidence` 中对 `さん` 与 `若旦那` 写死特判。
3. **语义/语气正则误判拖慢并干扰合法译文**：`HYMT3_NEGATIVE_*`、`HYMT3_OBLIGATION_*`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive` 与 `隠/見えな` 反义词特判以粗粒度正则否决合法中文译文，强行触发多余重试/修复甚至回退原文。
4. **全批阻塞才首次写盘与上报进度**：`prepare_hymt3_catalog` 先等待全部批次 `batch_futures` 结束才进入单条落盘循环，导致万行级翻译长时间零缓存落盘、零实时进度输出，一旦中断前序工作全部丢失。

用户明确拍板：保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，任何翻译工作禁止硬编码词表、称谓映射、停用词表、语义/语气正则或后置强制改写规则，尊重模型输出（仅保留格式/标签/换行、模型自评泄露、提示语泄露与中文假名残留护栏）；一并落地批次流式原子落盘与实时进度，并以独立新版缓存身份（`[K1]`）与管线版本（`[K2]`）隔离旧产物，且将该原则写入 `AGENTS.md`、`skills/pc2android/README.md` 与能力主规格。

## What Changes

按两域顺序推进（详见顶层 [design.md](design.md)）：

- **域 `00-glossary-no-hardcoding`**（扩展既有能力 `local-term-discovery`）：
  - 移除 `glossary.py` 中的 `normalize_labels`、`_NAME` / `_names`、亲族/角色表、`Xさん→X同学` 规则与 12 词固定映射表；`_rules_glossary` 仅抽取结构化说话人标签 `【…】` 并交模型 `translate_label` 翻译、原样尊重模型输出（失败回退原标签）；
  - 移除 `PROPER_NOUN_STOPLIST` 与 `is_hint_term` 中的 `endswith('さん')` 称谓特判，使 `is_hint_term` 仅保留纯结构化字形、连接符与长度守卫；
  - 升级 `glossary.CACHE_IDENTITY` 为 `[K1]`，保持纯本地特异性发现与清洗异常内捕降级不变，并同步对齐既有术语策略与特异性单测。
- **域 `01-hymt3-pipeline-docs`**（扩展既有能力 `translation-defaults` 与 `glossary-pipeline-eval`）：
  - 移除 `pc2android.py` 的 `enforce_hymt3_glossary`、`normalize_hymt3_labels` 及全部调用点，移除 `hymt3_translation_confidence` 中 `さん`/`若旦那` 硬编码特判，保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变；
  - 移除 `HYMT3_NEGATIVE_*`、`HYMT3_OBLIGATION_*`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive` 与反义词正则；`hymt3_acceptable` 收紧为返回 `(target, valid)`，仅保留格式/标记/换行、`think_leak` 与 `zh-Hans` 限定的假名残留/提示语泄露检查；
  - 升级 `HYMT3_PIPELINE_VERSION` 为 `[K2]`，将 `prepare_hymt3_catalog` 批次调度改造为有界流式批处理与增量原子落盘（首批完成即写盘并打印进度，中断续跑跳过已落盘批次），
    确保与旧 `glossary=hybrid-v2` / `hy-mt3-single-v2` 缓存严格隔离；
  - 将「尊重模型输出、禁止硬编码词表/称谓映射/后置改写/语义正则、流式落盘与新缓存身份」原则落盘至 `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md`。

## Non-Goals（显式裁剪）

- **不更换默认翻译模型**：默认模型仍为 `Hy-MT3-1.8B-Q4_K_M.gguf`，不更改模型下载链、采样参数或量化版本。
- **不触碰在途任务与无关变更**：不干预运行中的 `kyuujin-out-w11` 进程与旧缓存文件，不修改未归档的 `openspec/changes/unsupported-engines/`，不重打真机 APK。
- **不删改纯本地统计分词边界**：保留 `glossary.py` 中用于 `frequency_candidates` 统计切分的词边界/连接符规则与四维特异性打分引擎（它们只用于候选切分、不生成译名且不改写模型输出）。
- **不引入外部词典或新三方依赖**：`requirements.txt` 保持不变。

## S1 症状三件与必答一问

- **问题定义**：保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，任何翻译工作禁止硬编码词表、称谓映射、停用词表、语义正则或后置强制改写规则，尊重模型输出（仅留格式/泄露/假名护栏），并实现批次流式落盘与实时进度，以新版缓存身份隔离旧产物且将原则写入 `AGENTS.md`、`skills/pc2android/README.md` 与主规格。
- **直译测试锚（验收矩阵第 1 行）**：`tests/test_hymt3_respect_model.py::TestRespectModelTranslation::test_symptom_e2e_respects_model_output_without_hardcoded_rewrites`（不 mock `glossary.build`，经真实生产入口 `prepare_hymt3_catalog` / `run_hymt3_translation` 输入含 `【男子】`、`「日高さんが来た。」`、`若旦那`、`多分` 样本：验证 `glossary.build` 不未经模型就注入 `X同学`/`小少爷`/`大概` 或改写 `男子`，模型合法译文 `【男子】`、`日高先生`、`少东家` 原样保留不被篡改，默认模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf`；第一天必红，回滚必红；否定/义务/反义词意译端到端由 `[C5]` 独立锁死）。
- **必答一问预答**（「这一整套做完，硬编码词表/称谓映射/后置改写覆写模型输出或全批阻塞不写盘还会发生吗？」）：**不会**——全部硬编码映射/停用表/语义正则/后置替换点从生产源码移除并由 `forbid` 机判与端到端测试双锁，首批完成即原子落盘并输出进度。

## Capabilities

### Modified Capabilities

- `local-term-discovery`：移除硬编码词表、称谓映射、标签改写与停用词表，升级缓存身份 `[K1]`（下沉 `changes/00-glossary-no-hardcoding/specs/local-term-discovery/spec.md`）。
- `translation-defaults`：尊重模型输出（零后置改写、零语义/语气正则，保留格式/泄露/假名按语言门控护栏）、默认模型锁定与批次流式原子落盘（下沉 `changes/01-hymt3-pipeline-docs/specs/translation-defaults/spec.md`）。
- `glossary-pipeline-eval`：新版缓存身份 `[K1]` 与管线版本 `[K2]` 双入口隔离，以及规则/策略/流程文档同步（下沉 `changes/01-hymt3-pipeline-docs/specs/glossary-pipeline-eval/spec.md`）。
