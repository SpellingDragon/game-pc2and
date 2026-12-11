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

### Requirement: 目标语言与格式/泄露/假名护栏按语言门控

`--target-language` 默认 MUST 为 `zh-Hans`；提示词 MUST 使用目标语言；格式/标记/占位符/换行完整性校验与 `think_leak.detect` 模型自评泄露校验 MUST 在全部已知目标语言下生效；中文专属校验（`hymt3_plain_kana` 假名残留与 `hymt3_output_sane` 提示语泄露，以及置信度层的 `unchanged`/`no_cjk`）MUST 仅在 `zh-Hans` 生效，其他已知目标语言（如 `en`）MUST 放行并在报告中标记 `experimental`。

#### Scenario: 提示词带目标语言

- Given language=en
- When 生成翻译提示词
- Then 文本含目标语言名且不含“简体中文”

#### Scenario: 格式损坏、自评泄露与中文假名/提示语泄露按语言门控生效

- Given 缺失占位符/换行不一致/模型自评泄露样例（全语言必拦）与含假名残留/提示语泄露样例（仅 `zh-Hans` 必拦）
- When 分别在 `zh-Hans` 与 `en` 下调用 `hymt3_acceptable` 与 `hymt3_translation_confidence`
- Then 全语言护栏在 `zh-Hans` 与 `en` 下均拦截损坏输出，中文专属护栏仅在 `zh-Hans` 下拦截并在 `en` 下放行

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

### Requirement: 依赖接线 [C12]

`requirements.txt` 与 `STUDIO_PYTHON_REQUIREMENTS` MUST 含 fontTools；`--ensure-env` 探针 MUST 能导入 fontTools。

#### Scenario: 两处依赖清单一致

- Given requirements.txt 与 STUDIO_PYTHON_REQUIREMENTS
- When 比较 fontTools 条目
- Then 两处均在且版本约束一致
