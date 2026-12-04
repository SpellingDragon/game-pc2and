# Capability Spec: translation-defaults

## ADDED Requirements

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

### Requirement: 目标语言 [C11]

`--target-language` 默认 MUST 为 `zh-Hans`；提示词 MUST 使用目标语言；中文专用校验 MUST 仅在 zh-Hans 生效，其他语言只做标记/占位符校验并标 experimental。

#### Scenario: 提示词带目标语言

- Given language=en
- When 生成翻译提示词
- Then 文本含目标语言名且不含“简体中文”

#### Scenario: 中文校验按语言门控

- Given language=en 且译文无中文否定词
- When 校验
- Then 不因中文否定正则判失败

### Requirement: 依赖接线 [C12]

`requirements.txt` 与 `STUDIO_PYTHON_REQUIREMENTS` MUST 含 fontTools；`--ensure-env` 探针 MUST 能导入 fontTools。

#### Scenario: 两处依赖清单一致

- Given requirements.txt 与 STUDIO_PYTHON_REQUIREMENTS
- When 比较 fontTools 条目
- Then 两处均在且版本约束一致
