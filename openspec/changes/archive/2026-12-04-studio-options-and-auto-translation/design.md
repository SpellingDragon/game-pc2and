# Design: studio-options-and-auto-translation

## D1 决策表

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 选项如何到界面 | 后端在 `--studio-inspect` 响应里返回**按本次游戏解析完**的 `options`，界面按目录生成控件 | 单一真相；条件（引擎/对照表）留在后端；CLI、Studio、未来 GUI 共用同一规则 | 解析 `--help` 文本（格式非契约、无类型/默认/条件）；界面硬编码（现状，三处手写重复） |
| 契约版本 | 停在 1，`options`/`backend_version` 为可选字段，靠"存在与否"协商 | 严格相等的 `check_contract` 下升版会双向中断旧 Studio/旧后端 | 升 2（不兼容）；新命令 `--studio-options`（旧后端 argparse 退出 2，需靶 exit code 探测，多一层脆弱间接） |
| 默认语义 | 不指定即推荐默认：翻译 `auto`（有表即翻、无表不翻）、目标语言 `zh-Hans`、模型/并发/缓存自动 | 用户裁决 S2/S3；最大化自动 | 暴露全部 20 个旗标（细节外泄） |
| 细节载体 | `~/.pc2android/config.json`，优先级 旗标 > 配置 > 自动 | 用户裁决；CLI 旗标保留给脚本/Agent | 只用旗标（扁平暴露）；只用环境变量（不可发现） |
| workers | 无配置时试跑 w 与 w/2 取优，固定平局取小，评估异常回基线 | 现默认 60% 核数无依据；试跑行进缓存不浪费 | 固定 60%（无评估）；暴露给用户（细节外泄） |
| 模型源 | 缓存命中（大小校验通过）即返回；否则 ModelScope → HuggingFace，每源校验大小，全败 fail-closed | 用户裁决（国内可达性）；自愈不等于吞失败 | 单源 HF（现状，国内常失败） |
| RPGM 翻译落点 | WebView 流水线暂存资产 `.android-port-work/.../assets/data/*.json` 原位回写 | 构建前已暂存，原始游戏目录零改写 | 运行时翻译层（既有禁面）；改原游戏目录（破坏用户数据） |
| 对照表来源 | 递归发现（排除隐藏/后端目录，根目录优先）；无表时从适配器抽取原文生成模板或内存行 | 用户裁决"实现缺陷"；抽取能力已存在于 QLIE，RPGM 新增 | 只支持外部 Excel（现状） |
| 字体 | fontTools 做码点覆盖检测；有缺口才下载思源黑体（jsdelivr gh → raw.githubusercontent → fontsource 子集），下载后复验再注入；全败走系统逐字回退并记录 | 用户裁决；Android 自带 Noto Sans CJK 逐字回退是真实兜底；无缺口不下载 | 永远注入（无谓体积）；不处理（日文字体钉死时简体缺字） |
| 版本标签 | inspect 加法返回 `backend_version`，Studio **三处**可见标签（侧栏/环境页/关于页）运行时填充 | 消除第二真相（硬编码 2.4.0） | 只改字面量（下次再漂移） |

## D2 域表

| 域 | 边界（产出） | 依赖 | 被依赖 | 文件簇 |
|---|---|---|---|---|
| 00-catalog | 选项目录模块、inspect 接线、Launch.py 消费/回退、Studio.ps1 动态控件与历史映射、作弊范围、真机清单 | 无 | 01/02（hymt3 choice 的引擎条件读 D6 常数） | `scripts/studio_options.py`、`desktop/Launch.py`、`desktop/Studio.ps1`、`desktop/tests/test_adapter_options.py`、`tests/test_studio_options_symptom.py`、`tests/test_studio_options_catalog.py`、`tests/assert_studio_symptom_red.py`、`tests/test_cheat_scope.py`、`tests/test_studio_ui_contract.py`、`openspec/changes/studio-options-and-auto-translation/acceptance/device-checklist.md`（一级 acceptance 全路径，与 00.7 叶行、DOD D10 一致） |
| 01-defaults | 配置文件与优先级、模型链、自动评估、语言门控模块、依赖接线、CLI 身份缺省推导 | D6 常数 | 02（hymt3 行来源接口） | `scripts/hymt3_settings.py`、`requirements.txt`、`desktop/build.py`、`tests/test_settings_precedence.py`、`tests/test_hymt3_model_sources.py`、`tests/test_hymt3_autotune.py`、`tests/test_hymt3_language_gating.py`、`tests/test_localization_defaults.py`、`tests/test_dependency_wiring.py`、`tests/test_build_wheel.py`、`tests/test_cli_identity_defaults.py` |
| 02-rpgm-translation | 对照表发现/模板、RPGM 适配器、字体自愈 | D6 常数 | 00（`workbook` 元数据由 `find_workbook` 供数） | `scripts/workbook_template.py`、`scripts/rpgm_localization.py`、`scripts/font_fallback.py`、`tests/fixtures_rpgm.py`、`tests/test_workbook_template.py`、`tests/test_rpgm_localization.py`、`tests/test_font_fallback.py` |
| 03-docs | README 中英、宣传图与 HTML 源、SKILL、desktop/README、CHANGELOG、VERSION | 00/01/02 实现 | 无 | `README.md`、`README.zh-CN.md`、`docs/images/**`、`skills/pc2android/{SKILL.md,CHANGELOG.md}`、`desktop/README.md`、`desktop/VERSION`、`tests/test_release_docs.py` |

共享面：`skills/pc2android/scripts/pc2android.py` 三域都要碰（00 inspect 接线与作弊警告；01 parse_args/dry-run/提示词/校验；02 WebView 流水线接线与缓存键）。按 D4 第 2 条单写。

## D3 波次表

波次=汇报分组；解锁=依赖入 main（不是整波等待，R3）。

| 波 | 内容 | 解锁条件 |
|---|---|---|
| W1 | 00.1 症状直译锚首日红 → 00.2/00.3 麻雀切片（目录 + Launch.py 映射）→ S1/S5 锚绿 | 无（Ω 亲做） |
| W2 | 单 A：01.1–01.3、01.8 ∥ 单 B：02.1–02.4 ∥ 单 C：00.4、00.6–00.8 | D6 冻结 ∧ W1 启动门 |
| W3 | 接线单：00.5、01.4–01.7、02.5–02.6（`pc2android.py` 单写） | W2 全部回收 |
| W4 | 单 D：03.1–03.4 | W3 接线完成（文档描述与实现一致） |
| W5 | 收尾 F1–F4 | 各域叶完成 |

风险前置：最大未知数是 WPF 动态控件（无法本机验证）——W2 单 C 首叶即产出文本契约测试 + 真机清单，失败有回退（回退硬编码控件）且不阻他域。第二未知数是 HYMT3 评估的非确定性——以假翻译器/假时钟在 W2 单 A 首叶钉死。

## D4 合并规则

1. 同文件必合单，异簇全并发（R21/R28）；文件簇见 D2。
2. `pc2android.py` 只由接线单（W3）单写；W1 的 inspect 接线由 Ω 亲做并入；域代理 ⊘ 改他域文件与共享面。
3. 每叶收尾前本模块 import 绿（`python3 -m py_compile`）；波内集成验证 = `python3 -m unittest discover -s tests -v` + `python3 -m unittest discover -s desktop/tests -v`（R9/R21）。
4. 追认不得缩小原验收面；缩水=重开（R29）。
5. 三锚随叶行冻结；改锚=重开叶（R29）。
6. 契约加法规则：版本号只在改/删既有字段语义时升；新增可选字段靠存在与否协商（写入 desktop/README 契约节）。

## D5 三级验收

| 级 | 判据 | 凭据 |
|---|---|---|
| 叶级 | 每叶 `验证：` 命令 exit 0（唯一判据，R5） | 命令输出原文 ⊢ |
| 域级 | ⚙closure 通过 + 域测试绿 + 负向锚具名在场；**判定时点＝该域全部叶（含 W3 接线叶 00.5/01.4–01.6/02.5）回收后**；波次回收只要求 closure 已跑并如实回填，⊘ 要求波次时点 closure 全绿（r9 F1） | closure.tsv + 测试日志 |
| 顶级 | ⚙review/claims/verify 全绿；症状直译锚红→绿双证据（R33）；回滚本变更该锚必红；全量 unittest + desktop/tests 绿；真机清单在档（不实跑） | round-N.md + 测试日志 + 清单 |

## D6 接口常数（R22 冻结，各代理以此为准，不等彼此产物）

- `studio_options.py`：`build_options(info: dict) -> list[dict]`；选项 id 集合 `OPTION_IDS = ('dry_run', 'keep_work', 'cheat', 'localization', 'target_lang')`；`flag_for(option_id) -> str`；默认值常数 `DEFAULT_LOCALIZATION = 'auto'`、`DEFAULT_TARGET_LANGUAGE = 'zh-Hans'`（唯一归属本模块，`hymt3_settings` 从这里导入，⊘ 双真相）。`cheat` 出现条件 `engine in ('rmmv', 'rmmz', 'nwjs', 'electron')`；翻译组（`localization` + `target_lang`）出现条件 = 引擎有翻译适配器 ≔ `engine in ('rmmv', 'rmmz')` ∨ (`engine == 'crysirror'` ∧ `info['qlie']`)，**与有无对照表无关**（F6 裁决：无表也可开本地模型翻译；`auto` 语义随表：有表即翻、无表不翻；**F6 落地范围**：RPG Maker 无表时从游戏文本抽取供模型，QLIE 不从游戏包抽取文本单元、无表时实跑具名要求对照表（dry-run 报 0 条），W4 的 SKILL/README 须如实标注，QLIE 文本抽取归后续变更——round-11 observations 3）；`localization` 的 choices 恒含 `auto/none/hymt3`；`workbook`（`{path, entries}`）仅在有表时附带；`target_lang` 的 `requires = {'localization': 'hymt3'}`。校验不在后端：适配层按目录数据通用校验（desktop/README 契约纪律——Launch.py 不得 import 后端模块）。
- `pc2android.py::studio_inspect` 载荷新增 `options`（list）、`backend_version`（str）、`workbook`（dict 或 null：`path`, `entries`）、`qlie`（bool）共**四字段**；`contract` 仍为 1。W1 的 `workbook` 由根目录候选（`studio_workbook_info`）供数，W3 换成 `workbook_template.find_workbook`（递归），形状不变。
- `desktop/Launch.py`：`option_catalog(payload) -> list`（无 `options` 回退 `LEGACY_OPTIONS = ('keep_work', 'dry_run', 'cheat')`）；`validate_selection(options, selection) -> dict`（未知 id / 类型不符 / 取值不在 choices 抛 ValueError，消息含 id）；`build_flags_from_options(payload, selection) -> list[str]`（bool 真→旗标；choice 非 空 且 ≠ 默认→旗标+值）；`split_studio_options(argv) -> (flags, selection)`——Studio.ps1 以 `--studio-options <json>` 传选择（UI→适配层的唯一值通道），旧 Studio.ps1 继续传原始旗标（回退零 diff）。
- `hymt3_settings.py`：`load_settings(home=None) -> dict`；`resolve_settings(args, settings) -> dict`（旗标 > 配置 > 自动，返回键 `model, server, cache, workers, limit, model_url, target_language, localization_source`）。**home 调用时解析**（`PC2ANDROID_HOME` env 或 `~/.pc2android`），`--hymt3-model`/`--hymt3-cache` 默认 sentinel `None` 由 `resolve_settings` 在调用时补齐（F2：⊘ import 时常量；测试 patch 环境即生效，缓存不写真实目录）。`CONFIG_FILE_NAME = 'config.json'`；`MODEL_SOURCES`（首项 ModelScope `https://modelscope.cn/models/Tencent-Hunyuan/Hy-MT3-1.8B-GGUF/resolve/master/Hy-MT3-1.8B-Q4_K_M.gguf`，次项 HuggingFace）；`HYMT3_MODEL_SIZE = 1348432160`；`ensure_model_chain(destination, sources, *, free_bytes=None, downloader=None) -> Path`（`downloader` 是 **curl 层**替身，大小校验对所有来源生效，`HYMT3_MODEL_SIZE` 不符即该源失败并换源）；`autotune_workers(probe, baseline, *, budget_s=60.0, clock=time.monotonic) -> int`（`probe(workers) -> float` 返回行/秒，平局取小，异常回基线）。
- `workbook_template.py`：`find_workbook(source) -> tuple[Path, dict] | None`（递归；排除隐藏目录、`.android-port-work`、后端工作目录；按**非空译文**条目数最多者优先、相同时优先根目录；全空表（如 `--export-workbook` 模板）不算候选——round-11 F3 / r12 ③）；`write_workbook_template(path, rows) -> Path`（表头 `原文`/`译文`，纯 zip+xml）；`content_cache_key(rows) -> str`；`rows_from_scripts(scripts: dict) -> list[str]`。
- `rpgm_localization.py`：`extract_texts(assets) -> dict[str, list[str]]`（键为相对 `assets` 的 data JSON 路径）；`apply_translations(assets, catalog) -> dict`（报告键与 localization-core 既有键集一致：`engine='rpgm'`、`scripts_total, matched, multiline, unmatched, override_path, original_unchanged=True, encoding='utf-8'`）。
- `font_fallback.py`：`ensure_glyph_coverage(assets, text, *, downloader=None) -> dict`（键 `covered, missing, font_path, injected, fallback, notes`）；`FONT_FAMILY = 'PC2A Source Han Sans'`；`FONT_SOURCES` 首项 jsdelivr gh `notofonts/noto-cjk@main/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf`，次项 raw.githubusercontent.com 同路径，末项 fontsource 简体子集。
- CLI：`--name`/`--application-id` 可选（默认 `None`）——缺省时在 `parse_args` 内推导：`--name` 取 `derive_identity(source)`，`--application-id` 取 `_application_id_from_name(name)`（显式 name 时包名跟随显式 name）；显式值原样保留且仍过包名校验；推导结果以 `[identity]` 行写 stderr（S8，01.9）；`--localization-source` choices `auto|none|workbook|hymt3`，默认 `auto`；`--target-language` 默认 `zh-Hans`，CLI choices 首版仅 `zh-Hans`；`--export-workbook PATH`。**提示词层已知语言集 = {zh-Hans, en}**（en 仅提示词/实验层，校验按语言门控）；未知语言（如 klingon）在提示词层与 CLI 两层均拒绝。
- `pc2android.py` 编排入口（症状锚依赖，W3 接线单产出）：`parse_args(argv=None)`（F3：可传入 argv，缺省 `sys.argv[1:]`）；`plan_localization(source, args) -> dict`（键 `route ∈ {none, workbook, hymt3}`、`workbook`、`rows`）；`run_hymt3_translation(source, rows, args, *, translator=None, downloader=None, probe=None) -> dict`（键 `translations, cache, workers, target_language, model`；**设置在调用时按当前 env 重新 `hymt3_settings.resolve_settings`**（⊘ 复用 parse 期结果——症状锚在 patch `PC2ANDROID_HOME` 之前调 `parse_args`，复用会读到真实 `~/.pc2android/config.json`，使 `target_language` 断言依赖本机配置）；`downloader` 注入时**整体替换 `ensure_model_chain`**（F1：编排层替身免大小校验；链自身的大小校验由链级测试覆盖），`translator`/`probe` 为测试替身；`prepare_hymt3_catalog` 经此进入）；`localize_webview_assets(assets, args, info=None) -> dict`（02 域）。**dry-run 门只在 `run_pipeline`/`plan_localization` 层**（F3：dry-run 下不下载不翻译、只报告；`run_hymt3_translation`/`localize_webview_assets` 本身不设门，对照表回写暂存资产沿用 HEAD 既有行为）。`pc2android.py` 引用新模块一律**模块限定调用**（`import hymt3_settings` + `hymt3_settings.xxx`），保证测试可 patch 同一模块对象（观察项：⊘ 名字直引造成游离替身）。
- 症状直译锚（α⁺）：`tests/test_studio_options_symptom.py`，命令 `python3 -m unittest tests.test_studio_options_symptom -v`；六个冻结测试名：`test_user_sees_only_applicable_options`、`test_no_option_means_recommended_default`、`test_enabled_translation_runs_automatically`、`test_rpgm_game_gets_translated_end_to_end`、`test_legacy_backend_without_options_still_works`、`test_readme_documents_windows_gui`。
- 负锚（α⁻，具名）：`test_unknown_option_id_rejected`、`test_legacy_backend_malformed_options_rejected`、`test_dry_run_never_translates_or_downloads`、`test_model_chain_all_sources_failing_fails_closed`、`test_autotune_probe_error_returns_baseline`、`test_rpgm_line_count_mismatch_falls_back_to_source`、`test_font_download_failure_falls_back_to_system_font`、`test_workbook_recursive_discovery_skips_hidden_and_work_dirs`。
- 消费者锚（αᶜ）：`pc2android.py::studio_inspect` 调 `studio_options.build_options`；`desktop/Launch.py` 构建路径调 `build_flags_from_options`；`pc2android.py::parse_args` 调 `hymt3_settings.resolve_settings`；`pc2android.py` WebView 流水线调 `rpgm_localization.apply_translations` 后调 `font_fallback.ensure_glyph_coverage`。

## D7 禁止与非目标

- ⊘ 升契约版本；⊘ 改 `localization-core` 既有条款；⊘ 改原游戏目录任何文件；⊘ 运行时翻译层；⊘ 删除既有 CLI 旗标。
- ⊘ 以 ⚙ 绿宣称语义正确（⚙ 只判结构/字面）。
- ⊘ 为 WPF 动态控件写"本地验证通过"（本机无 Windows）。

## D9 对标（c6，当期实查）

| 项 | 先进工作 / 事实 | 要点 | 采纳 |
|---|---|---|---|
| 模型分发 | ModelScope `Tencent-Hunyuan/Hy-MT3-1.8B-GGUF`（2026-11 上架，含 Q4_K_M 1,348,432,160 B 与 Q8_0），直链 200 | 国内可达；HF 同名仓库为国际源 | 采纳为首选源（用户裁决），HF 备源 |
| 字体 | notofonts/noto-cjk `SubsetOTF/SC/NotoSansSC-Regular.otf`（8,331,336 B，OFL）；fontsource 简体子集 woff2 仅 1.1 MB（覆盖不全） | 思源黑体 = Noto Sans CJK，中文汉化事实标准 | 采纳完整 OTF 为首选，fontsource 子集仅末位兜底 |
| TyranoScript 字体惯例 | 官方教程：字体放 `data/font`（ttf/woff/eot/svg），Game Settings > Font Style 全局应用；未点名默认字体 | 机制参照：Web 字体 + 全局字体栈 | 采纳"字体栈前置"注入方式；默认字体取用户裁决的思源黑体 |
| 选项目录 | argparse `--help` 文本解析（无类型/默认/条件/本地化标签） | 非稳定契约 | 不采纳；改用结构化 `options` 字段 |

## D8 症状溯源表（R34：每叶追到一条原话）

| 叶 | 溯源 |
|---|---|
| 00.1–00.4、00.6 | S1（界面自然适配）、S5（不兼容变更太严重） |
| 00.5 | S1（`--cheat` 范围表述不正确，用户追问） |
| 00.7 | S6（win64 UI 需真机可验） |
| 00.8 | S2（细节走配置文件，需可发现的入口） |
| 01.1、01.3、01.4、01.8 | S2（不指定即默认；模型参数走配置文件、无配置自动评估） |
| 01.9 | S8（`--name`/`--application-id` 无默认值；允许自动推导——用户 2026-12-04 W3 执行期追加） |
| 01.10、02.8 | S2/S3/S4 与 D1（settings 消费、路线单一真相、空译文保护、autotune 生产接线——W3 测试侧 2026-12-04 上报的接线缺口回写） |
| 01.2、01.7 | S7（自愈）、模型下载优先 ModelScope（用户裁决） |
| 01.5 | 翻译目标语言默认中文可配置（用户 2026-12-03 原话裁决；r4 审者输入未含此条，补注） |
| 01.6 | S3（开启翻译自动执行；默认不翻不下载） |
| 02.1 | S4（对照表无法自给是实现缺陷）、递归发现（用户裁决） |
| 02.2–02.3、02.5 | S4（RPGM 也能自动翻译） |
| 02.7 | S4（RPGM 也能自动翻译——W2b 上报控制码表大小写错误，Ω 按 RPG Maker MZ/MV 官方帮助「Messages」页取证后立叶回写；经 02.2 间接溯源） |
| 02.4、02.6 | 缺字体识别到就下、失败用默认字体（用户裁决）、思源黑体默认（用户裁决） |
| 03.1–03.2 | S6（README 与宣传图） |
| 03.3–03.4 | S5/S7（文档随代码走；版本标签随实现更新） |
