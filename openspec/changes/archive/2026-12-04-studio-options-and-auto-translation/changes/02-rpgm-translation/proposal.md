# Proposal: 02-rpgm-translation（对照表模板与 RPG Maker 自动翻译）

## 边界与依赖

- 依赖：D6 接口常数；fontTools（依赖接线由 01-defaults 负责，本域只消费）；HYMT3 行来源接口 `resolve_settings`（01-defaults，接口常数，集成在 W3 接线单）。
- 被依赖方：00-catalog（`studio_inspect` 的 `workbook` 字段由 `workbook_template.find_workbook` 供数——接口常数，集成在 W3 接线单）。
- 接口面：`skills/pc2android/scripts/workbook_template.py`（`find_workbook` / `write_workbook_template` / `content_cache_key` / `rows_from_scripts`）；`skills/pc2android/scripts/rpgm_localization.py`（`extract_texts` / `apply_translations`）；`skills/pc2android/scripts/font_fallback.py`（`ensure_glyph_coverage` / `FONT_FAMILY` / `FONT_SOURCES`）；`pc2android.py` 的 WebView 流水线接线、`find_translation_workbook` 递归化、缓存键、`--export-workbook`（W3 接线单）。
- 禁止事项：不改原游戏目录任何文件（只在 `.android-port-work` 暂存资产上回写）；不引入运行时翻译层；不改他域文件；插件 JS 字符串与图片文字不做；不做无门真实网络测试。

## 目标

1. 对照表可自给（S4）：递归发现；无表时从适配器抽取原文生成模板或内存行。
2. RPG Maker 端到端翻译（S4）：抽取 → 回写 → 结构不变 → 原始目录零改写。
3. 字体自愈：有缺口才下载思源黑体，下载后复验，全败走系统回退并记录。
4. 缓存键基于抽取内容哈希，覆盖无表场景。
