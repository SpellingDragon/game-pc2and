# Design: 01-hymt3-v4-pipeline-docs

## 设计决策

1. **按引擎换行语义与按需提示注入**：
   - `localization_adapters.requires_exact_newlines` 仅对 `rpgm` 返回 `True`，其余单串折行/覆盖表引擎采用上限校验 `target.count('\n') <= source.count('\n')` 并保护源文首尾换行外框；
   - `hymt3_structured_prompt` 检查当前批次文本是否含 `\n`，仅在多行批次注入第 5 条换行约束，消除纯单行批次中多余多行规则诱发的格式抖动。
2. **全目标语脚本护栏与异构负例重试链**：
   - `hymt3_validation_issues` / `hymt3_acceptable` / `rgss3_localization.reject_invalid_targets` 统一委托 `localization_table.has_foreign_script` / `foreign_script_segments` / `target_leaks_source_language` 实现源语言无关全目标语校验；
   - 单批异常先折半再退单条；校验失败携带完整残留词段原因作为显式负例并仅带本句相关术语进入异构重试链（词段级负例修正 → 按根因分流：持续非目标语脚本未译残留由同模型在源语言无关原文语境下自译并经官方术语模板软引导重翻，提示语/自评泄露走无负例洁净逃逸，等行换行失败走 Delimiters/`[n]` 保护 → 单条结构化终局重试），主轮结束后有界回炉最多 `HYMT3_MAX_RECOVERY_PASSES`（2）轮。
3. **缓存零毒化、双维版本隔离与实证文档沉淀**：
   - `HYMT3_PIPELINE_VERSION` 升级为 `[K2]` 并与 `[K1]` 共同隔离旧缓存；`unresolved` 条目不写磁盘缓存，真实模型路线加载既有缓存时自动复验并剔除未译/损坏条目重排；
   - 在 `AGENTS.md`、`skills/pc2android/README.md` 与三份 `docs/` 文档中完整记录设计原则、四项收口修复及仓外金标精度、五臂消融、1,920 行确定性、81 条历史回归与两轮 640+630 题 SBS 盲评聚合实证。
