# Capability Spec: glossary-pipeline-eval

### Requirement: 翻译缓存身份与管线版本双维隔离

`skills/pc2android/scripts/pc2android.py` 中 `HYMT3_PIPELINE_VERSION` MUST 升级为 `hy-mt3-single-v4`，`prepare_hymt3_catalog` 与 `run_hymt3_translation` MUST 共同引用 `glossary_lib.CACHE_IDENTITY`（`glossary=hybrid-v5`）与 `HYMT3_PIPELINE_VERSION`（`hy-mt3-single-v4`）派生缓存路径与内容键，与旧版 `glossary=hybrid` / `glossary=hybrid-v2` / `glossary=hybrid-v3` / `glossary=hybrid-v4` / `hy-mt3-single-v2` / `hy-mt3-single-v3` 缓存路径严格隔离且 MUST NOT 修改旧缓存文件字节。

#### Scenario: 两处入口生成一致新版缓存路径并与旧缓存隔离

- Given 相同源文本、模型与语言配置以及预先写入的旧版缓存文件
- When 分别经 `prepare_hymt3_catalog` 与 `run_hymt3_translation` 执行翻译
- Then 两处入口生成完全一致的 `content_key` 与以 `hy-mt3-single-v4` 为前缀的缓存路径，`report['pipeline']` 等于 `hy-mt3-single-v4`，且旧版缓存文件字节哈希零变化

#### Scenario: 源码无遗留硬编码旧缓存身份

- Given 生产源码 `skills/pc2android/scripts/pc2android.py`
- When 检查缓存身份构造代码
- Then 不存在裸字面量 `'glossary=hybrid'` 或 `'glossary=hybrid-v2'`，且当 `glossary_lib.CACHE_IDENTITY` 变更时两处键同步变化

### Requirement: 离线评测输出候选精度与长词统计 [C8]

`skills/pc2android/scripts/glossary_eval.py` 的 `score(...)` MUST 输出 `candidate_precision`、`long_candidates` 与 `long_candidate_ratio`，在空金标或空候选下 MUST 安全返回 `0.0` 不除零；当指定不存在的 `--table` 路径时 MUST 具名失败而不静默输出全零结果。

#### Scenario: 评测结果包含精度与长词统计

- Given 含常规专名与长度大于 6 的长专名及对应金标的样本
- When 调用 `glossary_eval.score(rows, gold, None, 'hybrid', None)`
- Then 返回字典包含数值正确的 `candidate_precision`、`long_candidates` 与 `long_candidate_ratio`，同时保留既有键

#### Scenario: 空金标零除零与缺失输入表具名失败

- Given 空金标字典，或指向不存在路径的 table 参数
- When 分别调用 `score(...)` 与读取不存在表文件
- Then 空金标返回 `candidate_precision == 0.0` 不抛错；不存在表文件抛出 `FileNotFoundError`

### Requirement: 开发规则与策略流程文档同步

`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md` MUST 明确记载「保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf`、禁止硬编码词表/称谓映射/停用词表/源语言专属语法规则/语义正则与后置强制改写、尊重模型输出、流式原子落盘及新版缓存身份 `glossary=hybrid-v5` / 管线版本 `hy-mt3-single-v4`」原则，并同步保留单字词频基线、纯项目本地特异性筛选（含纯数学重复退化过滤、单邻锁死/自延展截断片过滤与清洗目标语主书写系统正交性护栏）、按需换行提示注入、仓外两套金标评测集的前后聚合对比及 `v4` 消融与高置信 SBS 盲评聚合实证；MUST NOT 继续将后置 `enforce`、`PROPER_NOUN_STOPLIST` 或 `…さん` 规则映射描述为现行生产行为，且 MUST NOT 引入外部词典依赖声明或泄露任何游戏原词/金标词条。

#### Scenario: 规则与策略文档同步到位且清除过期硬编码声明

- Given 更新后的 `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md`
- When 检查原则条款、新版身份与现行生产行为描述
- Then 五份文档均同步尊重模型输出与禁止硬编码原则，README 与流程文档记载流式落盘说明，策略与流程文档同步 `glossary=hybrid-v5`/`hy-mt3-single-v4` 及单字词频基线与仓外聚合对比，且不再声称现行管线使用 `PROPER_NOUN_STOPLIST` 或后置 `enforce` 改写译文

#### Scenario: 文档不引入外部词典依赖

- Given 更新后的策略文档与 `requirements.txt`
- When 检查外部词典/词频库引用
- Then `requirements.txt` 不含外部词频包，文档明确说明零外部词典边界
