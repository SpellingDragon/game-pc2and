# Design: 02-rpgm-translation

## 技术要点

- 对照表发现：`find_workbook(source)` 递归 `os.walk`，剪枝隐藏目录、`.android-port-work`、后端工作目录（`skills/`、`openspec/`、`.git/`）；文件名标记沿用 `TRANSLATION_WORKBOOK_MARKERS`；**非根目录候选须过表头校验**（首行两列命中 `原文/译文/日文/中文/japanese/chinese/source/target` 才算候选，防“中文/chs/对照”误命中；根目录保持旧行为不校验——旧机制不下线）；多候选取**非空译文**条目最多者，相同时优先深度浅（根目录优先）；全空表（如 `--export-workbook` 模板）不算候选（空译文 = 未翻译，与回写侧口径一致）。返回 `(path, translations)`：`translations` 为源→译文 dict（与 `load_translation_workbook(include_unchanged=True)` 同形）；“行列表”一词仅指 `rows_from_scripts`/`content_cache_key` 的 `list[str]`。
- 模板：`write_workbook_template(path, rows)` 纯 zip+xml 写 xlsx（`xl/workbook.xml`、`xl/worksheets/sheet1.xml`、`xl/sharedStrings.xml`），表头 `原文`/`译文`，原文列填好、译文列空；往返断言：`load_translation_workbook(path, include_unchanged=True)` 读回原文集合一致。`rows_from_scripts(scripts: dict[path, list[text]]) -> list[str]` 去重保序。`content_cache_key(rows)` = sha256(行拼接)。
- RPGM 抽取：`extract_texts(assets)` 遍历 `assets/data/*.json`：MapXXX/CommonEvents 的 `list[]` 中 code 401（对话行）、405（滚动文本）、102（选项 `choices[i].text`）、355/655（脚本行原样，作为标记保护整体）、108/408（注释跳过）；数据库 JSON（Actors/Classes/Items/Weapons/Armors/Enemies/Skills/States）的 `name`/`description`/`message`（Skills/States 的 message1-4）；Troops 的 `list[]` 同事件。RPGM 控制码（**官方全为大写**，据 RPG Maker MZ 官方帮助「Messages」页与 MV 同名页原文：`\V[n]` 变量值、`\N[n]` 角色名、`\P[n]` 队伍成员名、`\G` 货币单位、`\C[n]` 文字颜色、`\I[n]` 图标、`\{` 字号+1、`\}` 字号-1、`\\` 反斜杠本身、`\$` 打开金币窗口、`\.` 等 1/4 秒、`\|` 等 1 秒、`\!` 等按键、`\>` 同行立即显示、`\<` 取消立即显示、`\^` 不等输入；MZ 另有 `\PX[n]`、`\PY[n]`、`\FS[n]`；另保护技能/物品消息占位 `%1`）以标记 token 替换保护后再进入 catalog 查找/模型；行以 `[r]`/换行保留。**⊘ 小写变体不保护**（`\c[`/`\n[`/`\v[` 非官方控制码；早期表误记为小写，已按一手资料更正）。返回 `{相对路径: [文本单元…]}`。
- 回写：`apply_translations(assets, catalog)`——按抽取时的定位（文件、事件索引、参数位置）回写；译文按行拆分后行数必须与原文相同，否则该单元回退原文并 `record_remediation('rpgm line-count mismatch: <file>#<idx>')`；写回 JSON 保持原键序与格式（`json.dump(ensure_ascii=False, indent=同原)`）；报告键集对齐 localization-core（`engine='rpgm'`，`override_path` = 暂存 `assets/data` 绝对路径，`original_unchanged=True` 由调用方对原游戏目录哈希断言）。`multiline` = 多行单元数（计数不注入）。
- 字体：`ensure_glyph_coverage(assets, text, *, downloader=None)`——收集 `assets/fonts/*` 与游戏自带字体（`fonts/`、`www/fonts/`）cmap（fontTools）；**不可解析字体按零覆盖处理**（cmap 读取异常 = 该字体贡献空集，不中止）；计算译文码点集合的缺口；无缺口 → `{'covered': True, ...}`；有缺口 → 按 `FONT_SOURCES` 下载到 `assets/fonts/pc2a-source-han.otf`（临时文件→复验 cmap 覆盖→`os.replace`），写入 `assets/css/pc2a-font.css`（`@font-face` + 对 `GameFont`/`sans-serif` 之前前置 `PC2A Source Han Sans`），并在 `index.html`（若有）注入 `<link>`；全部源失败 → `fallback='system'` 并记录（Android 自带 Noto Sans CJK 逐字回退）。
- 接线（W3）：`localize_webview_assets(assets, args, info=None)`——引擎 ∈ rmmv/rmmz 且 `localization_source != none`：有表 → `load_workbook_catalog` 等价路径；无表且 hymt3 → `extract_texts` → `rows_from_scripts` → 内存行供 `prepare_hymt3_catalog`（接受 `rows` 参数）→ `apply_translations` → `ensure_glyph_coverage`。`--export-workbook PATH` 导出模板后退出（不构建）。`studio_inspect` 的 `workbook` 由 `find_workbook` 供数。接线层两个负锚（`test_localize_webview_requires_staged_assets`、`test_localize_webview_skips_when_localization_none`）宿主模块为 `tests/test_rpgm_localization.py`；`tests/test_studio_options_symptom.py` 的用例集合被 `tests/assert_studio_symptom_red.py` 硬钉为恰六个，⊘ 往里加用例。
- 字体复验口径：下载后按 cmap 覆盖复验（`ensure_glyph_coverage` 内部），⊘ 校验 OTF 魔数；OTF 魔数校验只存在于 02.6 的真实网络用例（`PC2A_NETWORK_TEST=1` 门控）。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 行数不一致处置 | 回退原文并记录 | 命令结构保真优先 | 截断/补空行（破坏事件结构） |
| 脚本行（355/655） | 整段作为标记保护，不翻译 | 脚本字符串语义不可静态判定 | 解析 JS 字符串（后置，已列非目标） |
| 字体注入方式 | CSS @font-face + 字体栈前置 | RPG Maker 走 WebView，CSS 生效面最广 | 改 GameFont（rmmz_core 内部，侵入） |

## 三锚（冻结）

- α⁺（正锚）：`tests/test_studio_options_symptom.py::test_rpgm_game_gets_translated_end_to_end` —— 验证：python3 -m unittest tests.test_studio_options_symptom -v
- α⁻（负锚）：`test_rpgm_line_count_mismatch_falls_back_to_source`、`test_font_download_failure_falls_back_to_system_font`、`test_workbook_recursive_discovery_skips_hidden_and_work_dirs` —— 验证：python3 -m unittest tests.test_rpgm_localization tests.test_font_fallback tests.test_workbook_template -v
- αᶜ（消费者锚）：`pc2android.py` WebView 流水线调 `rpgm_localization.apply_translations` 后调 `font_fallback.ensure_glyph_coverage`；`studio_inspect` 调 `workbook_template.find_workbook` —— 验证：grep -n "apply_translations\|ensure_glyph_coverage\|find_workbook" skills/pc2android/scripts/pc2android.py
