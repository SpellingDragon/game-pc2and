# Capability Spec: translation-defaults

### Requirement: 默认即推荐行为 [C5]

`--localization-source` 默认 MUST 为 `auto`：识别到对照表则用其译文打包，否则不翻译且 MUST NOT 下载模型或启动翻译服务；`none` MUST 表示有对照表也不翻。

#### Scenario: 不指定任何选项

- Given 一个含对照表的 fixture 与一个不含对照表的 fixture
- When 以默认参数解析
- Then 两者 localization_source 均为 auto；前者进入对照表路线，后者不触发任何下载或翻译调用

### Requirement: dry-run 不翻不下载 [C6]

`args.dry_run` 为真时流水线 MUST NOT 调用模型下载、服务启动或翻译请求；只报告将翻译条数或将使用的对照表。

#### Scenario: dry-run 下开启翻译

- Given args.dry_run=True 且 localization_source=hymt3
- When 流水线执行
- Then 下载器与翻译器零调用，输出含“将翻译”报告行

### Requirement: 开启翻译全自动 [C7]

`localization_source=hymt3` 且无配置文件时，模型、服务、并发、目标语言 MUST 全部取自动默认并产出译文（假翻译器与假时钟下验证），MUST NOT 向用户追问任何参数。

#### Scenario: 开启翻译且无配置文件

- Given 临时 HOME 无 config.json 且 localization_source=hymt3
- When 执行翻译计划
- Then 目标语言为 zh-Hans、workers 来自 autotune_workers、模型路径来自 ensure_model_chain，且产出译文映射非空

### Requirement: 配置优先级 [C8]

`resolve_settings` MUST 按 旗标显式值 > 配置文件 > 自动默认 合并；配置文件损坏 MUST 回退为空设置并记录修复。

#### Scenario: 旗标覆盖配置

- Given 配置 hymt3.workers=8 且旗标 --hymt3-workers 4
- When resolve_settings
- Then workers=4

#### Scenario: 配置文件损坏

- Given config.json 非法 JSON
- When load_settings
- Then 返回空设置且修复记录含“config.json”

### Requirement: 模型下载链 [C9]

`ensure_model_chain` MUST 缓存命中（大小校验通过）即返回，否则按 ModelScope → HuggingFace 顺序尝试，每源校验大小，失败换下一源并记录；全部失败 MUST 抛 `ModelDownloadError` 且消息含可操作提示；空间不足 MUST 具名错误。

#### Scenario: 首源失败次源成功

- Given 注入的下载器对首源抛错、次源成功
- When ensure_model_chain
- Then 返回次源产物且修复记录含首源失败原因

#### Scenario: 全部源失败

- Given 注入的下载器对所有源抛错
- When ensure_model_chain
- Then 抛 ModelDownloadError，消息含 model_url

#### Scenario: 大小不符拒绝

- Given 下载产物大小 ≠ HYMT3_MODEL_SIZE
- When ensure_model_chain
- Then 该源视为失败并换源

### Requirement: 自动评估确定性 [C10]

`autotune_workers` MUST 以行/秒取优、平局取小、超预算停止、probe 异常回基线；结论 MUST NOT 依赖真实耗时（测试以假 probe 与假时钟验证）。

#### Scenario: 高吞吐胜出

- Given probe 返回 w=8→10 行/秒、w=4→6 行/秒
- When autotune_workers
- Then 返回 8

#### Scenario: 平局取小

- Given probe 对 8 与 4 返回相同吞吐
- When autotune_workers
- Then 返回 4

#### Scenario: probe 异常回基线

- Given probe 抛异常
- When autotune_workers
- Then 返回基线且修复记录含 "auto-tune"

### Requirement: 目标语言与格式/泄露/目标语脚本护栏

`--target-language` 默认 MUST 为 `zh-Hans`；提示词 MUST 使用目标语言且 MUST NOT 预设特定源语言（如硬编码“日文/假名”）；格式/标记/占位符/换行完整性校验、`think_leak.detect` 模型自评泄露校验、`hymt3_output_sane` 提示语泄露校验以及基于目标语允许书写系统的非目标语脚本未译残留校验（`foreign_script`，由 `localization_table.has_foreign_script` 单点定义：`zh-Hans` 允许 CJK+LATIN、`en` 允许 LATIN；置信度层同步以 `foreign_script`/`unchanged`/`no_target_script` 按目标语脚本判定）MUST 在全部已知目标语言下生效；未开放到 CLI 的目标语言（如 `en`）在报告中标记 `experimental`。

#### Scenario: 提示词带目标语言且源语言无关

- Given language=en 或 language=zh-Hans
- When 生成全部翻译与重试提示词
- Then 文本含目标语言名、不含无关目标语言名且不含“日文游戏/日文原文/日文假名”等源语言硬编码

#### Scenario: 格式损坏、自评泄露、提示语泄露与目标语脚本残留全语言生效

- Given 缺失占位符/换行不一致/模型自评泄露/提示语泄露样例与含非目标语脚本残留样例（如 `zh-Hans` 下含假名/谚文/西里尔/泰文，`en` 下含日/中/韩/西里尔）
- When 分别在 `zh-Hans` 与 `en` 下调用 `hymt3_acceptable` 与 `hymt3_translation_confidence`
- Then 损坏与非目标语脚本残留输出均被拦下，合法目标语译文（含 `zh-Hans` 中合理拉丁借词与间隔号 `・`、`en` 中纯拉丁译文）放行

### Requirement: 尊重模型输出与零后置改写（直译症状锚）

本地模型翻译默认模型 MUST 保持 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变。经生产入口 `prepare_hymt3_catalog` 或 `run_hymt3_translation`（串联真实 `glossary.build`）执行术语自举与翻译时，代码 MUST NOT 对模型合法译文执行任何后置强制替换或标签词硬编码改写；源码 `skills/pc2android/scripts/pc2android.py` MUST NOT 保留 `enforce_hymt3_glossary`、`normalize_hymt3_labels` 或硬编码称谓/`若旦那`置信度特判。

#### Scenario: 端到端串联真实术语自举并原样尊重模型译文

- Given 包含 `【男子】`、`日高さん`、`若旦那` 及普通日文对白的输入行，且模型分别输出 `【男子】`、`日高先生`、`少东家` 等合法中文译文
- When 不 mock `glossary.build`，经生产入口 `prepare_hymt3_catalog` 与 `run_hymt3_translation` 完成翻译
- Then 最终译文原样保留 `【男子】`、`日高先生`、`少东家` 而不被篡改为 `【男生】`、`日高同学`、`小少爷`，且术语自举未注入未经模型产出的硬编码词条

#### Scenario: 后置改写符号已彻底移除且默认模型未变

- Given 生产模块 `pc2android` 与 `hymt3_settings`
- When 检查默认模型常量与模块符号
- Then 两者默认模型均为 `Hy-MT3-1.8B-Q4_K_M.gguf`，且 `pc2android` 不再定义 `enforce_hymt3_glossary` 或 `normalize_hymt3_labels`

### Requirement: 移除语义与语气启发式正则

`hymt3_acceptable` 与 `hymt3_translation_confidence` MUST NOT 使用日语否定词、义务句、反义词或语气敏感词正则（如 `HYMT3_NEGATIVE_*`、`HYMT3_OBLIGATION_*`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive`）否决合法模型译文或注入否定补充提示；源码 MUST NOT 保留上述符号。

#### Scenario: 含否定、义务或意译表达的合法中文译文直接通过

- Given 原文含日语否定、义务或「隠/見えない」表达、但模型给出自然意译中文（不含固定否定字面词）的样例
- When 调用 `hymt3_acceptable` 与 `hymt3_translation_confidence`
- Then 译文直接被判定为有效且不被打上 `negative_or_obligation` 或 `tone_sensitive` 风险标记，且源码不存在 `HYMT3_NEGATIVE_SOURCE`、`HYMT3_OBLIGATION_SOURCE` 或 `hymt3_tone_sensitive`

### Requirement: 翻译批次有界流式原子落盘与实时进度

`prepare_hymt3_catalog` MUST 以有界在途批次窗口流式执行翻译并在首批完成后立即经 `write_json_atomic` 原子写入缓存文件且打印实时进度，后续每累计完成 `HYMT3_CACHE_FLUSH_ITEMS` 条再次原子落盘与打印进度（尾批补刷）；收割同轮已完成批次时 MUST 先合入全部无异常批次，且异常或中断退出前只要存在未落盘已完成条目 MUST 执行保护性原子刷盘；MUST NOT 等待全部批次结束才首次写盘。中途异常中断后，缓存文件 MUST 保持合法 JSON 且包含已落盘批次，重跑时 MUST 仅请求未落盘的剩余条目。

#### Scenario: 首批完成后在后续批次未结束前即原子写盘并输出进度

- Given 跨越至少两个批次的待翻译条目，且第二批次被测试同步事件阻塞直至观察到磁盘缓存
- When 调用 `prepare_hymt3_catalog` 并发执行翻译
- Then 第一批次完成后缓存文件立即落盘并包含首批全部译文，同时标准输出已出现实时进度行，第二批次随后解除阻塞并完成全量落盘

#### Scenario: 中途中断后缓存完整且重跑跳过已落盘批次

- Given 第一批次完成并原子落盘后，后续批次触发中断异常
- When 以同一缓存路径重新调用 `prepare_hymt3_catalog`
- Then 磁盘缓存保持合法 JSON 含首批译文，重跑时仅发送剩余未译批次请求且最终产出全量正确译文

### Requirement: 失败译文负例重试、按引擎换行保护与缓存零毒化

本地模型换行校验 MUST 跟随引擎适配器语义（由 `localization_adapters.requires_exact_newlines` 唯一声明）：仅按行回写校验行数的引擎（如 `rpgm`）要求 `target.count('\n') == source.count('\n')` 并在主批提示词锁定等量换行；单串折行或单行引擎（如 `willplus`/`krkr`/`rgss3`/`qlie`/CrySirror 运行时覆盖表）采用上限校验 `target.count('\n') <= source.count('\n')`（单行原文仍严格禁止变为多行，多行原文允许跨语序自然少换行但禁止凭空新增超出原文数量的换行）；`hymt3_structured_prompt` 仅在当前批次实际含 `\n` 时按需注入第 5 条换行约束，避免在纯单行批次引入多余多行格式规则。对源文固有的首尾换行外框 MUST 剥离保护后还原，避免输出清理误删尾随换行；单句重试与负例修复 MUST 仅注入当前句命中的相关术语（上限 40 条），不得向单句塞入全量无关术语；批处理整批异常且批长大于 1 时 MUST 先折半重试再退单条。任一条目未通过 `hymt3_validation_issues` 校验时，MUST 将失败译文及具体失败原因（含完整非目标语脚本未译残留词段）作为负例传入后续重试（明确标示为不可采用负例并放松重试采样，绝不称其为参考译文；`exact_newlines` 引擎多行换行失败时以不冲突分隔符占位符经官方 Delimiters 路径保护并还原，且首尾游离占位符不得伪造换行数；持续非目标语脚本未译残留时由同一本地模型在源语言无关的原文语境下自译残留词段，首轮复读原词时回退无语境官方词译，再经官方术语模板软引导重翻整句，零硬编码词表、零特定源语言规则干涉与零后置改写；遇提示语/自评泄露则切无负例洁净重翻逃逸）；主轮结束后对有界数量的剩余未解决条目 MUST 携跨轮累积负例（跳过多余无负例批翻）执行最多 `HYMT3_MAX_RECOVERY_PASSES`（2）轮尾轮回炉。最终仍未通过校验的条目（`unresolved`）MUST NOT 写入持久化缓存 JSON；真实模型路线加载既有缓存时 MUST 经 `hymt3_validation_issues` 按当前引擎换行语义与目标语脚本复验当前输入行，将未成功翻译或损坏的旧缓存条目剔除并自动重新排队（非原文坏译文同步作为初始负例），纯目标语脚本或标点等通过校验的合法条目则直接命中跳过。

#### Scenario: 未通过校验的译文作为带词段原因负例重试且仅带本句相关术语

- Given 一条含非目标语脚本未译残留或换行问题的待译句子与包含无关词条的术语表，模型首轮返回带未译残留的错误译文、第二轮返回合法目标语译文
- When 经 `prepare_hymt3_catalog` 执行翻译
- Then 第二轮重试提示词将首轮失败译文标注为不可采用负例并附带完整残留词段原因，仅包含本句命中的术语，且最终采用第二轮合法译文

#### Scenario: 按引擎语义区分多行换行护栏与外框换行保护

- Given 一条含内部换行的多行台词（模型译文跨语序自然少换行或超出原文换行数）与一条带尾随 `\r\n` 的台词
- When 分别在 `adapter='rpgm'` 与 `adapter='willplus'` 下经 `prepare_hymt3_catalog` 与 `hymt3_acceptable` 执行翻译与校验
- Then `rpgm` 严格要求等量换行并在合并换行时启用 `[n]` 分隔符保护且拒绝句末游离标记；`willplus` 直接放行少于或等于原文换行数的自然译文，同时拦截单行新增换行与多行超额换行；尾随 `\r\n` 在两类引擎下均经外框保护完整保留

#### Scenario: 引号内顽固未译词段经同模型语境自译软引导重翻通过

- Given 一条含引号未译词（如含非目标语混合字符的复合词段）的台词，批翻与首轮负例修复均残留完整词段
- When 经 `prepare_hymt3_catalog` 进入第二步重试
- Then 失败原因点名完整词段，由同一本地模型在源语言无关的原文语境下自译该词段（若复读原词则自动回退无语境官方词译）并经官方术语模板软引导重翻整句通过，不经硬编码词表、特定源语言规则或后置改写

#### Scenario: 未解决条目不污染磁盘缓存且旧缓存未译条目重跑自动识别重译

- Given 一条连续失败的未解决条目与一份包含未译残留和合法目标语条目的旧缓存文件
- When 经 `prepare_hymt3_catalog` 执行翻译与二次重跑
- Then 未解决条目仅在内存目录兜底原文而不写入磁盘缓存 JSON，且尾轮回炉有界执行最多 `HYMT3_MAX_RECOVERY_PASSES`（2）轮并跳过重复无负例批翻；加载旧缓存时未译/损坏条目被自动剔除并重排（`cache_rejected > 0`），合法目标语条目直接缓存命中不重发请求

### Requirement: 依赖接线 [C12]

`requirements.txt` 与 `STUDIO_PYTHON_REQUIREMENTS` MUST 含 fontTools；`--ensure-env` 探针 MUST 能导入 fontTools。

#### Scenario: 两处依赖清单一致

- Given requirements.txt 与 STUDIO_PYTHON_REQUIREMENTS
- When 比较 fontTools 条目
- Then 两处均在且版本约束一致
