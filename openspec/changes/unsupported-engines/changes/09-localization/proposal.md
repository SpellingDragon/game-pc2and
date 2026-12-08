# Proposal: 09-localization（五引擎翻译面本地化适配器：抽取契约、运行时覆盖产物与硬门验收）

## 边界与依赖

- 依赖：owner 裁定（2026-12-08，直接采信）——真机交付验收口径见 `skills/pc2android/README.md`「验收与证据/交付门槛」：控制面/菜单面/**翻译面**/游玩深度（跨一场景）；**翻译面为硬门、不可豁免**，须先建五引擎（Aoi/AGS、Pasture/cabi、SRPG Studio、Artemis、Bishop/BSXX）本地化适配器再验收（ORCHESTRATION W5-L10N1/W5-EV13）。管线依赖：`skills/pc2android/scripts/{localization_adapters.py,localization_table.py,pc2android.py}` 既有架构（`EngineAdapter(name, extract, apply, post_apply)`；TSV 标准表 `key/source/target/context/terms`；`--export-table`/`--localization-source auto|workbook|hymt3`；语言门）与五引擎文本承载取证（各域文档，D2 逐条引用）：`openspec/changes/unsupported-engines/changes/03-aoi-adapter/{design.md,tasks.md}`（03.13 文本任务、03.11 标题任务）、`changes/08-prison-adapter/{design.md}`（08.15/08.18a 文本载体、08.14 标题位图、08.16 DATA 屏池段标签）、`changes/06-srpgstudio-adapter/{design.md}`（06.10 textUI、06.11a project 文本）+ CrySirror `docs/native-api/srpgstudio.md`、`changes/07-artemis-adapter/design.md` + `docs/native-api/artemis.md`、`changes/02-bishop-adapter/{design.md}` + `docs/native-api/bishop.md`。共享面依赖（仅 09.2a）：CrySirror 共享 text/runtime 的 TextRun 提交汇合点（`crates/crysirror-runtime/src/runtime.rs::submit`，集成树实测 line 1822）与宿主 `Options`/`Status`（`crates/crysirror-desktop/src/app/embedded.rs`）；该扩展须按 ADR 0105 在所属 crate 落 SATD 记录并由 Ω 裁决后另派，**不在本域自行改共享 API**。实现依赖（前人）：无新增外部参考；五引擎格式取证已由各域完成，本域只做只读抽取的 Python 移植与交叉读复核。
- 被依赖方：05-integration（D11 交付路径的翻译面；`tests/test_delivery_path.py` 的步法合并与证据面）；后续任何以「可交付」为名义的五引擎构建。
- 接口面：`localization_adapters.adapter_for(engine='crysirror', ..., localization_engine=<aoi|pasture|srpgstudio|artemis|bishop>)` 五引擎分支；抽取模块统一 `extract_units(game_root) -> [(key, source)]`（只读、确定性、失败具名）；标准表 key 前缀 `aoi:`/`pasture:`/`srpgstudio:`/`artemis:`/`bishop:`；运行时覆盖产物 `pc2android-l10n.tsv`（与标准表同列，另加 `build` 列，`#` 注释禁用；UTF-8，无 JSON）；共享加载入口 `Options.translation: Option<PathBuf>` 与 `Status.translation{matched,missed,missing_glyphs}`；`plan_localization` 为路线单一真相（`--export-table`、workbook、hymt3、dry-run 同源）。`pc2android.py` 的 CLI 取值表与 `studio_options.translation_capable` 增补由 05/Ω 单写面裁决，本域提供适配器与测试，不先改单写面。
- 禁止事项：不改 02–08 域适配器实现、crate、注册行与文档；⊘ 重写原始游戏档案（只允许新增覆盖产物/散文件，原始树哈希不变）；⊘ 游戏数据/文本/字体/译文表入仓（抽取只读、产物只落 /tmp 或构建输出）；⊘ 运行时翻译 JSON；⊘ 适配器内翻译钩子或私有渲染/字体栈（文本仍走共享 text 层，adopt 纪律）；⊘ 以冒烟绿、标题/首句截图或抽样命中冒充翻译面（✗R29/✗R33）；⊘ 未经 ADR 0105 记录与 Ω 裁决修改共享 crate API；⊘ 为某引擎伪造位图标题/菜单的「文本翻译」；⊘ 把主 `localization-core` C5 的解释单方面扩大或收窄（见「能力重叠与 C5 相容性」）。
- 能力重叠与 C5 相容性：主 `localization-core` C5「零钩子不变量」要求「引擎侧零翻译钩子、无运行时翻译 JSON；译文载体只有覆盖包/覆盖散文件」；主 `orchestration` 同形要求。本域采纳的机制（D1）把**覆盖产物**定义为 staged 游戏根下的 `pc2android-l10n.tsv`（覆盖散文件），适配器 crate 零翻译代码、零 JSON；共享 text 层只做「按 source 精确匹配替换 TextRun.text」的宿主能力（不是引擎钩子）。按此读法 C5 字面成立；若 Ω 判定「共享 text 层替换」超出 C5 的「覆盖包/散文件」语义，须把 C5 以 MODIFIED 方式收窄到静态覆盖包管线（krkr/reallive/malie/siglus/QLIE）再实施 09.2a——该裁决属顶层能力订正，交 Ω，本域不自行改主 spec。D1 同时保留 B 路线（逐引擎归档回写）作条件逃生门，不预设。
- 现状事实（2026-12-08 只读复核；✅ 实测确认 / ⚠️ 提及未确认 / ❓ 推断）：✅ 五引擎适配器的**已落地**文本面均经共享 `Visual::Text(TextRun)` 发布（Aoi `native.rs::MessageTask::open`/`publish_status`；Pasture `render.rs::Scene::push_rows`；SRPG `draw.rs`；Artemis `host_map.rs::Route::MessageText`/`vm.rs`；Bishop 当前仅 `units/ch_info_window.rs`，主消息窗口随 02 域落地），共享运行时 `Runtime::submit` 是唯一提交汇合点（集成树 `crates/crysirror-runtime/src/runtime.rs:1822`）；⚠️ Aoi 与 Pasture 的**标题菜单是位图**（`tit_a01..a04.iph`；`pic\title.tad` 段 3–7，池内无文案），文本适配器不可达；⚠️ Bishop 主消息窗口、Artemis `print` 消息族、SRPG 事件消息绘制仍在各引擎域的 Open/实施中，09.4 的场景面须等对应叶落地；✅ pc2android 现有 `EngineAdapter` 契约与 TSV 表可直接承载五引擎（`adapter_for` 仅缺分支）；✅ 主 `localization-core` 与 `localization_adapters.py` 现无五引擎任何实现（检索 0 命中）。
- 现状能力检索 ⊢：主 `openspec/specs/` 现有 `localization-core`、`krkr-localization`、`reallive-localization`、`malie-localization`、`siglus-localization`、`qlie-*`、`rpgm-translation`、`translation-defaults`、`studio-options-catalog`，均不覆盖五引擎的抽取/运行时覆盖/翻译面 → 本域新增能力 `localization-adapters` 为 ADDED；C5 的订正（如需）单独在顶层 Impact 声明。

## 目标

1. 抽取契约统一（S 硬门前置）：五引擎各产出只读、可复跑、具名失败的 `extract_units`，key 前缀与单元 id 形态在 D2 冻结；抽取只读游戏目录，产物只落 /tmp 或构建输出，原始树哈希不变。
2. 运行时覆盖为主（D1 裁决）：pc2android 把已填译文写成 staged 游戏根下的 `pc2android-l10n.tsv` 覆盖散文件；CrySirror 共享 text 层在 `TextRun` 提交时按 source 精确匹配替换，一次机制服务五引擎，适配器零翻译代码。
3. 失败可见与漂移守卫：抽取未知容器/截断、覆盖产物重复 source/空 target/构建指纹不一致、运行时行未命中、字形缺失均具名可见或计数可查；⊘ 静默回落。
4. 语言门沿用既有：workbook/hymt3 两路线在写覆盖产物前过语言门（目标假名残留、原样未译日文源、markup/占位符），全被拒即具名失败并记修复。
5. 翻译面硬门（S 直接落点）：标题/菜单/场景内文本各一处（按引擎可达文本面，位图项具名缺口）在真机中文渲染完整、译文落位；证据绑 APK/installed sha256 与日期；未过项红且具名，不计通过。
6. 回写逃生门显式关闭：归档回写仅在 09.2 命中率证据证明某引擎存在 TextRun 外可见文本、且 Ω/owner 批准时启用；默认不实现、不派发。

## 非目标

- 全游戏翻译质量、术语统一与文体润色（沿用既有 harness/人审；本域只到硬门的三处文本面）。
- 位图文字/标题 logo/菜单贴图的本地化（Aoi `tit_a01..a04.iph`、Pasture `pic\title.tad` 段 3–7 等；属资源替换，另立变更或 owner 裁决）。
- `wsprintfW` 格式化文案（如 Pasture `DATA  %d`、`DAY   %d`）的模板化翻译：默认不纳入精确匹配覆盖；若硬门某处必须用格式化文本，按 D3 逃生门另裁。
- 五引擎适配器本身的实现/修复（02/03/06/07/08 域）；CrySirror 共享 text/runtime 能力的完整设计（09.2a 只冻结接口面与失败语义，具体实现归共享能力 PR）。
- 既有 krkr/reallive/malie/siglus/QLIE/rgss3 本地化行为的任何改变；主 C5 不变量的单方面改写。
- 游戏文本、术语表、译文或 XLSX/TSV 产物入仓；Unity 与其他引擎。

## Impact

- Affected specs: 新增 `localization-adapters`（域级 ADDED）。主 `localization-core` C5 的订正（如需）为顶层能力变更，交 Ω 在 Impact 中声明（本域不自行 MODIFIED）。
- Affected code:
  - game-pc2and：`skills/pc2android/scripts/localization_adapters.py`（五引擎分支）、新增 `skills/pc2android/scripts/{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`、`skills/pc2android/scripts/localization_table.py`（语言门谓词提升为引擎中立 + 覆盖产物写出）、`skills/pc2android/scripts/studio_options.py`（`translation_capable`，与 05 协调）、`skills/pc2android/{README.md,SKILL.md,CHANGELOG.md}`；`tests/test_{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`（新）、`tests/test_localization_override.py`（新）、`tests/test_localization_delivery.py`（新）；`pc2android.py` 的 `--localization-engine` 取值与 `plan_localization` 接线由 05/Ω 单写面执行。
  - CrySirror（独立共享能力 PR，ADR 0105 SATD）：`crates/crysirror-runtime/{src/runtime.rs,src/translation.rs,SATD.md}`、`crates/crysirror-runtime/tests/translation_override.rs`（新）、`crates/crysirror-desktop/src/app/embedded.rs`（`Options.translation`/`Status.translation`）、`crates/crysirror-mobile/src/{lib.rs,android.rs}`（JSON 透传）；`skills/pc2android/templates/crysirror-host/**`（start 请求增 `translation` 字段）。
- Risks: 位图标题/菜单（Aoi/Pasture）使「标题面」无文本可验；Aoi 编码 GBK/Shift-JIS 未归一；Pasture 格式化文案不在池；SRPG 事件记录定位与 CryptoAPI 数据段仍部分 Open；Artemis `print` 消息族与 Bishop 主消息窗口尚未落地；共享 text 层替换的换行/盒宽溢出；C5 语义边界需 Ω 裁决。详见 design.md 风险表。
