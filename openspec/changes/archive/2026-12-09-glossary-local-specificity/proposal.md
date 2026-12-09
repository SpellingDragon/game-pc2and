# Proposal: glossary-local-specificity

## Why

当前翻译管线在冷启动术语自举时，[skills/pc2android/scripts/glossary.py](../../../../skills/pc2android/scripts/glossary.py) 将候选 n-gram 长度硬截在 6 字符，且仅按文档频次（DF ≥ 2）排序后硬截断取前 `[K2]` 条；仓外基线实测显示，模型清洗层（1.8B/7B）几乎不过滤（精度仅约 0.07–0.09 候选级 / ~0.2 清洗级），导致三类明确症状：

1. **长专名被截断**：超过 6 字的片假名西洋人名、复合地名/组织名/技能名及含内部连接符（如 `の`、`・`）的专名无法完整进入候选，且 `is_hint_term` 将纯汉字上限同样锁死在 6 字。
2. **截断残片与固定重复句混入**：仅靠「母串频次 ≥ 子串」剪枝过于严苛，扩长后长专名碎片和固定重复长句极易占据候选位。
3. **高频日常通用词挤占真实专名**：仅靠原始频次硬截断会把全篇均匀出现的日常词排在低频游戏专名之前，只能靠不断抬高硬截断名额兜底。

用户明确拍板采用**零外部词典、纯项目本地分析**路线：在项目文案内部建立**单字词频基线（1-gram 分布）**以刻画普通词/普通字分布，把 n-gram 上限扩至 `[K1]`，结合内部凝聚度、嵌套独立性、边界独立性与语篇突发性进行特异性筛选，替代机械硬截断。

## What Changes

按两域拆分推进（详见顶层 [design.md](design.md)）：

- **域 `00-local-term-discovery`**：在 `skills/pc2android/scripts/glossary.py` 内实现纯项目本地术语发现引擎：
  - 建立项目内单字词频基线（1-gram TF、DF、分段分布与字符级自信息），用于刻画普通词分布并作为多字凝聚度参照；
  - 将候选上限从 6 扩至 `[K1]`，分离边界助词禁令与内部连接符（允许 `の`、`・`、`ー` 等内部出现），并补齐拉丁/空格词元通道；
  - 用单字基线 PMI/字符稀有度 + 左右邻接熵 + C-value 嵌套扣减 + 分块突发性 + 上下文特征计算综合特异性分，以动态特异性筛选替代强制凑满 `[K2]`（保留 `[K2]` 安全上限）；
  - 放宽 `is_hint_term` 长度上限至 `[K1]` 并兼容连接符复合专名与拉丁专名，收紧 `clean_with_model` 提示词并导出单一真源常量 `[K1]`/`[K2]`/`[K3]`。
- **域 `01-pipeline-eval-docs`**：
  - 将 `skills/pc2android/scripts/pc2android.py` 两处翻译缓存身份统一收口到 `glossary.CACHE_IDENTITY`（`[K3]`），隔离旧 6-gram 管线缓存；
  - 增强 `skills/pc2android/scripts/glossary_eval.py` 输出候选精度（`candidate_precision`）、长词占比与筛选摘要，并在仓外两套评测集（`~/.pc2android/eval/qingmi`、`yingduo`）实跑前后对比；
  - 同步更新 `docs/glossary-strategy.md` 与 `docs/translation-pipeline.md`，仅记录方法与聚合指标，严禁游戏文本或金标入仓。

## Non-Goals（显式裁剪）

- **不引入任何外部静态词典、多语种外部词频文件或新 Python 第三方依赖**（`requirements.txt` 保持不变）。
- **不更改翻译模型架构、推理参数、引擎适配器提取/回写逻辑，也不重打真机 APK**。
- **不把游戏原文、金标或仓外评测数据提交进仓库**。

## S1 症状三件与必答一问

- **问题定义**：术语发现的 6 字硬上限与纯 DF 硬截断导致长专名截断、残片与高频日常词挤占候选且清洗层过滤不掉，改为零外部词典、含单字词频基线的纯本地 2..`[K1]` 特异性筛选。
- **直译测试锚**：`tests/test_glossary_specificity.py::TestSymptomLocalSpecificity::test_symptom_long_terms_kept_fragments_and_common_words_filtered`（端到端输入含 7..`[K1]` 长专名、常规专名、全篇均匀高频日常词、长专名截断残片与固定重复句的样本：验证长专名完整入围候选、残片与均匀高频日常词被筛出/压低且不硬凑上限；第一天必红，回滚必红；`00.4` 随后端到端贯通 `build -> hint_terms`）。
- **必答一问预答**（「改完后，长专名被截断 / 高频日常词挤占术语表还会不会复现？」）：对频次 ≥ 2、在项目文案内具备凝聚度/边界或分布特异性的 2..`[K1]` 专名**不会**；边界为全作仅出现 1 次的孤词，或与全篇均匀高频日常词完全同形且无标签/称谓/上下文槽位差异的 2 字词，仍由规则层与清洗层兜底。

## Capabilities

### New Capabilities

- `local-term-discovery`：零外部词典、基于单字词频基线与多维本地统计特异性的 2..`[K1]` 术语发现与专名 hint 筛选（下沉 `changes/00-local-term-discovery/specs/local-term-discovery/spec.md`）。
- `glossary-pipeline-eval`：翻译管线缓存身份单一真源联动、离线候选精度/长词评测与策略文档同步（下沉 `changes/01-pipeline-eval-docs/specs/glossary-pipeline-eval/spec.md`）。
