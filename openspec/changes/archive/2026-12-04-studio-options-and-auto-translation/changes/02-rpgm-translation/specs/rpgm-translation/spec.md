# Capability Spec: rpgm-translation

## ADDED Requirements

### Requirement: RPG Maker 端到端翻译 [C13]

对 rmmv/rmmz 暂存资产，开启翻译后 MUST 把译文回写到 `data/*.json` 对应文本单元，命令码与 JSON 结构 MUST 不变，原游戏目录 MUST 零改写；译文码点在游戏字体中有缺口时 MUST 注入思源黑体。

#### Scenario: 用户开启翻译后游戏文本被替换

- Given 一个含对话与选项的 RPG Maker MV fixture 与一份对照表
- When 对暂存资产执行翻译接线
- Then 暂存 data JSON 中对应文本为译文，命令码序列与原文件一致，原游戏目录哈希不变，字体缺口时 css 含 FONT_FAMILY 注入

### Requirement: 行数不一致回退 [C14]

译文按行拆分后行数与原文不一致时 MUST 回退原文并写入修复记录，MUST NOT 截断或补行。

#### Scenario: 译文少一行

- Given 原文两行、译文一行
- When apply_translations
- Then 该单元保持原文，报告 unmatched 计数 +1，修复记录含文件与索引

### Requirement: 对照表发现与模板 [C15]

`find_workbook` MUST 递归查找并排除隐藏目录与后端工作目录，条目数相同优先根目录；`write_workbook_template` 产出的 xlsx MUST 能被 `load_translation_workbook` 读回且原文集合一致。

#### Scenario: 隐藏目录与工作目录被跳过

- Given `.hidden/x.xlsx`、`.android-port-work/y.xlsx` 与根目录 `z.xlsx` 均含标记
- When find_workbook
- Then 只考虑根目录与可见子目录候选

#### Scenario: 非根目录候选须过表头校验

- Given 子目录里一个名为“中文对照”但两列不是 原文/译文 表头的 xlsx
- When find_workbook
- Then 该文件不被采纳；根目录同名文件维持既有行为

#### Scenario: 模板往返

- Given 原文行集合 S
- When 写模板后再用现有 loader 读回
- Then 读回的原文键集合等于 S，译文列为空

### Requirement: 缓存键 [C16]

HYMT3 翻译缓存键 MUST 基于 `content_cache_key(rows)`（抽取内容哈希），MUST NOT 依赖对照表文件名。

#### Scenario: 同内容不同文件名命中同一缓存

- Given 两个文件名不同、内容相同的对照表
- When 计算缓存键
- Then 键相同

### Requirement: 字体自愈 [C17]

`ensure_glyph_coverage` MUST 仅在码点有缺口时下载；下载后 MUST 复验覆盖再注入；全部源失败 MUST 走系统回退并记录，MUST NOT 中止已完成的翻译。

#### Scenario: 下载失败回退系统字体

- Given 注入的下载器对所有源抛错
- When ensure_glyph_coverage
- Then 返回 fallback='system'，不抛错，修复记录含 font

#### Scenario: 无缺口不下载

- Given 游戏字体覆盖全部译文码点
- When ensure_glyph_coverage
- Then 下载器零调用

#### Scenario: 不可解析字体按零覆盖

- Given 游戏自带字体是无法解析 cmap 的字节流
- When ensure_glyph_coverage
- Then 该字体贡献空集，缺口照常计算，不抛错
