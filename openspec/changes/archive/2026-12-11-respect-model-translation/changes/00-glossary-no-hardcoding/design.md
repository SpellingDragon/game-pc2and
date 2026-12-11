# Design: 00-glossary-no-hardcoding

## 设计分段

本域修改全部收敛在 `skills/pc2android/scripts/glossary.py` 及三份 glossary 单测文件，全部函数均为零磁盘写、零全局可变态的确定性纯内存实现：

### 1. 清除 `_rules_glossary` 硬编码映射与 `normalize_labels`（叶 `00.1`）

- 删除 `normalize_labels` 函数及其 `__all__` 导出（核查全仓无外部调用点），消除全角数字改写与 `男子→男生` / `女子→女生` / `男性教師→男教师` 等 6 项硬编码标签替换。
- 删除 `_NAME` 正则、`_names(rows)` 抽取函数，以及 `_rules_glossary` 中的 `family` 亲族表、`roles` 角色集、`Xさん→X同学` 自动拼接与 12 词固定映射表（`若旦那→小少爷`、`多分→大概` 等）。
- `_rules_glossary(rows, translate_label)` 收敛为纯粹的结构化说话人标签通道：仅通过 `_labels(rows)` 提取至多 24 个去重 `【…】` 标签，逐条调用模型回调 `translate_label(label)`；成功则原样保留模型输出（去除外层非空兜底外的任何改写），回调异常时回退为原标签 `label`，确保单标签失败不中止自举。同步更新 `glossary.py` 顶部模块 docstring，移除对 `names with さん and a small fixed list` 的过时描述。

### 2. 清除 `PROPER_NOUN_STOPLIST` 与 `さん` 称谓特判（叶 `00.2`）

- 删除模块级常量 `PROPER_NOUN_STOPLIST`（30 个硬编码日语常用词）。
- `is_hint_term(source)` 移除 `source in PROPER_NOUN_STOPLIST` 与 `source.endswith('さん')` 两条硬编码分支，收敛为纯结构化形态守卫：
  1. 空串返回 `False`；
  2. 以 `【` 开头且以 `】` 结尾且长度 `>= 3` 的说话人标签返回 `True`；
  3. 长度不在 `2..HINT_MAX_KANJI_LEN` 返回 `False`；
  4. 首尾为连接符（`の`/`・`/`ー`）或含连续连接符返回 `False`；
  5. 满足四类专名形态之一返回 `True`：纯汉字（`2..HINT_MAX_KANJI_LEN`）、含片假名且长度 `>= 3`、TitleCase 拉丁且长度 `>= 3`、含内部连接符且含汉字/片假名且长度 `>= 3`；纯平假名或全小写拉丁返回 `False`。
- 日常高频普通词的筛选继续完全由上游纯本地统计特异性发现（`frequency_candidates`）与模型清洗（`clean_with_model`）承担，不再用静态词表硬拦合法专名或显式术语。

### 3. 升级缓存身份 `[K1]` 与保持容错降级（叶 `00.3`）

- 将 `glossary.CACHE_IDENTITY` 升级为 `[K1]`（唯一定义见顶层 `design.md` D6），
  使所有消费该常量的上游流水线入口自动与旧 `glossary=hybrid-v2` 缓存隔离。
- 保留 `build()` 内部捕获 `clean_with_model` 异常的容错契约：清洗抛错时记 `meta['cleaning_failed']` 为 `True`、`kept` 为 `0`，并保留模型已译出的说话人标签层与 `meta` 统计字段（`max_ngram`、`unigram_vocab`、`raw_candidates`、`filtered_candidates`），同时继续丢弃清洗返回中不在候选集内的未知 `source`。
- 同步对齐 `tests/test_glossary_strategy.py` 与 `tests/test_glossary_specificity.py` 中引用旧硬编码规则（`ハルカさん`、`日高さん`、`PROPER_NOUN_STOPLIST`、`glossary=hybrid-v2`）的既有断言。

## 生命周期与三态不变量

- `post_disk`：零磁盘读写。
- `post_memory`：无模块级可变缓存，回调异常在函数内隔离捕获，调用栈外零残留。
- `post_retry`：相同输入与回调下重跑确定性一致。
