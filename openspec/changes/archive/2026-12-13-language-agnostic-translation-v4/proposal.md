# Proposal: language-agnostic-translation-v4

## Why

在 2026-12-11 完成 `respect-model-translation`（v3）移除显式硬编码词表/称谓映射/后置强制改写与语义正则之后，仓外实测与代码审计仍暴露四类系统性问题：

1. **术语发现与未译护栏仍隐含源语言假设**：`glossary.py` 仍仅按 CJK/假名/拉丁切分并依赖日语助词/动词边缘与英文停用词启发；`localization_table.py`、`rgss3_localization.py` 与 `pc2android.py` 仍围绕 `zh-Hans` 假名残留构造未译检测，无法统一覆盖多源语/多目标语脚本。
2. **换行校验与顽固未译词段重试未分引擎与根因**：按行回写引擎（`rpgm`）与单串折行引擎（`willplus`/`krkr`/`rgss3`/`qlie`/CrySirror 运行时覆盖表）共用单一换行等式，且失败译文重试未携带词段级负例原因、无同模型语境自译软引导、未解决条目会污染磁盘缓存。
3. **零词表化后词表噪声与无条件换行规则引发盲评回落**：在去除源语言硬编码词表与提示后，首轮 `v4(初版)` 虽将 1,920 行确定性不可接受项从 8 压降至 1、81 条历史回归清零，但在 640 题高置信 SBS 盲评中均值回落至 `0.4508`（`[0.3892, 0.5058]`，3:0 全票 61 vs 79）。43 批 / 344 行五臂受控消融将根因钉死在：单字连复与高占比叠字拟声串、单邻锁死/自延展截断片、清洗层未拦住的罗马音译名污染了主批术语提示，以及纯单行批次无条件注入多行换行规则诱发格式抖动。
4. **文档与实证需闭环沉淀**：需要将零源语言硬编码原则、四项纯统计/脚本正交性收口修复以及仓外金标精度、1,920 行确定性、81 条历史回归与两轮 640+630 题 SBS 盲评聚合实证同步入库。

## What Changes

按两域顺序推进（详见顶层 [design.md](design.md)）：

- **域 `00-glossary-language-agnostic`**（扩展 `local-term-discovery`）：
  - 在 `localization_table.py` 单点定义 `TARGET_ALLOWED_SCRIPTS`、`TARGET_PRIMARY_SCRIPTS`、`CONTINUOUS_SCRIPTS`、`has_foreign_script`、`foreign_script_segments`、`has_target_script` 与全目标语 `target_leaks_source_language`；
  - 将 `glossary.py` 改造为全 Unicode 连续/空白分词双通道 + 大语料自适应均匀边缘抑制（零源语言助词/停用词表），落地纯数学重复退化过滤（`_is_degenerate_repetition`）、前置单邻锁死/自延展截断片过滤（`_is_boundary_locked_fragment`：`SAME_SCRIPT_LOCK_RATIO=0.90` / `SELF_EXTEND_RATIO=0.50`）、源语言无关通用结构化 `is_hint_term` 守卫及 `clean_with_model` 目标语主书写系统正交性护栏（`_is_valid_cleaned_target`）；
  - 升级 `glossary.CACHE_IDENTITY` 为 `[K1]`。
- **域 `01-hymt3-v4-pipeline-docs`**（扩展 `translation-defaults` 与 `glossary-pipeline-eval`）：
  - 在 `localization_adapters.py` 以 `requires_exact_newlines` 单点声明按引擎换行语义（仅 `rpgm` 强制等行数，其余单串/覆盖表引擎采用上限 `target <= source`），同步升级 `rgss3_localization.reject_invalid_targets` 按目标语脚本校验；
  - 在 `pc2android.py` 落地源语言无关提示词、按需注入第 5 条换行约束（仅当批次含 `\n`）、首尾换行外框保护、单句相关术语过滤、批折半重试、带完整残留词段原因的负例异构重试链（含同模型语境自译软引导与泄露洁净逃逸）、尾轮有界回炉（最多 2 轮）、未解决条目缓存零毒化与旧缓存复验重排，升级 `HYMT3_PIPELINE_VERSION` 为 `[K2]`；
  - 同步更新 `AGENTS.md`、`skills/pc2android/README.md`、`docs/auto-translation.md`、`docs/glossary-strategy.md` 与 `docs/translation-pipeline.md`，记录四项收口修复、两套金标精度提升及 1,920 行确定性与两轮 SBS 盲评聚合实证。

## Non-Goals（显式裁剪）

- **不更换默认模型**：默认模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，`requirements.txt` 零新增外部词典或三方依赖。
- **零触碰并行工作流**：原样保留工作区中正在进行中的 `openspec/changes/zero-named-open-m1/` 及全部 CrySirror 五平面/音频/Aoi 转码改动（含 `pc2android.py` 与 `skills/pc2android/README.md` 中的非翻译 hunk、`crysirror_pad.py`、`Native.java`、`tests/test_delivery_path.py`、`tests/test_zero_open_gate.py`、`tests/test_aoi_iv50_transcode.py`）。
- **数据不外带**：游戏原文、金标、盲评题目与原始译文全部留在仓外，仓库仅保留代码、测试、规格与聚合指标。

## S1 症状三件与必答一问

- **问题定义**：在不引入任何源语言硬编码词表、停用词、语法规则或后置强制改写的前提下，实现源语言无关的术语自举与目标语脚本未译护栏、按引擎换行保护、词段级负例异构重试与缓存零毒化，并通过四项纯统计/正交性收口修复消除 `v4(初版)` 术语污染与格式抖动，在 1,920 行达到 0 不可接受项且在 630 题高置信 SBS 盲评中追平 `v3`。
- **直译测试锚**：`tests/test_glossary_specificity.py::TestHintAndBuild::test_degenerate_repetitions_same_script_lock_and_self_extending_slices_filtered`、`tests/test_glossary_no_hardcoding.py::TestGlossaryNoHardcoding::test_clean_with_model_enforces_target_script_orthogonality` 与 `tests/test_hymt3_respect_model.py::TestRespectModelTranslation::test_structured_prompt_injects_newline_constraint_only_for_multiline_batches`（叠加全量 66 项翻译/术语单测与仓外 1,920 行 + 81 条回归 + 630 题 SBS 复验）。
- **必答一问预答**（「做完后，零词表导致的拟声/截断片/罗马音词表污染、单行批多余换行规则干扰或未译残留落盘污染缓存还会发生吗？」）：**不会**——四项纯数学/纯统计/正交性护栏与缓存零毒化已由单测与全量实测双锁，1,920 行不可接受项 0、81 条历史回归 0、630 题 SBS 均值 `0.4875`（`[0.4283, 0.5433]`，3:0 `71:71`）。

## Capabilities

### Modified Capabilities

- `local-term-discovery`：全多语种零词表切分、纯数学重复退化过滤、前置单邻锁死/自延展截断片过滤、通用结构化 `is_hint_term`、`clean_with_model` 目标语主书写系统正交性护栏与 `[K1]` 缓存身份升级（下沉 `changes/00-glossary-language-agnostic/specs/local-term-discovery/spec.md`）。
- `translation-defaults`：全目标语非目标语脚本未译护栏、按引擎适配器语义换行护栏、按需换行提示注入、词段级负例异构重试与同模型语境自译软引导、缓存零毒化与旧缓存复验重排（下沉 `changes/01-hymt3-v4-pipeline-docs/specs/translation-defaults/spec.md`）。
- `glossary-pipeline-eval`：双入口 `[K1]` / `[K2]` 缓存版本隔离，以及规则、策略、流程文档与消融/SBS 聚合实证同步（下沉 `changes/01-hymt3-v4-pipeline-docs/specs/glossary-pipeline-eval/spec.md`）。
