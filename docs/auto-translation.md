# 自动翻译机制与关联项目

本页是 game-pc2and 自动翻译的总览：为什么这样分层、一次运行发生什么、哪些引擎已覆盖、质量结论到什么程度，以及与本项目相关的上游/参考项目。实现细节以代码为准，并分散在[翻译流程](translation-pipeline.md)、[术语策略与评估](glossary-strategy.md)、[构建断点](build-checkpoints.md)和[翻译 LQA](translation-lqa.md)中。

> 发布范围：`v2.6.0`（旧编号 1.8.0）的自动翻译覆盖 RPG Maker MV/MZ 与 QLIE；`v2.7.0`–`v2.8.2` 补齐 WillPlus/AdvHD、KiriKiri、Aoi/Pasture/SRPG Studio/Artemis/Bishop 适配器、v4 零源语言硬编码管线及双闸门防御；`v2.10.0` 进一步统一 T3（RealLive/Malie/Siglus）`extract_units` 与运行时覆盖挂载、修正显式 `localization_engine='krkr'` 路由直达 `_KRKR`、扩展 RGSS1/2/3 与 Godot 3/4/C# 全版本本地化（`godot_localization.py` + `TranslationServer` + 中文字体回退）并全部接入 `hymt3`/Studio。以实际使用的提交或发布页为准。

## 设计原则

1. **翻译核心引擎无关。** 标准表只描述“键化的文本单元”；引擎差异被压到适配器的 `extract`、`apply`、`post_apply` 三个面。
2. **表驱动，不按引擎复制翻译逻辑。** XLSX 对照表按原文填、TSV 标准表按 key 覆盖；每次全量重建，不保留历史表。
3. **零人工冷启动。** 无对照表也能抽取、翻译、回写；模型、服务、并发、字体、缓存都有自动链，失败可见而不是静默交付。
4. **效果与工程分账。** 7B、提示词、术语属于效果优化；模型链、缓存、断点、测试属于工程实践；工程质量不冒充译文质量。
5. **数据不外带。** 游戏文本、金标、盲评数据留在仓外；仓库只保留方法、代码与聚合指标。
6. **尊重模型输出，零硬编码与零源语言规则干涉。** 默认模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf`，禁止在术语或翻译管线中硬编码词表、称谓映射、停用词表、源语言专属语法规则、语义/语气正则或后置强制改写；术语仅通过提示词软引导，护栏仅保留格式/占位符/换行、自评泄露、提示语泄露与基于目标语允许书写系统的非目标语脚本未译残留（`foreign_script`）。

## 一次运行

```mermaid
flowchart TB
  A["检测引擎 / 定位游戏根"] --> B["plan_localization<br/>零网络；dry-run 与实跑同源"]
  B --> C{"route"}

  C -->|none| D["不翻译"]
  C -->|workbook| E["发现 XLSX / TSV<br/>填充标准表"]
  C -->|hymt3| F["adapter.extract<br/>原始数据 → 标准表"]

  F --> G{"缓存覆盖全部行?"}
  G -->|是| H["读取已译行"]
  G -->|否| I["模型链 + llama-server<br/>并发自动评估"]

  I --> J["hybrid 术语 + 专名 hint<br/>有界流式批量翻译 + 结构/泄露/目标语脚本护栏"]
  J --> K["首批即流式原子写缓存"]

  H --> L["adapter.apply<br/>按 key 回写 + source 漂移守卫"]
  E --> L
  K --> L

  L --> M["post_apply：字体等收尾"]
  M --> N["阶段断点 → 构建 → verify"]
  D --> N
  N --> O["APK + table.tsv"]

  classDef plan fill:#e6f4ff,stroke:#1677ff,color:#333;
  classDef runtime fill:#f6ffed,stroke:#52c41a,color:#333;
  classDef guard fill:#fffbe6,stroke:#faad14,color:#333;
  classDef output fill:#f9f0ff,stroke:#722ed1,color:#333;

  class A,B plan;
  class E,F,H,I,J,K runtime;
  class C,G,L guard;
  class D,M,N,O output;
```

关键点：

- `plan_localization` 是路线判定的唯一来源；dry-run 只报告路线和条数，不下载、不翻译。
- 翻译只写打包工作目录中的暂存副本，原游戏目录保持字节不变。
- 回写先校验 source；行数、QLIE `^select` 选项数、WillPlus 跳转地址等不一致时保留原文并记录 `[remediation]`。
- 构建结束把已译标准表写到 `<输出目录>/<name>.table.tsv`；放回游戏树后，下一次运行可按 key 覆盖复用。

## 标准表

TSV 列为 `key / source / target / context / terms`：

- `key` = 定位符 + 序号，例如 `rpgm:<数据文件>#<序号>`、`qlie:<剧本>#<行号>`；同一原文多次出现可以各有独立译文。
- `source` 是抽取时的原文，回写时用来发现游戏更新导致的漂移。
- `target` 是译文；空白视为未翻译，不会覆盖原文。
- `context` 保留给上下文/显示位置等辅助信息。
- `terms` 是逐行显式术语，也可由对照表的术语列提供。

XLSX 对照表与标准表同时存在时，XLSX 按原文填，TSV 按 key 覆盖；显式 `--localization-source workbook` 但找不到任何表会按名报错，而不是静默不翻译。`--export-table` 导出原文已填、译文留空的标准表模板。

## 引擎适配器

| 引擎 | 抽取 | 回写 | 备注 |
|---|---|---|---|
| RPG Maker MV/MZ | `data/*.json` 对话、选项、数据库字段 | 按 key 写回 JSON；控制码保护、行数守卫 | 选项逐项抽取；字体自愈；仅 `rpgm` 强制等行数 |
| RGSS1 / RGSS2 / RGSS3 | `Game.rgssad`/`.rgss2a`/`.rgss3a` 与散装 `Data/*.{rxdata,rvdata,rvdata2}` 事件、对话、选项与数据库字段 | 按 key 就地重写 Ruby Marshal 并按原归档版本回封（或写散装副本）；source 漂移守卫 | `post_apply` 注入中文字体（`inject_zh_font`）；三代统一接入 `hymt3` 与 Studio |
| Godot 3 / 4 / C# | `godot_localization.py` 解析 `.po`/`.csv`/`.tscn`/`.tres`/`.gd`/`.cs` 文本单元 | 生成 `pc2a_l10n.po` 并注册至暂存 `project.godot` 的 `TranslationServer`（含引导脚本），原工程只读 | `post_apply` 处理中文字体回退；支持 Godot 3（`config_version=4`）、Godot 4（`config_version=5`）与 C# 工程 |
| QLIE | `data*.pack` 剧本行；跳过 `^` 命令、`@@` 标签、反斜杠命令行、非 CJK 行 | 按 key 写覆盖包；source 漂移、选项数守卫 | 无对照表可直接抽取；`^select` 选项数校验属于 QLIE 适配器，不是标准表公共字段 |
| WillPlus/AdvHD | WS2 V3 的 `0x14` 消息、`0x15` 人名、`0x0F` 选项 | 按 key 重写 WS2；SJIS 隧道编码、跳转地址重映射、重建 ARC | 目标字不可表示时写 `sjis_ext.bin` |
| KiriKiri | XP3 内 KAG `.ks` 消息行、`name/hint` 属性；跳过 TJS 代码/注释 | 按 key 重写 UTF-8；XP3 v2 原位重建（未修改条目逐字节保留） | 显式 `localization_engine='krkr'` 优先路由至 `_KRKR` 适配器（不落入 `_PACK`），保留完整 `extract` 能力 |
| Aoi / Pasture / SRPG Studio / Artemis / Bishop | 只读解析器：`*.vfs` 的 AOIEV8 脚本行；`game.exe` 的 UTF-16LE 文本池；`data.dts` 记录与 JS 源、项目/UI 文本；动态 `root.pfs*` 卷内 `.ast`/`.lua`/`.iet`；`bsxx.dat` 消息块 | 按 key 写运行时覆盖表 `pc2android-l10n.tsv`（`TextRun` 整串精确替换），原始容器零改写 | 覆盖表按 `build` 指纹防漂移（Artemis 动态发现任意数量 `root.pfs*` 分卷）；归档回写逃生门默认关闭 |
| RealLive / Malie / Siglus（T3） | 标准 `extract_units`：RealLive `Seen.txt`/剧本行、Malie `*.lib`/加密剧本、Siglus `Scene.pck` 剧本字符串表 | 产出只读覆盖产物并自动挂载至暂存游戏根：RealLive 散装 `SEENnnnn.TXT`、Malie `*-loc.pack`、Siglus `Scene-loc.pck`（与 `Scene.pck` 并列），原档零改写 | 全面接入 `hymt3` 与 Studio 翻译选项；损坏覆盖包具名报错不静默吞错 |
| 其他 L1 透传 / 纯前端 WebView（NW.js/Electron） | 无 `hymt3` 抽取（`ensure_hymt3_engine_supported` 抛 `LocalizationEngineError`） | — | NW.js/Electron 与未接本地化适配器的 L1 透传引擎显式拒绝 `hymt3` |

适配器注册表在 `skills/pc2android/scripts/localization_adapters.py`；是否有本地模型翻译能力，取决于适配器是否提供 `extract`（`adapter.can_extract`），不再散落引擎名判断。

## 零启动与术语

- 路线默认 `auto`：有可用对照表用现成译文，无表不翻；显式 `hymt3` 才下载/启动本地模型。
- 配置优先级：旗标 > `~/.pc2android/config.json` > 自动。
- 模型链：本地缓存 → ModelScope → HuggingFace；逐源大小校验，磁盘空间不小于模型的两倍。
- `llama-server` 自动启动；并发用 `w` 与 `w/2` 试跑取优，异常回基线。
- 缓存身份包含行内容、显式术语、模型、目标语言、枢纽语言、术语管道身份（`glossary=hybrid-v5`）与翻译管线版本（`hy-mt3-single-v4`）；切换任一维度即换缓存，翻译过程按批流式原子落盘并实时输出进度。
- 术语自举统一 hybrid：说话人标签层（仅 `【…】` 交模型译出并原样保留，无硬编码词表或称谓映射）+ 源语言无关纯本地特异性候选（无任何源语言助词/停用词表，含纯数学重复退化过滤、单邻锁死/自延展截断片过滤与大语料自适应高频均匀边缘抑制）+ 分批结构化清洗（标签与清洗候选请求均附按剧情先后顺序截取的至多 3 条只读出现上下文，带上下文清洗分块上限 `CONTEXT_CLEAN_CHUNK=10`，含基于目标语主书写系统 `TARGET_PRIMARY_SCRIPTS` 的正交性护栏，丢弃罗马音音译与残留回显）；失败回退标签层或显式术语，不中止翻译。
- 主批只注入本批相关结构化专名（上限 40 条），且多行换行等量/不增行规则仅在当前批次实际含 `\n` 时按需注入；单句重试/负例修复同样按本句相关性过滤注入（上限 40 条）；换行护栏按引擎适配器语义区分（仅 `rpgm` 强制等行数，单串折行引擎禁止超额新增换行），持续非目标语脚本未译残留词段由同模型在源语言无关的原文语境下自译并经官方术语模板软引导重翻；不执行后置强制改写，原样尊重模型输出。
- 默认 1.8B；7B 作为质量模式通过 `hymt3.model` 切换；枢纽翻译为实验性选项。

## 质量结论怎么用

详细评估方法与数字见[术语策略与评估](glossary-strategy.md)。这里只给使用口径：

| 结论 | 证据状态 | 用法 |
|---|---|---|
| 7B 显著优于 1.8B | 认证（盲评显著） | 7B 作为质量模式，不强制默认 |
| 参考译文不是质量上限 | 认证（参考纳入盲评） | 参考只当 silver，不当真值 |
| 优化版提示词 | 方向性（7/7 评委偏向，区间跨 0） | 已进默认，但不宣称统计显著 |
| hint 提升术语落地率 | 部分有效（术语出现率提升，整体质量未认证） | 只注入专名，不宣称整体质量提升 |
| 机械预替换 | 否决（整体质量无稳定收益） | 不作为默认流程 |
| hybrid 术语 | 召回认证（1.000）；v4 收口后两套金标精度升至 0.2766 / 0.2157 | 仅用于提示词软引导（无后置强制改写），清洗层按目标语脚本正交性拦噪 |
| v4 零源语言硬编码管线（`hy-mt3-single-v4`） | 确定性与 630 题 SBS 双验通过（1,920 行不可接受项 8 → 0；SBS `0.4875 [0.4283, 0.5433]`，3:0 71:71 持平 v3） | 已为当前生产默认管线 |
| 控制字符与结构化泄漏双闸门（`zero-named-open-m1` / `v2.8.2`） | `tests/test_glyph_control_l10n_guard.py` 全绿 + KiriKiri 反馈样本真机实操零字形崩溃 SHA-256 绑定 | HY-MT3 生成侧与 `localization_table`/`krkr_localization` 回写/覆盖侧统一阻断非法 `Cc` 控制字符与 `\boxed{`/JSON 泄漏，引擎渲染层同步安全过滤 |
| 术语自举按剧情行序上下文（`glossary=hybrid-v5`） | 双盲 SBS 消融验证（630 题：全量上下文 `0.5625` 退步被否决；仅自举上下文 `base mean 0.4633 [0.4083, 0.5167]` 净胜 +44 票；1,920 行确定性异常/不可接受/未译全清零，耗时 259.4s → 197.1s，`recovery_pass` 5 → 0） | 仅在说话人标签与候选清洗请求附带按剧情先后顺序截取的至多 3 条只读上下文（带上下文分块上限 `CONTEXT_CLEAN_CHUNK=10`）；主批 `# 术语参考` 保持紧凑 `source → target`，不附上下文 |

整体质量盲评的评委一致性很低，Elo 不作为发布判据；发布判断使用配对均值、按条目 bootstrap 区间和客观指标。

## 失败与断点

- 模型链全败、显式 workbook 无表、抽取无命中、source 漂移等都会具名报错或记录修复，不交付“看起来成功”的不完整产物。
- 阶段断点记录游戏树指纹、选项指纹、阶段产物；前序阶段重跑会截断后序；状态原子写；APK 用复制而不是移动；`--fresh` 强制重建。
- 字体按 cmap 检测并按下载链自愈，全败时用系统 CJK 字体并记录修复。
- 人工 LQA 只是可选抽查；自动流程没有人工门禁。

## 关联项目

| 项目 | 关系 | 边界 |
|---|---|---|
| [CrySirror](https://github.com/SpellingDragon/CrySirror)（[上游](https://github.com/xmoezzz/CrySirror)） | 原生视觉小说运行时；本项目的 CrySirror 后端在其上暂存、打补丁、构建 | MPL-2.0；本项目构建使用 SpellingDragon fork；不是翻译库 |
| [TiMiHOKGameTranslator](https://github.com/Tencent/TiMiHOKGameTranslator) | 游戏本地化管线参考：表驱动、术语列、枢纽翻译、阶段断点与 LQA 思路 | Apache-2.0；本仓库不包含其代码，也不是运行时依赖 |
| [Hy-MT3](https://github.com/Tencent-Hunyuan/Hy-MT3) | 本地翻译模型；默认 1.8B，7B 作质量模式 | 模型权重不随仓库分发；首次使用按配置下载，无云端密钥 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | 本地推理运行时，提供 `llama-server` | 仅本地 HTTP 服务；不承载业务数据 |

这些项目是“关联/参考”，不是本仓库的 vendored 代码；各项目的许可证与使用条款以各自仓库为准。

## 范围与数据

- 只转换你拥有或获授权使用的游戏；游戏资源、APK、存档、字体与凭据不要提交到本仓库。
- 评估用游戏文本、金标与盲评数据留在仓外（如 `~/.pc2android/eval/`、`/tmp/p2a-blind/`）；仓库只保留方法、脚本与聚合指标。
- 当前盲评样本来自单款 QLIE 游戏、10–60 字单行文本；结论不能直接外推到所有游戏类型、选项或长叙述。
- 评委为同源子代理，同源偏差已接受；参考译文为 silver，来源无法完全确认。

## 延伸阅读

- [翻译流程（实现细节）](translation-pipeline.md)
- [术语策略与评估](glossary-strategy.md)
- [构建阶段断点](build-checkpoints.md)
- [翻译 LQA 清单](translation-lqa.md)
- [CLI / Agent Skill 文档](../skills/pc2android/SKILL.md)
