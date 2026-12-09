# Capability Spec: glossary-pipeline-eval

### Requirement: 翻译缓存身份单一真源与旧版隔离 [C7]

`skills/pc2android/scripts/pc2android.py` 中 `prepare_hymt3_catalog` 与 `run_hymt3_translation` MUST 统一引用 `glossary_lib.CACHE_IDENTITY`（`[K3]`）作为术语管线缓存身份。
两处构造代码 MUST NOT 保留旧硬编码身份字面量，从而与旧 6-gram 管线产出的缓存路径隔离且不覆盖旧缓存文件。

#### Scenario: 两处入口共用单一真源缓存身份

- Given 相同源文本与模型/语言配置分别传入 `prepare_hymt3_catalog` 与 `run_hymt3_translation`
- When 计算翻译缓存身份键
- Then 两者计算出的缓存路径与内容键完全一致，且与使用旧 `'glossary=hybrid'` 字符串计算出的键严格不同

#### Scenario: 源码无遗留硬编码旧缓存身份

- Given 生产源码 `skills/pc2android/scripts/pc2android.py`
- When 检查缓存身份构造代码
- Then 不存在裸字面量 `'glossary=hybrid'`，且当 `glossary_lib.CACHE_IDENTITY` 变更时两处键同步变化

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

### Requirement: 策略与流程文档同步且零外部依赖声明 [C9]

`docs/glossary-strategy.md` 与 `docs/translation-pipeline.md` MUST 同步记录单字词频基线、纯项目本地特异性筛选、升级后的缓存身份以及仓外两套评测集的前后聚合对比，且 MUST NOT 引入外部词典依赖声明或泄露任何游戏原词/金标词条。

#### Scenario: 文档涵盖纯本地特异性与仓外聚合对比

- Given 更新后的 `docs/glossary-strategy.md` 与 `docs/translation-pipeline.md`
- When 检查文档契约覆盖
- Then 文档包含单字词频基线、特异性筛选说明、仓外两套集聚合对比数字以及同步后的缓存身份说明

#### Scenario: 文档不引入外部词典依赖

- Given 更新后的策略文档与 `requirements.txt`
- When 检查外部词典/词频库引用
- Then `requirements.txt` 不含外部词频包，文档明确说明零外部词典边界
