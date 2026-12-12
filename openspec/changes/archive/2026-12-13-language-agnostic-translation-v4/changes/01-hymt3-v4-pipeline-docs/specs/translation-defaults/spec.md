# Capability Spec Delta: translation-defaults

## MODIFIED Requirements

### Requirement: 目标语言与格式/泄露/目标语脚本护栏

`--target-language` 默认 MUST 为 `zh-Hans`；提示词 MUST 使用目标语言且 MUST NOT 预设特定源语言；格式/标记/占位符/换行完整性校验、`think_leak.detect` 模型自评泄露校验、`hymt3_output_sane` 提示语泄露校验以及基于目标语允许书写系统的非目标语脚本未译残留校验（`foreign_script`，由 `localization_table.has_foreign_script` 单点定义）MUST 在全部已知目标语言下生效。

#### Scenario: 提示词源语言无关且非目标语脚本护栏全目标语生效

- Given `language=zh-Hans` 或 `language=en` 与多源语未译残留/合法译文样本
- When 生成提示词并调用 `hymt3_acceptable` 与 `hymt3_translation_confidence`
- Then 提示词不含特定源语言硬编码，非目标语脚本残留被拦下，合法目标语译文放行

### Requirement: 失败译文负例重试、按引擎换行保护、按需换行提示与缓存零毒化

本地模型换行校验 MUST 跟随 `localization_adapters.requires_exact_newlines` 声明（仅 `rpgm` 要求等量换行，其余引擎采用 `target.count('\n') <= source.count('\n')`）；`hymt3_structured_prompt` MUST 仅在当前批次实际含 `\n` 时按需注入第 5 条换行约束；对源文固有首尾换行外框 MUST 剥离保护后还原；单句重试仅注入本句相关术语（上限 40 条）；整批异常先折半再退单条；校验失败携带完整残留词段原因进入负例异构重试链（持续非目标语脚本未译残留由同模型在源语言无关原文语境下自译并经官方术语模板软引导重翻，提示语/自评泄露走无负例洁净逃逸），主轮结束后有界回炉最多 `HYMT3_MAX_RECOVERY_PASSES`（2）轮；未解决条目 MUST NOT 写入持久化缓存 JSON，加载旧缓存时 MUST 自动复验并剔除未译/损坏条目重排。

#### Scenario: 纯单行批次不注入多行换行规则而多行批次按需注入

- Given 纯单行批次与含 `\n` 的多行批次
- When 调用 `hymt3_structured_prompt`
- Then 纯单行批次不含第 5 条换行规则，多行批次按引擎语义注入对应换行规则

#### Scenario: 非目标语脚本未译残留经同模型自译软引导通过且未解决条目零缓存污染

- Given 含非目标语脚本未译残留的句子、持续失败条目与含坏条目的旧缓存
- When 经 `prepare_hymt3_catalog` 执行翻译与二次重跑
- Then 顽固词段经同模型语境自译软引导通过，未解决条目不落盘，旧缓存坏条目被自动剔除重排
