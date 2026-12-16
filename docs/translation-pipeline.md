# 翻译流程（当前实现）

> 机制总览、引擎矩阵、质量结论与关联项目见 [自动翻译机制与关联项目](auto-translation.md)。

本页描述截至提交 `f91ac2f`（2026-12-04，变更 studio-options-and-auto-translation 归档）的游戏文本翻译流程。所有行为以 `skills/pc2android/scripts/` 代码为准；行号会漂移，以函数名为锚。

## 术语

| 术语 | 含义 |
|---|---|
| 对照表（workbook） | XLSX 两列映射（源文 → 译文）。文件名须含标记词（文本对照 / 对照 / translation / translate / 汉化 / 中文 / chs / cht）。根目录候选不查表头（历史兼容）；子目录候选首行须有源/译表头。译文空白 = 未翻译；全空表 = 模板，不参与候选。可选两列 `术语原文`/`术语译文`（或 term source / term target）作为显式术语注入本地模型翻译。 |
| 标准表（TSV） | 表驱动的统一载体：`key	source	target	context	terms`。键 = 定位符+序号（`rpgm:<数据文件>#<序号>`、`qlie:<剧本>#<行号>`），同文多行各有独立译文。游戏树内已填表自动发现（空白模板不参与，按已译条数排序）；XLSX 按原文填 target，标准表按 key 覆盖填。 |
| 暂存（staging） | 构建工作目录内的游戏副本，是翻译的唯一写入面；原游戏目录保持字节不变。 |
| 路线（route） | `none` / `workbook` / `hymt3` 三选一，由 `plan_localization` 决定；dry-run 报告与实跑共用同一判定。 |
| 修复记录（remediation） | 每个自愈动作或跳过都会写一行 `[remediation] ...`，随运行输出留存。 |
| fail-closed | 有回退链的问题记修复并继续；用户显式开启的能力若全链失败，具名拒绝而非静默交付不完整产物。 |

## 一、路线判定（零网络）

```mermaid
flowchart TD
    SRC["游戏目录"] --> WB["find_workbook：递归发现对照表"]
    WB --> FILL{"有非空译文条目？"}
    FILL -->|"否"| NOWB["无可用对照表"]
    FILL -->|"是"| YESWB["候选 = 非空条目最多者<br/>并列取目录更浅者<br/>全空模板不是候选"]
    SRC --> REQ["请求路线<br/>旗标 > config.json > auto"]
    REQ --> SW{"requested"}
    SW -->|"none"| R0["route = none<br/>不翻译"]
    SW -->|"workbook 且无表"| E1["具名拒绝<br/>workbook requires a translation workbook"]
    SW -->|"auto 且无表"| R0
    SW -->|"auto 且有表"| R1["route = workbook<br/>用现成译文打包"]
    SW -->|"hymt3"| SUP{"适配器可抽取？"}
    SUP -->|"否"| E2["具名拒绝<br/>hymt3 仅适用于 QLIE / WillPlus / KiriKiri 与 RPG Maker MV/MZ"]
    SUP -->|"是"| H1["route = hymt3<br/>rows ← 适配器从游戏原始数据抽取"]
```

引擎与路线矩阵：

| 引擎 | none | workbook | hymt3 |
|---|---|---|---|
| rmmv / rmmz | ✓ | ✓ | ✓（无表也可，从游戏数据抽取） |
| nwjs / electron（纯 HTML5） | ✓（不翻译） | — | — |
| crysirror + QLIE | ✓ | ✓ | ✓（无表也可，从剧本抽取） |
| crysirror + WillPlus/AdvHD | ✓ | ✓ | ✓（无表也可，从 Pulltop ARC 的 WS2 抽取；需未汉化原版脚本） |
| crysirror + KiriKiri | ✓ | ✓ | ✓（无表也可，从 XP3 的 KAG `.ks` 抽取；可回写 UTF-8） |
| crysirror + Aoi / Pasture / SRPG Studio / Artemis / Bishop | ✓ | ✓ | ✓（无表也可，只读解析各自容器；译文写运行时覆盖表，原始容器零改写） |
| 其他 crysirror 适配器 | ✓ | ✓（沿用既有覆盖包路线） | —（适配器暂无抽取能力） |

对照表只是「预译数据源」：发现、排序与空白语义对所有引擎一致；引擎相关部分只有「原始数据 ↔ 标准行」。

## 一·五、引擎适配器边界

| 引擎 | `extract`（原始数据 → 标准表） | `apply`（标准表 → 暂存数据） | `post_apply` |
|---|---|---|---|
| rpgm（rmmv/rmmz） | `data/*.json` 文本单元，键 `rpgm:<文件>#<序号>` | 按 key 回写 JSON（source 校验、行数守卫） | 字体覆盖自愈 |
| qlie（crysirror） | `data*.pack` 剧本行，键 `qlie:<剧本>#<行号>`；跳过 `^` 命令、`@@` 标签与非日文/CJK 行；`^select` 行取选项列表 | 按 key 回写覆盖包 `dataN.pack`（source 校验、选项数校验） | — |
| willplus（crysirror） | Pulltop ARC 内 WS2 V3 剧本，键 `willplus:<ARC>#<剧本>#<序号>`；取 0x14 消息、0x15 人名与 0x0F 选项，剥离尾随 `%` 控制码 | 按 key 重写 WS2（source 校验；SJIS 隧道编码；跳转地址按长度差重映射），重建 ARC 并写 `sjis_ext.bin` | —（字形用宿主系统 CJK 字体） |
| krkr（crysirror） | XP3 内 KAG `.ks` 消息行与 `name`/`hint` 属性，键 `krkr:<剧本>#<行号>`；跳过 TJS 代码/注释，多段内联文本不抽取 | 按 key 重写 `.ks` 为 UTF-8（source 校验），XP3 原位重建，未修改条目逐字节保留 | —（字形用宿主系统 CJK 字体；`--localization-engine krkr` 保留覆盖包路线） |
| aoi / pasture / srpgstudio / artemis / bishop（crysirror） | 只读解析器：`*.vfs` AOIEV8 脚本操作数（键 `aoi:<条目>#<指令>`）；`game.exe` UTF-16LE 文本池（`pasture:<sha>#seg:<RVA>`）；`data.dts` JS 单元/记录/项目/UI 文本（`srpgstudio:#js/#rec/#project/#textui`）；`pf8` 卷 `.ast`/`.lua`（`artemis:<条目>#<locator>`）；`bsxx.dat` 消息块（`bishop:bsxx.dat#msg:<index>`） | 按 key 写运行时覆盖表 `pc2android-l10n.tsv`（`TextRun` 整串精确替换；`build` 指纹防漂移），原始容器零改写 | 归档回写逃生门默认关闭（`gate_archive_writeback`，无批准引擎或缺乏具名证据即具名拒绝） |
| krkr / malie / reallive / siglus | 暂无（hymt3 不可用） | 覆盖包 / 脚本回写（RealLive 含散文件安装），表按原文塌缩为 catalog | — |

适配器接口（`skills/pc2android/scripts/localization_adapters.py`）：

```python
class EngineAdapter:
    name: str
    extract: Callable      # (game_root, executable=None) -> LocalizationTable
    apply: Callable        # (staged_root, table, executable=None) -> report
    post_apply: Callable   # 可选；字体等引擎专属收尾
```

`plan_localization`、`localize_webview_assets` 与 `stage_crysirror_game` 只消费标准表；hymt3 是否可用由适配器是否具备 `extract` 决定，不再散落引擎名判断。无抽取能力的引擎仍可按原文匹配使用 XLSX 覆盖包路线。

## 二、WebView（RPG Maker MV/MZ）运行时

```mermaid
flowchart TD
    ST["暂存资产<br/>工作目录/app/src/main/assets"] --> PLAN["plan_localization<br/>只读游戏目录"]
    PLAN --> GATE{"dry-run？"}
    GATE -->|"是"| DRY["打印路线 / 对照表 / 条数<br/>不下载、不翻译"]
    GATE -->|"否"| ROUTE{"route"}
    ROUTE -->|"none"| NOP["不写任何文本"]
    ROUTE -->|"workbook"| BLANK["过滤空白译文<br/>空白 = 未翻译，不覆盖原文"]
    BLANK --> CAT["LocalizationCatalog"]
    ROUTE -->|"hymt3"| EXT["extract_texts（暂存资产 = 写目标）"]
    EXT --> HYM["run_hymt3_translation<br/>（见模型自愈链）"]
    HYM --> CAT2["LocalizationCatalog"]
    CAT --> APPLY["apply_translations<br/>控制码保护 · JSON 结构与命令码不变"]
    CAT2 --> APPLY
    APPLY --> LINES{"译文行数 = 原文行数？"}
    LINES -->|"否"| KEEP["保留原文<br/>写修复记录"]
    LINES -->|"是"| WRITE["写回 data/*.json"]
    WRITE --> FONT["ensure_glyph_coverage<br/>hymt3 路线在本地化内完成<br/>workbook 路线由流水线补跑"]
    FONT --> COV{"游戏字体已覆盖？"}
    COV -->|"是"| BUILD["打包 → APK"]
    COV -->|"否"| FD["字体下载链（见自愈清单）"]
    FD --> BUILD
```

## 三、QLIE / CrySirror 运行时

```mermaid
flowchart TD
    Q["run_crysirror_pipeline"] --> DRY{"dry-run？"}
    DRY -->|"是"| DP["plan_localization + dry-run 门<br/>stage（被门拦时 localize=false）"]
    DRY -->|"否"| GATE["plan_localization<br/>先于 Android 工具链检查"]
    GATE --> STAGE["stage_crysirror_game<br/>复制游戏到暂存目录"]
    STAGE --> ROUTE{"plan.route"}
    ROUTE -->|"none"| BUILD["原生构建 → APK"]
    ROUTE -->|"workbook"| CAT["对照表 → LocalizationCatalog<br/>无表不会走到这里"]
    ROUTE -->|"hymt3"| EXT["适配器抽取剧本行<br/>跳过 ^ 命令 / @@ 标签 / 非 CJK 行"]
    EXT --> HYMT["run_hymt3_translation<br/>config 全键生效（与 RPGM 路线同源）"]
    HYMT --> CAT2["LocalizationCatalog"]
    CAT --> APPLY["适配器 apply<br/>写覆盖包 dataN.pack<br/>记录 matched / changed"]
    CAT2 --> APPLY
    APPLY --> BUILD
```

## 四、本地模型自愈链（hymt3 路线共用）

```mermaid
flowchart LR
    ROWS["待译行 rows"] --> KEY["content_cache_key<br/>内容哈希（与文件名无关）"]
    KEY --> CACHE{"缓存已覆盖全部 rows？"}
    CACHE -->|"是"| OUT["直接返回译文"]
    CACHE -->|"否"| CHAIN["ensure_model_chain"]
    CHAIN --> LOCAL{"本地模型存在？"}
    LOCAL -->|"是"| SERVER
    LOCAL -->|"否"| MS["ModelScope"]
    MS -->|"失败"| HF["HuggingFace"]
    MS --> VER["逐源大小校验<br/>可用空间 ≥ 2 倍模型"]
    HF --> VER
    VER --> SERVER["llama-server :18080<br/>或 config 指定 server"]
    SERVER --> AUTO["并发评估：w vs w/2<br/>按行/秒取优，平局取小<br/>probe 异常回基线"]
    AUTO --> TR["有界流式批处理<br/>标签/占位符/自评泄露/目标语脚本门控 · 尊重模型输出"]
    TR --> WJ["首批即原子流式写缓存 JSON<br/>实时进度 · 中断可续跑"]
    WJ --> OUT
```

## 五、导出对照表模板

```mermaid
flowchart TD
    E["--export-workbook PATH"] --> SHORT["短路：不检查 Android 工具链"]
    SHORT --> RPG{"RPG Maker MV/MZ？"}
    RPG -->|"否"| ER["具名拒绝"]
    RPG -->|"是"| INSIDE{"目标在游戏目录内？"}
    INSIDE -->|"是"| ER2["具名拒绝<br/>空模板会被下次运行当成对照表"]
    INSIDE -->|"否"| EXT["从游戏目录只读抽取<br/>（不是已翻译的暂存副本）"]
    EXT --> W["写模板：原文填好、译文留空"]
```

## 六、自愈与容错清单

| 环节 | 回退链 | 全败行为 | 代码锚 |
|---|---|---|---|
| 模型下载 | 本地缓存 → ModelScope → HuggingFace（逐源大小校验，空间 ≥ 2×） | 具名错误，提示配置 `model_url` / 检查网络 | `hymt3_settings.ensure_model_chain` |
| 字体 | 游戏字体 cmap → jsdelivr(noto-cjk) → raw.githubusercontent → fontsource（下载后 cmap 复验） | 系统字体 + 修复记录 | `font_fallback.ensure_glyph_coverage` |
| 对照表发现 | 递归发现；子目录查表头；全空模板不候选；并列取浅 | 无表 = 不翻译（auto）；显式 workbook 则具名拒绝 | `workbook_template.find_workbook`、`plan_localization` |
| 翻译行抽取 | RPGM `data/*.json`；QLIE 剧本行（跳过 `^`/`@@`/反斜杠命令/非 CJK，`^select` 取选项列表）；WillPlus WS2 V3 消息/人名/选项；KiriKiri KAG 消息行与 name/hint 属性 | dry-run 报 0 条并提示；实际无命中由适配器具名拒绝 | `localization_adapters`、`krkr_localization.extract_units` |
| 空白译文 | 视为未翻译，跳过并记修复 | 原文保持 | `localize_webview_assets` |
| 行数不符 | 保留原文 + 修复记录 | 该条不翻译，其余继续 | `rpgm_localization.apply_table` |
| 表回写 | 按 key 定位并校验 source；选项数/行数不符同样拒绝；WillPlus 同时重映射跳转地址 | 该条保留原文并记修复，不静默写错行 | `apply_table`（rpgm / qlie / willplus） |
| 隧道编码 | WillPlus 目标字 CP932 不可表示时按 VNTextPatch 规则分配隧道码并写 `sjis_ext.bin`；运行时按同一表解码 | 上限或代理字符具名拒绝 | `willplus_localization.SjisTunnel` |
| 并发数 | w vs w/2 试跑取优，平局取小 | probe 异常回基线 | `hymt3_settings.autotune_workers` |
| 模型自评泄漏与护栏 | 全目标语统一校验非空、标记/占位符、按引擎语义的换行护栏（`rpgm` 严格等行数，其余单串折行/单行引擎禁止超出原文换行数；首尾外框换行保护）、`think_leak.detect` 自评泄露、`hymt3_output_sane` 提示语泄露与基于目标语允许书写系统的非目标语脚本未译残留（`foreign_script`，由 `localization_table.has_foreign_script` 单点定义）；移除语义/语气正则、源语言专属规则与后置强制改写，尊重模型输出 | 失败译文带词段级原因作为负例进入 负例修正 → 按根因分流（持续非目标语脚本残留由同模型在源语言无关的原文语境下自译词段并经官方术语模板软引导重翻、泄露或等行换行失败走 Delimiters/`[n]` 洁净重翻、其余走二次累积负例）→ 单条结构化终局重试（放松采样，尾批携累积负例跳过多余批翻最多回炉 `HYMT3_MAX_RECOVERY_PASSES`=2 轮）；全败仅内存保留原文、不写持久化缓存 | `localization_adapters.requires_exact_newlines`、`localization_table.has_foreign_script`、`think_leak.detect`、`hymt3_validation_issues`、`hymt3_acceptable` |
| 流式批处理与落盘 | 有界在途批次窗口（`max(workers*2, 2)`）完成单批翻译与校验即刻收割（整批异常先折半再退单条）；首批完成及每满 `HYMT3_CACHE_FLUSH_ITEMS`（100）条经 `write_json_atomic` 原子落盘并输出速率进度 | 中断退出前自动保护性刷盘已完批次；磁盘缓存只存已通过校验译文，重跑时自动复验并剔除旧缓存中未译/损坏条目重排 | `prepare_hymt3_catalog`、`write_json_atomic` |
| 术语自举 | 仅提取说话人标签 `【…】` 交模型译出并原样保留，标签与清洗候选请求均附按剧情先后顺序排列的至多 3 条出现上下文（单标签失败回退原标签，无硬编码词表/称谓/停用表）；词频层叠加纯数学重复退化过滤、单邻锁死/自延展截断片过滤与大语料均匀边缘抑制；清洗层附加基于目标语主书写系统（`TARGET_PRIMARY_SCRIPTS`）的正交性护栏，丢弃罗马音音译与残留回显；`glossary.build` 清洗抛错时在内部捕获、**保留已得的标签层术语**、记 `meta['cleaning_failed']=True`，并由外层写 `[remediation] hymt3 glossary cleaning failed ...`；若 `glossary.build` 自身意外抛错则外层捕获、写 `[remediation] hymt3 glossary bootstrap failed ...` 并降级为显式术语 | 继续翻译并写修复记录（不静默）；`meta` 的 `raw_candidates`/`filtered_candidates`/`kept` 区分"没找到"与"全被筛掉" | `glossary.build`、`term_contexts`、`clean_with_model`、`_is_degenerate_repetition`、`_is_boundary_locked_fragment`、`_is_valid_cleaned_target`、`hymt3_label_prompt`、`prepare_hymt3_catalog` |
| 术语注入 | 主批按本批相关**结构化专名**注入（≤40 条），且第 5 条换行约束仅在批次实际含 `\n` 时按需注入；单句重试与负例修复同样按本句相关性过滤注入（≤40 条）；术语仅作提示词软引导，不做后置强制改写 | 不相关术语不占提示；纯单行批次不受多余多行换行规则干扰 | `hymt3_structured_prompt`、`_relevant_terms_text` |
| 缓存身份 | 行内容 + 显式术语 + 模型 + 目标语言 + 枢纽 + 术语管线身份 `glossary.CACHE_IDENTITY`（当前 `glossary=hybrid-v5`）+ 翻译管线版本 `HYMT3_PIPELINE_VERSION`（当前 `hy-mt3-single-v4`，两处入口共用同一常量） | 切换任一维度即换缓存；身份升级后键落到新路径，旧 `glossary=hybrid-v2` / `glossary=hybrid-v3` / `glossary=hybrid-v4` / `hy-mt3-single-v2` / `hy-mt3-single-v3` 缓存文件保持原样不被覆盖 | `run_hymt3_translation`、`prepare_hymt3_catalog` |
| 小语种 | `hymt3.pivot_language`：源 → 枢纽 → 目标两趟结构化翻译 | 批长不符整批重试；无效语言按名拒绝 | `prepare_hymt3_catalog` |
| dry-run | 只报告路线与条数 | 不下载模型、不启动翻译 | `gate_dry_run_localization` |

## 七、默认与配置（`~/.pc2android/config.json`）

优先级：**旗标 > 配置文件 > 自动推荐**。

| 配置键 | 类型 | 作用 | 缺省 |
|---|---|---|---|
| `hymt3.localization_source` | `auto` / `none` / `workbook` / `hymt3` | 翻译路线 | `auto` |
| `hymt3.target_language` | 字符串 | 目标语言（CLI 目前仅开放 `zh-Hans`；`en` 为实验性，同样启用格式/泄露与目标语脚本护栏） | `zh-Hans` |
| `hymt3.model` | 字符串 | 模型文件路径 | `~/.pc2android/hymt3/Hy-MT3-1.8B-Q4_K_M.gguf` |
| `hymt3.model_url` | 字符串 | 自定义下载地址（优先于内置链） | 内置双源链 |
| `hymt3.server` | 字符串 | 复用已有 llama-server 地址 | 自动启动本地 server |
| `hymt3.cache` | 字符串 | 翻译缓存 JSON 路径 | 由条目内容哈希推导（身份含 `glossary.CACHE_IDENTITY`，见第六节缓存身份行） |
| `hymt3.workers` | 整数 | 翻译并发数 | 自动评估 |
| `hymt3.limit` | 整数 | 只翻前 N 条（调试） | 全量 |
| `hymt3.pivot_language` | 字符串 | 枢纽语言（小语种两趟翻译，实验性） | 空（直译） |
| `toolchain.sdk` / `toolchain.java_home` / `toolchain.gradle` | 字符串 | Android 工具链路径 | 自动探测/安装 |

配置缺省或损坏时按空设置处理并写修复记录；未知键、类型不符、枚举越界同样记修复后忽略。

## 八、代码锚点

| 函数 | 位置 | 职责 |
|---|---|---|
| `plan_localization` | `skills/pc2android/scripts/pc2android.py` | 路线判定（零网络），dry-run 与实跑同源 |
| `gate_dry_run_localization` | 同上 | dry-run 只报告，不下载不翻译 |
| `run_hymt3_translation` | 同上 | 每次调用重新解析 settings；模型链、并发评估、缓存 |
| `prepare_hymt3_catalog` | 同上 | llama-server、术语表、有界流式批处理、首批即原子落盘与实时进度 |
| `localize_webview_assets` | 同上 | WebView 暂存资产翻译（workbook / hymt3 共用，经 RPGM 适配器） |
| `stage_crysirror_game` | 同上 | CrySirror 暂存与 pack 本地化（先过 plan 门，经适配器 apply） |
| `adapter_for` | `skills/pc2android/scripts/localization_adapters.py` | 引擎适配器注册表：extract / apply / post_apply 与 hymt3 能力 |
| `LocalizationTable` / `read_table` / `write_table` / `find_table` | `skills/pc2android/scripts/localization_table.py` | 标准表模型、TSV 交换与发现 |
| `extract_units` / `apply_table` | `rpgm_localization.py`、`qlie_localization.py` | 键化抽取与按 key 回写（source 校验） |
| `find_workbook` | `skills/pc2android/scripts/workbook_template.py` | 对照表递归发现与排序 |
| `extract_texts` / `apply_translations` | `skills/pc2android/scripts/rpgm_localization.py` | MV/MZ 文本抽取与回写（控制码保护、行数守卫） |
| `extract_texts` | `skills/pc2android/scripts/qlie_localization.py` | QLIE 剧本可译行抽取（命令/标签/CJK 过滤，`^select` 选项） |
| `ensure_glyph_coverage` | `skills/pc2android/scripts/font_fallback.py` | 字形覆盖检测、字体下载与注入 |
| `load_settings` / `resolve_settings` / `ensure_model_chain` / `autotune_workers` | `skills/pc2android/scripts/hymt3_settings.py` | 配置优先级与自愈链 |
| `detect` | `skills/pc2android/scripts/think_leak.py` | 模型自评泄漏检测（分级打分 + 源文反查） |
| `frequency_candidates` / `term_contexts` / `clean_with_model` / `build` | `skills/pc2android/scripts/glossary.py` | 术语策略：说话人标签层 / 纯本地特异性候选（单字基线 + 2–14 字符切分 + 四维筛选）/ 按剧情先后顺序附上下文的分批结构化清洗（带上下文每 10 条分块、schema `maxItems` 与 `source` 去重）；清洗失败保留标签层（见 [术语策略与评估](glossary-strategy.md)） |
| `glossary_eval` | `skills/pc2android/scripts/glossary_eval.py` | 仓外金标的分层指标评估工具（候选召回/精度 `candidate_precision`、长词统计 `long_candidates`、清洗精度、译名准确率） |
| `load_workbook_terms` | `skills/pc2android/scripts/pc2android.py` | 对照表可选术语列读取 |
| `PipelineState` | `skills/pc2android/scripts/pipeline_state.py` | 构建阶段断点（见 [构建阶段断点](build-checkpoints.md)） |
| `build_options` | `skills/pc2android/scripts/studio_options.py` | Studio 选项目录（后端驱动的唯一判定处） |

## 九、构建阶段断点与产物

翻译只解决文本；构建的昂贵阶段（Rust 原生库、Gradle、暂存）由阶段断点承接：同一游戏与选项再次运行会跳过已完成的阶段，失败后从第一处缺失继续，`--fresh` 强制重建。判定与状态结构见 [构建阶段断点](build-checkpoints.md)；翻译后的真机观感检查见 [翻译 LQA 清单](translation-lqa.md)。

构建结束会把填好的标准表写到 `<输出目录>/<name>.table.tsv`（`[table] wrote …`），用于追踪与自动化反馈：若上游自动化把该表放回游戏树，下一次运行会按 key 覆盖回填；流程本身不包含人工步骤。术语自举策略与实测指标见 [术语策略与评估](glossary-strategy.md)。
