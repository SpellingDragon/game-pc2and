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

### Requirement: 扩展至 [K1] 的全多语种候选切分与语料自适应边缘抑制 [C2]

`glossary.frequency_candidates(rows)` MUST 支持长度 `2..[K1]` 的源语言无关候选抽取：无空白连续书写系统（`CONTINUOUS_SCRIPTS`）按字符切分并允许内部通用连接符，空白分词书写系统按 1–4 词元短语切分（总长不超过 `[K1]`）；MUST 在候选准入阶段执行纯数学重复退化过滤（`_is_degenerate_repetition`）剔除单字连复与高占比叠字拟声/叹词串；MUST NOT 内置任何特定源语言的语法助词表、动词功能串表、拟声词表或停用词表，而在大语料（`>= BLOCK_MIN_ROWS`）上通过单字/词元跨块均匀度与文档覆盖率自动识别并抑制高频均匀边缘功能单位；对超过 `[K1]` 的长串或异常超长行 MUST 有界处理且不产出越界候选。

#### Scenario: 7 至 [K1] 长专名与多语种专名完整保留

- Given 包含超过 6 字的复合专名、含内部连接符长名以及拉丁/西里尔/韩文等多语种专名（各出现至少 2 行且上下文多变）的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 上述长专名与多语种专名均以完整形式进入候选列表，不被截断在 6 字符

#### Scenario: 通用连接符边界、高频均匀边缘与越界长度被拒绝

- Given 包含首尾连接符/标点、大语料高频均匀功能词边缘及超长连续字符（长度远超 `[K1]`）的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 输出中不含首尾通用连接符与大语料高频均匀边缘功能单位，且任意候选长度均在 `2..[K1]` 范围内

### Requirement: 症状直译锚——纯本地特异性筛选替代硬截断 [C3]

`glossary.frequency_candidates(rows)` MUST 基于单字词频基线、内部凝聚度、左右邻接熵、纯统计单邻锁死/自延展边界检查（`_is_boundary_locked_fragment`：`SAME_SCRIPT_LOCK_RATIO=0.90` 与 `SELF_EXTEND_RATIO=0.50`，前置到寄生扣减之前执行）、C-value 嵌套独立性与分块突发性进行特异性筛选：在包含长专名、常规专名、全篇均匀高频日常词、长专名截断残片与固定重复整句的端到端样本上，完整长专名与真实专名 MUST 保留在前列，截断残片与全篇均匀高频日常词 MUST 被筛除或显著压低，且候选数由特异性筛选决定（在安全上限 `[K2]` 内，不强制凑满）。左右邻接熵计量口径：连续书写通道按候选左右紧邻字符（含标点与行首/行尾哨兵）计熵；空白分词通道跳过空白分隔符，按左右相邻词元或标点/行首行尾哨兵计熵。嵌套语义裁决：C-value 统一扣减独立文档频次不足的寄生子串，不设连接符特例后门。条件边界：全作仅出现 1 次的孤词，或与全篇均匀高频日常词完全同形且无分布/上下文差异的 2 字词不作统计可分保证，仍交规则层与清洗层兜底。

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

### Requirement: 禁止硬编码词表、称谓映射与标签改写

`glossary.build(rows, ...)` 与 `glossary.py` MUST NOT 内置任何硬编码译名词表（如固定副词/角色/亲族映射）、称谓自动拼接规则（如 `Xさん→X同学`）或说话人标签硬编码改写（如 `normalize_labels` 将 `男子` 改写为 `男生`）。`_rules_glossary` MUST 仅抽取结构化说话人标签 `【…】` 并原样保留 `translate_label` 的模型译文；单标签翻译失败时 MUST 回退为原标签且不中止自举。

#### Scenario: 说话人标签原样尊重模型译文且不注入硬编码称谓或固定词

- Given 包含 `【男子】`、`日高さん`、`若旦那`、`多分` 与常规日文对白的样本，以及将 `【男子】` 译为 `【男子】` 的模型标签回调
- When 调用 `glossary.build(rows, 'rules', ...)` 与 `glossary.build(rows, 'hybrid', ...)`（空清洗返回）
- Then 输出中 `【男子】` 保持为 `【男子】` 不被改写为 `【男生】`，且输出中不存在未经模型产生的 `日高さん`、`若旦那`、`多分`、`父さん` 等硬编码词条

#### Scenario: 单标签翻译失败回退原标签且旧硬编码符号已清除

- Given 抛出 `RuntimeError` 的 `translate_label` 回调与生产源码 `skills/pc2android/scripts/glossary.py`
- When 调用 `glossary.build(['【男子】こんにちは'], 'rules', ...)` 并检查模块导出与源码
- Then 返回 `[('【男子】', '【男子】')]` 不崩溃，且 `glossary` 模块不再定义或导出 `normalize_labels`

### Requirement: hint_terms 源语言无关纯结构化形态与长度守卫

`glossary.is_hint_term(source)` MUST 仅依据通用 Unicode 结构化形态与长度守卫判定 hint 资格——放行说话人标签 `【…】` 与长度 `2..HINT_MAX_KANJI_LEN`、首尾非标点/空白/控制符（且首字符非 `Lm`）、无连续标点/空白、含实质字母的合法词条（有大小写的字母书写系统如拉丁/西里尔/希腊要求长度 `>= 3` 且含大写字母）；MUST NOT 维护或使用任何特定源语言的停用词表（`PROPER_NOUN_STOPLIST`）、平假名/助词排除特判或称谓后缀特判；MUST 继续拒绝空串、单字、首尾或连续标点/连接符、全小写有大小写字母词及超长串。

#### Scenario: 无停用词表且按通用结构化形态放行多语种合法词条

- Given 长汉字专名、连接符复合专名、片假名/韩文/西里尔专名、TitleCase 拉丁专名、说话人标签以及此前被 `PROPER_NOUN_STOPLIST` 硬拦的 2 字汉字词
- When 调用 `glossary.is_hint_term(source)` 并检查模块属性
- Then 上述符合结构化形态的条目均返回 `True`，且 `glossary` 不再包含 `PROPER_NOUN_STOPLIST` 或特定源语言词表

#### Scenario: 结构非法与越界片段继续被拒绝

- Given 空串、单字、首尾或连续标点/连接符串、全小写拉丁/西里尔词及超过 `HINT_MAX_KANJI_LEN` 长度的串
- When 调用 `glossary.is_hint_term(source)`
- Then 全部返回 `False`

### Requirement: 单一真源缓存身份升级与清洗降级容错

`glossary.CACHE_IDENTITY` MUST 升级为 `glossary=hybrid-v5` 以隔离旧管线缓存，同时继续导出 `MAX_NGRAM`、`HINT_MAX_KANJI_LEN`、`MAX_CANDIDATES`、`TOP_K`、`SAME_SCRIPT_LOCK_RATIO` 与 `SELF_EXTEND_RATIO`；`build()` MUST 在 `meta` 中记录确定性统计摘要（`max_ngram`、`unigram_vocab`、`raw_candidates`、`filtered_candidates`），且当 `clean_with_model` 抛出异常时 `glossary.build()` MUST 在内部捕获异常、标记 `meta['cleaning_failed']` 为 `True` 并保留模型翻译的说话人标签层与发现统计摘要返回，同时 MUST 丢弃清洗输出中不在候选集内的未知 `source` 以及未通过目标语主书写系统正交性护栏（`_is_valid_cleaned_target`，拒绝含非目标语脚本残留或对含非目标语脚本原词输出无目标语主脚本的罗马音译名）的条目。

#### Scenario: 导出新版缓存身份且清洗抛错时保留模型标签层

- Given 包含说话人标签与可发现候选的样本以及抛出 `RuntimeError` 的模型清洗回调
- When 读取 `glossary.CACHE_IDENTITY` 并调用 `glossary.build(rows, 'hybrid', ...)`
- Then `CACHE_IDENTITY` 等于 `glossary=hybrid-v5`，`meta` 包含确定性统计摘要，清洗异常不崩溃且 `meta['cleaning_failed']` 为 `True`，返回结果保留模型译出的说话人标签且无硬编码词条

#### Scenario: 清洗返回的未知源词被丢弃且异常后重跑一致

- Given 返回候选集外 `source` 的模型清洗回调
- When 连续两次调用 `glossary.build(rows, 'hybrid', ...)`
- Then 未知 `source` 不进入结果，两次返回逐元素一致

### Requirement: 术语请求按剧情时间顺序附带出现上下文

术语自举阶段的译名请求（说话人标签翻译 `hymt3_label_prompt`、候选批量清洗 `clean_with_model`）MUST 为术语附带其在 `rows` 中最先出现的至多 `CONTEXT_LIMIT`（3）行上下文，编号顺序等于行序（剧情时间顺序）；上下文由 `glossary.term_contexts` 以字符窗口（`CONTEXT_WINDOW=30`）纯本地确定性截取并经 `glossary.context_lines` 格式化，MUST NOT 引入任何源语言词表；提示 MUST 声明上下文只读、不翻译不输出；批量清洗在传入非空 `rows` 时 MUST 将每批条数收窄至 `CONTEXT_CLEAN_CHUNK`（10）并在 JSON schema 设 `maxItems` 且按 `source` 去重；缺少上下文来源（空 `rows` 或空 `contexts`）时 MUST 退回无上下文的原行为；主批翻译的 `# 术语参考` 块保持紧凑 `source → target` 对照，不附加上下文片段。

#### Scenario: 自举请求按行序附上下文且分块去重受控

- Given 同一术语在 `rows` 中按先后顺序出现多行且候选清洗收到重复 `source` 项
- When 构造标签提示 `hymt3_label_prompt` 与批量清洗请求 `clean_with_model(..., rows=rows)`
- Then 编号行先后顺序等于行序，有 `rows` 时按 `CONTEXT_CLEAN_CHUNK` 分块且 schema 设 `maxItems` 并按 `source` 去重，未提供上下文时不出现编号行
