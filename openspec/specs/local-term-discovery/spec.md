# Capability Spec: local-term-discovery

### Requirement: 项目内单字词频基线 [C1]

`glossary.unigram_baseline(rows)` MUST 仅基于输入 `rows` 确定性统计项目内单字频次、文档覆盖率与字符自信息基线，使全篇高频均匀字符与低频专名字符可区分；在空输入或纯空白输入下 MUST 安全返回空基线且不抛错，且单字本身 MUST NOT 作为术语进入 `frequency_candidates` 输出。

#### Scenario: 高频普通单字与稀有专名单字分离

- Given 一组含大量高频通用单字行与少量特定稀有专名字行的项目文案
- When 调用 `glossary.unigram_baseline(rows)`
- Then 高频通用单字的 `char_self_info` 严格低于稀有专名单字，且 `frequency_candidates(rows)` 输出中不包含任意长度等于 1 的条目

#### Scenario: 空输入与纯空白安全退化

- Given 空列表或仅含空白与标点的 `rows`
- When 调用 `glossary.unigram_baseline(rows)` 与 `glossary.frequency_candidates(rows)`
- Then 两者均正常返回空结果，不抛出除零或空序列异常

### Requirement: 扩展至 [K1] 的多语种候选切分与内部连接符 [C2]

`glossary.frequency_candidates(rows)` MUST 支持长度 `2..[K1]` 的候选抽取，在禁止首尾边界为语法助词的前提下允许专名内部包含连接符（如 `の`、`・`、`ー`），并支持拉丁词元短语（总长不超过 `[K1]`）；对超过 `[K1]` 的长串或异常超长行 MUST 有界处理且不产出越界候选。

#### Scenario: 7 至 [K1] 长专名与内部连接符完整保留

- Given 包含超过 6 字的纯汉字复合名、片假名中点长名、含内部 `の` 的地名专名以及拉丁多词专名（各出现至少 2 行且上下文多变）的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 上述长专名均以完整形式进入候选列表，不被截断在 6 字符

#### Scenario: 边界助词与越界长度被拒绝

- Given 包含首尾带助词片段、连续动词功能串及超长连续字符（长度远超 `[K1]`）的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 输出中不含首尾为边界助词的候选，且任意候选长度均在 `2..[K1]` 范围内

### Requirement: 症状直译锚——纯本地特异性筛选替代硬截断 [C3]

`glossary.frequency_candidates(rows)` MUST 基于单字词频基线、内部凝聚度、左右邻接熵、C-value 嵌套独立性与分块突发性进行特异性筛选：在包含长专名、常规专名、全篇均匀高频日常词、长专名截断残片与固定重复整句的端到端样本上，完整长专名与真实专名 MUST 保留在前列，截断残片与全篇均匀高频日常词 MUST 被筛除或显著压低，且候选数由特异性筛选决定（在安全上限 `[K2]` 内，不强制凑满）。左右邻接熵计量口径：CJK/假名通道按候选左右紧邻字符（含标点与行首/行尾哨兵）计熵；拉丁/空格分词通道跳过空白分隔符，按左右相邻词元或标点/行首行尾哨兵计熵。嵌套语义裁决：C-value 统一扣减独立文档频次不足的寄生子串（含内部连接符 `の` 复合专名内无独立出现的子串），不设连接符特例后门。条件边界：全作仅出现 1 次的孤词，或与全篇均匀高频日常词完全同形且无分布/上下文差异的 2 字词不作统计可分保证，仍交规则层与清洗层兜底。

#### Scenario: 长专名保留且残片与均匀高频日常词被筛出

- Given 包含 7..`[K1]` 长专名、常规专名、全篇均匀高频日常词、只寄生于长专名的截断残片及固定重复句的端到端文案样本（正面专名具多样左右语境，旧基线触顶 `[K2]`）
- When 经生产入口 `glossary.frequency_candidates(rows)` 执行发现与筛选
- Then 完整长专名与常规专名进入候选列表，寄生残片与均匀高频日常词被压低/筛出，且总候选数严格小于硬凑上限 `[K2]`

#### Scenario: 小样本与重复执行确定性

- Given 仅含少量文本行（少于 40 行）的短样本，以及相同大样本连续两次调用
- When 调用 `glossary.frequency_candidates(rows)`
- Then 短样本平滑退化不返回误杀空集，且两次调用返回逐元素完全一致的列表

### Requirement: 零外部词典与零外部包依赖不变量 [C4]

`skills/pc2android/scripts/glossary.py` MUST NOT 引入外部静态词频词典文件或第三方词频库（如 `wordfreq`、`jieba`、`janome` 等），仅使用 Python 标准库完成纯项目本地分析。

#### Scenario: 纯标准库导入检查

- Given 生产源码 `skills/pc2android/scripts/glossary.py`
- When 静态检查其依赖导入并运行本地特异性发现
- Then 不存在任何外部词频库导入或外部词典路径读取

### Requirement: hint_terms 长度与复合专名放宽 [C5]

`glossary.is_hint_term(source)` MUST 放行长度 `2..[K1]` 的纯汉字专名、长度 `3..[K1]` 且含内部连接符（`の`/`・`/`ー`）的复合专名以及拉丁专名，并 MUST 继续拒绝单字与 `PROPER_NOUN_STOPLIST` 中的日常通用词。

#### Scenario: 长纯汉字与连接符复合专名进入 hint

- Given 超过 6 字且不超过 `[K1]` 的纯汉字组织名、含 `の` 的地名、长片假名中点人名以及拉丁专名
- When 调用 `glossary.hint_terms(terms)`
- Then 上述专名均被保留在 hint 列表中

#### Scenario: 停用词、单字与越界长串被拒绝

- Given 单字、`PROPER_NOUN_STOPLIST` 日常词及超过 `[K1]` 长度的纯汉字串
- When 调用 `glossary.is_hint_term(source)`
- Then 均返回 `False`

### Requirement: 单一真源常量导出与清洗降级容错 [C6]

`glossary.py` MUST 导出单一真源常量 `MAX_NGRAM`（`[K1]`）、`HINT_MAX_KANJI_LEN`（`[K1]`）、`MAX_CANDIDATES`（`[K2]`）、`CACHE_IDENTITY`（`[K3]`）。
`build()` MUST 在 `meta` 中记录确定性统计摘要，且当 `clean_with_model` 抛出异常时 `build()` MUST 在内部捕获该异常、在 `meta` 标记 `cleaning_failed` 为 `True` 并保留规则层术语表返回。

#### Scenario: 导出常量闭合且 build 返回统计摘要

- Given 合法输入样本与正常返回 JSON 的假模型清洗器
- When 调用 `glossary.build(rows, 'hybrid', ...)`
- Then 导出常量与 D6 一致，`meta` 含 `max_ngram`、`unigram_vocab`、`raw_candidates` 与 `filtered_candidates`，且返回去重后的术语表

#### Scenario: 清洗异常在 build 内部降级并保留规则层

- Given 标签翻译抛错或模型清洗器抛出 `RuntimeError` / 返回未知源词
- When 调用 `glossary.build(...)`
- Then 未知源词被丢弃，标签失败回退原标签；清洗抛错时 `build()` 不崩溃、返回规则层术语且 `meta['cleaning_failed']` 为 `True`
