# Capability Spec Delta: glossary-pipeline-eval

## MODIFIED Requirements

### Requirement: 翻译缓存身份与管线版本双维隔离 [C8]

`skills/pc2android/scripts/pc2android.py` 中 `HYMT3_PIPELINE_VERSION` MUST 升级为 `[K2]`，`prepare_hymt3_catalog` 与 `run_hymt3_translation` MUST 共同引用 `glossary_lib.CACHE_IDENTITY`（`[K1]`）与 `HYMT3_PIPELINE_VERSION`（`[K2]`）派生缓存路径与内容键，
与旧版 `glossary=hybrid-v2` / `hy-mt3-single-v2` 缓存路径严格隔离且 MUST NOT 修改旧缓存文件字节。

#### Scenario: 两处入口生成一致新版缓存路径并与旧 v2 缓存隔离

- Given 相同源文本、模型与语言配置以及预先写入的旧版 `hy-mt3-single-v2` / `glossary=hybrid-v2` 缓存文件
- When 分别经 `prepare_hymt3_catalog` 与 `run_hymt3_translation` 执行翻译
- Then 两处入口生成完全一致的 `content_key` 与以 `[K2]` 为前缀的缓存路径，`report['pipeline']` 等于 `[K2]`，且旧版缓存文件字节哈希零变化

### Requirement: 开发规则与策略流程文档同步 [C9]

`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md` MUST 明确记载「保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf`、禁止硬编码词表/称谓映射/停用词表/语义正则与后置强制改写、尊重模型输出、流式原子落盘及新版缓存身份 `[K1]` / 管线版本 `[K2]`」原则，且 MUST NOT 继续将后置 `enforce`、`PROPER_NOUN_STOPLIST` 或 `…さん` 规则映射描述为现行生产行为。

#### Scenario: 规则与策略文档同步到位且清除过期硬编码声明

- Given 更新后的 `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md`
- When 检查原则条款、新版身份与现行生产行为描述
- Then 五份文档均同步尊重模型输出与禁止硬编码原则，README 与流程文档记载流式落盘说明，策略与流程文档同步 `[K1]`/`[K2]`，且不再声称现行管线使用 `PROPER_NOUN_STOPLIST` 或后置 `enforce` 改写译文
