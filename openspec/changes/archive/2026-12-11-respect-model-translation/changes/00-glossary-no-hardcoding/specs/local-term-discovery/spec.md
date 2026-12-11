# Capability Spec Delta: local-term-discovery

## ADDED Requirements

### Requirement: 禁止硬编码词表、称谓映射与标签改写 [C1]

`glossary.build(rows, ...)` 与 `glossary.py` MUST NOT 内置任何硬编码译名词表（如固定副词/角色/亲族映射）、称谓自动拼接规则（如 `Xさん→X同学`）或说话人标签硬编码改写（如 `normalize_labels` 将 `男子` 改写为 `男生`）。`_rules_glossary` MUST 仅抽取结构化说话人标签 `【…】` 并原样保留 `translate_label` 的模型译文；单标签翻译失败时 MUST 回退为原标签且不中止自举。

#### Scenario: 说话人标签原样尊重模型译文且不注入硬编码称谓或固定词

- Given 包含 `【男子】`、`日高さん`、`若旦那`、`多分` 与常规日文对白的样本，以及将 `【男子】` 译为 `【男子】` 的模型标签回调
- When 调用 `glossary.build(rows, 'rules', ...)` 与 `glossary.build(rows, 'hybrid', ...)`（空清洗返回）
- Then 输出中 `【男子】` 保持为 `【男子】` 不被改写为 `【男生】`，且输出中不存在未经模型产生的 `日高さん`、`若旦那`、`多分`、`父さん` 等硬编码词条

#### Scenario: 单标签翻译失败回退原标签且旧硬编码符号已清除

- Given 抛出 `RuntimeError` 的 `translate_label` 回调与生产源码 `skills/pc2android/scripts/glossary.py`
- When 调用 `glossary.build(['【男子】こんにちは'], 'rules', ...)` 并检查模块导出与源码
- Then 返回 `[('【男子】', '【男子】')]` 不崩溃，且 `glossary` 模块不再定义或导出 `normalize_labels`

## MODIFIED Requirements

### Requirement: hint_terms 纯结构化形态与长度守卫 [C2]

`glossary.is_hint_term(source)` MUST 仅依据结构化字形、连接符与长度守卫判定 hint 资格——放行说话人标签 `【…】`、长度 `2..HINT_MAX_KANJI_LEN` 的纯汉字串、长度 `3..HINT_MAX_KANJI_LEN` 的含片假名串、含内部连接符（`の`/`・`/`ー`）的汉字/片假名复合串以及 TitleCase 拉丁专名；MUST NOT 维护或使用硬编码日语常用词停用表（`PROPER_NOUN_STOPLIST`）或 `さん` 称谓后缀特判；MUST 继续拒绝空串、单字、纯平假名、首尾或连续连接符、全小写拉丁及超长串。

#### Scenario: 无停用词表且按结构化形态放行合法专名与汉字词

- Given 长汉字专名、连接符复合专名、片假名专名、TitleCase 拉丁专名、说话人标签以及此前被 `PROPER_NOUN_STOPLIST` 硬拦的 2 字汉字词
- When 调用 `glossary.is_hint_term(source)` 并检查模块属性
- Then 上述符合结构化形态的条目均返回 `True`，且 `glossary` 不再包含 `PROPER_NOUN_STOPLIST`

#### Scenario: 结构非法与越界片段继续被拒绝

- Given 空串、单字、纯平假名、首尾或连续连接符串、全小写拉丁词及超过 `HINT_MAX_KANJI_LEN` 长度的串
- When 调用 `glossary.is_hint_term(source)`
- Then 全部返回 `False`

### Requirement: 单一真源缓存身份升级与清洗降级容错 [C3]

`glossary.CACHE_IDENTITY` MUST 升级为 `[K1]` 以隔离旧管线缓存，同时继续导出 `MAX_NGRAM`、`HINT_MAX_KANJI_LEN`、`MAX_CANDIDATES` 与 `TOP_K`；当 `clean_with_model` 抛出异常时 `glossary.build()` MUST 在内部捕获异常、标记 `meta['cleaning_failed']` 为 `True` 并保留模型翻译的说话人标签层与发现统计摘要返回，同时 MUST 丢弃清洗输出中不在候选集内的未知 `source`。

#### Scenario: 导出新版缓存身份且清洗抛错时保留模型标签层

- Given 包含说话人标签与可发现候选的样本以及抛出 `RuntimeError` 的模型清洗回调
- When 读取 `glossary.CACHE_IDENTITY` 并调用 `glossary.build(rows, 'hybrid', ...)`
- Then `CACHE_IDENTITY` 等于新版契约常量 `[K1]`，清洗异常不崩溃且 `meta['cleaning_failed']` 为 `True`，返回结果保留模型译出的说话人标签且无硬编码词条

#### Scenario: 清洗返回的未知源词被丢弃且异常后重跑一致

- Given 返回候选集外 `source` 的模型清洗回调
- When 连续两次调用 `glossary.build(rows, 'hybrid', ...)`
- Then 未知 `source` 不进入结果，两次返回逐元素一致
