# Capability Spec Delta: glossary-pipeline-eval

## MODIFIED Requirements

### Requirement: 翻译缓存身份与管线版本双维隔离

`skills/pc2android/scripts/pc2android.py` 中 `HYMT3_PIPELINE_VERSION` MUST 升级为 `[K2]`，`prepare_hymt3_catalog` 与 `run_hymt3_translation` MUST 共同引用 `glossary_lib.CACHE_IDENTITY`（`[K1]`）与 `HYMT3_PIPELINE_VERSION`（`[K2]`）派生缓存路径与内容键，与旧版缓存严格隔离且 MUST NOT 修改旧缓存文件字节。

#### Scenario: 两处入口生成一致新版缓存路径并与旧缓存隔离

- Given 相同源文本、模型与语言配置以及既有旧版缓存文件
- When 分别经 `prepare_hymt3_catalog` 与 `run_hymt3_translation` 执行翻译
- Then 两处入口生成一致的新版缓存路径且旧缓存字节零变化

### Requirement: 开发规则与策略流程文档同步

`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` 与 `docs/auto-translation.md` MUST 明确记载「保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf`、零硬编码/零源语言专属语法规则/零后置改写、尊重模型输出、流式原子落盘及新版缓存身份 `[K1]` / 管线版本 `[K2]`」原则，并同步记录四项纯统计/正交性收口修复、两套离线金标精度提升、1,920 行确定性/81 条历史回归与两轮 SBS 盲评聚合实证；MUST NOT 泄露任何游戏原文、角色名或金标词条。

#### Scenario: 规则与翻译优化文档同步到位且数据不外带

- Given 更新后的五份文档与 `requirements.txt`
- When 检查原则声明、四项收口修复、聚合评测数字与外部词典约束
- Then 五份文档全部同步且无游戏原文/外部词典依赖引入
