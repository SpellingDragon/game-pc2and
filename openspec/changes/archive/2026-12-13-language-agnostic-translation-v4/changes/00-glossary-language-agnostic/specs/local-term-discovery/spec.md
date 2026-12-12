# Capability Spec Delta: local-term-discovery

## MODIFIED Requirements

### Requirement: 扩展至 MAX_NGRAM 的全多语种候选切分与语料自适应边缘抑制

`glossary.frequency_candidates(rows)` MUST 支持长度 `2..MAX_NGRAM` 的源语言无关候选抽取：无空白连续书写系统（`CONTINUOUS_SCRIPTS`）按字符切分并允许内部通用连接符，空白分词书写系统按 1–4 词元短语切分（总长不超过 `MAX_NGRAM`）；MUST 在候选准入阶段执行纯数学重复退化过滤（`_is_degenerate_repetition`）剔除单字连复与高占比叠字拟声/叹词串；MUST NOT 内置任何特定源语言的语法助词表、动词功能串表、拟声词表或停用词表，而在大语料（`>= BLOCK_MIN_ROWS`）上通过单字/词元跨块均匀度与文档覆盖率自动识别并抑制高频均匀边缘功能单位；对超过 `MAX_NGRAM` 的长串或异常超长行 MUST 有界处理且不产出越界候选。

#### Scenario: 多语种长专名保留且重复退化与高频均匀边缘被拒绝

- Given 包含 7..`MAX_NGRAM` 长专名、拉丁/西里尔/韩文专名、单字连复与高占比叠字拟声串及大语料高频均匀边缘功能单位的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 合法多语种专名进入候选集，单字连复与高占比叠字串、首尾连接符与高频均匀边缘功能单位被筛除

### Requirement: 纯本地特异性筛选与前置单邻锁死截断片过滤

`glossary.frequency_candidates(rows)` MUST 在寄生扣减前执行边界独立性检查（左右邻接熵与纯统计 `_is_boundary_locked_fragment`：`SAME_SCRIPT_LOCK_RATIO=0.90` 与 `SELF_EXTEND_RATIO=0.50`），剔除单邻锁死截断残片、自延展延音碎片与固定重复整句，再执行 C-value 嵌套扣减与分块突发性打分。

#### Scenario: 单邻锁死与自延展截断片在寄生扣减前被筛除

- Given 包含完整专名、同书写系统高频单邻锁死截断片及边缘字符高频自延展碎片的样本
- When 调用 `glossary.frequency_candidates(rows)`
- Then 完整专名保留，单邻锁死与自延展碎片被剔除且不污染完整词或吞噬独立短词

### Requirement: hint_terms 源语言无关纯结构化形态与长度守卫

`glossary.is_hint_term(source)` MUST 仅依据通用 Unicode 结构化形态与长度守卫判定 hint 资格（放行说话人标签 `【…】` 与合法多语种结构词，有大小写区分文字要求长度 `>= 3` 且含大写字母），MUST NOT 维护任何特定源语言停用词表或称谓后缀特判。

#### Scenario: 多语种合法词条放行且非法形态被拒绝

- Given 合法多语种专名、说话人标签与非法形态串（空串、单字、首尾/连续标点、全小写拉丁/西里尔、超长串）
- When 调用 `glossary.is_hint_term(source)`
- Then 合法条目返回 `True`，非法形态返回 `False`

### Requirement: 单一真源缓存身份升级与清洗目标语脚本正交性护栏

`glossary.CACHE_IDENTITY` MUST 升级为 `[K1]`，同时导出 `SAME_SCRIPT_LOCK_RATIO` 与 `SELF_EXTEND_RATIO`；`clean_with_model` 返回结果 MUST 经过 `_is_valid_cleaned_target` 校验，丢弃未知 `source`、含非目标语脚本残留译名以及源词含非目标语脚本但译名缺少目标语主书写系统（`TARGET_PRIMARY_SCRIPTS`）的罗马音音译条目；清洗抛错时 `glossary.build()` MUST 内部捕获并保留模型标签层。

#### Scenario: 罗马音音译与非目标语残留译名被清洗正交性护栏拦下

- Given `clean_with_model` 返回含合法中文译名、纯拉丁罗马音拟声音译、非目标语脚本残留与未知源词的 JSON
- When 经 `glossary.clean_with_model` 与 `glossary.build` 处理
- Then 仅保留合法目标语译名，罗马音音译、残留译名与未知源词均被丢弃
