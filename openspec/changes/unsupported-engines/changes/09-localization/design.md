# Design: 09-localization

符号见 SKILL §〇。本文 ≡ 静态决策（D 表）；执行波次与当场账在 ORCHESTRATION.md（Ω 维护）。本域是设计/静态域：本文冻结机制、五引擎抽取面、失败可见与验收映射；实现全部在 tasks.md 的叶内，未实施叶不写 closure 行。

## D1 机制裁决（a 运行时覆盖 / b 归档回写 / 混合）

| 维度 | (a) 运行时覆盖替换 | (b) 逐引擎归档回写 | 裁决 |
|---|---|---|---|
| 共享面改动 | 1 处共享能力：`crates/crysirror-runtime/src/runtime.rs::submit`（唯一 `TextRun` 提交汇合点，集成树 line 1822）前按 source 精确替换 + 宿主 `Options.translation`/`Status.translation`；按 ADR 0105 落 `SATD-crysirror-runtime-translation-override`，独立共享能力 PR，五引擎适配器零改动 | 0 共享面；但 pc2android 新增五套容器写回（Python 侧第二套格式实现），每套各自等价校验 | (a) 胜：一处机制、一处审计面 |
| 每引擎工作量 | 只读抽取 1 模块/引擎（格式已由各域取证：Aoi BOX8/`AOIEV8`、Pasture `.rdata/.trstr` 池 + `.data` 24B 记录、SRPG `SDTS` 明文 JS 库 + data 段记录、Artemis `pf8` + 20B XOR、Bishop `bsxx.dat` 头/偏移表/消息块） | 抽取 + 目标编码回写 + 容器重构：Aoi 字符串堆重排（Shift-JIS/GBK 未归一）、Pasture PE 池改写（等长约束/指针槽）、SRPG 明文记录库重对齐（`data_len`/头偏移）、Artemis pf8 目录重写与重加密、Bishop 消息块 + 37,086 项偏移表重建 | (a) 胜：b 的工作量是 a 的 2–3 倍且 Pasture 近不可行 |
| 可验证性 | 命中率 = 运行时 `matched/missed` 计数 + 三处设备截图 + 字形覆盖；未命中保留原文（安全侧） | 等价重写 = 非文本字节逐字节相等 + 回读一致 + 原树哈希；写坏即破坏游戏 | (a) 胜：命中/未命中可机读；b 的等价成本高且失败破坏性大 |
| 不私有渲染 / adopt 纪律 | 字符串替换发生在共享 text 层之前，字形/排版仍由共享 shaper 产出；无私有渲染/字体栈 | 不触渲染；但把五套格式解析复制到 Python，形成与 CrySirror 适配器并存的第二真相 | (a) 胜：能力进共享面，适配器只留原生语义 |
| 主 `localization-core` C5 相容 | 覆盖产物是 staged 游戏根下的散文件 `pc2android-l10n.tsv`（TSV，无 JSON），适配器 crate 零翻译代码；「共享 text 层替换」是否超出「覆盖包/覆盖散文件」语义需 Ω 裁决 | 传统覆盖包/散文件形态，最保守 | (a) 字面成立、边界待 Ω；若被裁越界则 b 只对四个格式可行的引擎（Aoi/SRPG/Artemis/Bishop）启用，Pasture 受 PE 等长约束另裁 |
| 回退行为 | 表缺/未命中：原文照常渲染 + 计数，不中断游玩 | 写回失败：必须 fail-closed，不产出半覆盖档案 | (a) 更易回退 |

**裁决：混合，a 为默认且必做；b 为条件逃生门，默认不实现、不派发。** 判据：09.2 的五引擎命中率证据（抽取行数 vs 运行时命中行数）若证明某引擎存在**可见文本不经 `TextRun`**（如位图外的自绘文字面），才由 Ω 停在 ◉，按证据启用该引擎的 b 路线（09.3 为门测试，默认关闭）。若 Ω 裁定 a 越过 C5 边界，则整体回退 b（四引擎），Pasture 的标题/场景面按位图/PE 约束另裁。

a 的前提事实（✅ 只读复核，集成树 `fork-main-integration`）：五引擎的**已落地**文本面均经共享 `Visual::Text(TextRun)` 发布——Aoi `crates/crysirror-aoi/src/native.rs::MessageTask::open`（行/说话人/选项逐行）与 `publish_status`；Pasture `crates/crysirror-pasture/src/render.rs::Scene::push_rows`；SRPG `crates/crysirror-srpgstudio/src/draw.rs`；Artemis `crates/crysirror-artemis/src/host_map.rs::Route::MessageText` 与 `vm.rs`；Bishop 当前仅 `crates/crysirror-bishop/src/units/ch_info_window.rs`（主消息窗口随 02 域落地）。`Runtime::submit` 是所有适配器 `HostServices::submit` 的唯一汇合点。

## D2 每引擎抽取面（载体 / 编码 / 单元 id / key / 证据）

| 引擎 | 载体（域内证据） | 编码 | 单元 id 形态 | key 设计 | 抽取器模块 |
|---|---|---|---|---|---|
| Aoi/AGS | VFS 归档内 BOX8 条目的 `AOIEV8` 脚本；文本操作数 `0x30`（行追加 `<u>…</u>`）、`0x32`（说话人+语音）、`0x33`（选项文本）、`0x81`（100 B 状态句）。证据：`docs/native-api/aoi.md`（脚本头 `AOIEV8\0\0` + 代码段 + NUL 结尾字符串堆；31,273 条非 ASCII 串）；`changes/03-aoi-adapter/design.md` §5（03.13 首句 pro00 OP 询问 / ev0002；`0x33` 三值形态）与 §3.13 | 原始字节；retail Shift-JIS 与 GBK **均部分可解**（aoi.md 未知项）；03.13 的 pro01/03 教学句为 GBK 实测。抽取不得静默改写：保留原字节，按脚本记录解码判定与失败 | `aoi:<box 条目>#<指令序号>`（如 `aoi:pro00.txt#12`）；选项/说话人与行同 script 内独立指令序号 | `aoi:<容器>/<条目>#<op 序号>`；`context` 记 opcode 与恢复地址 | `aoi_localization.py::extract_units` |
| Pasture/cabi | `game.exe` `.rdata`/`.trstr` 的 UTF-16LE 文本池（3,642 段 / 51,997 字；id = 段 RVA；`docs/native-api/pasture.md` §8 契约）+ `.data` 24 B 记录流（kind 0 文本行 voice@+0x0C、text@+0x14；kind 1 名@+0x10；`changes/08-prison-adapter/design.md` 08.15/08.18a）。DATA 屏动作钮/确认提示按池段 id 引用（08.16 §4 标签表 VA→池段） | UTF-16LE（NUL 结尾；kana/ideograph 段判据；`.data` 839 伪段排除） | `pasture:<exe sha256 前 12>#seg:<RVA hex>`（池段）；记录映射 `#rec:<RVA hex>` 只作 context，不重复入表 | `pasture:<sha12>#seg:<hex>`；表按 source 去重 | `pasture_localization.py::extract_units` |
| SRPG Studio | `data.dts`：明文记录库 255 条 UTF-16LE JavaScript 源（0x22B9BDC8，5,503,002 B；`docs/native-api/srpgstudio.md` §Container）；data 段事件记录文本字段（`crates/crysirror-srpgstudio/src/event.rs` 的 `COMMAND_CLASSES`/`CommandRecord::texts`，`getMessage(i)`；06.7/06.9）；项目文本与 UI/textUI（`project.rs::decode_project_config` 六文本、`decode_project_ui` 30 UI + 42 textUI；06.10/06.11a）。`runtime.rts` 只是媒体记录名（资源 id），不作显示文本 | UTF-16LE（JS 源 CRLF；文本字段 = u32 字节长 + UTF-16LE） | `srpgstudio:data.dts#js:<unit>@<offset>`、`#rec:<section offset>`、`#project:<field>`、`#textui:<key>` | `srpgstudio:data.dts#<kind>:<locator>` | `srpgstudio_localization.py::extract_units` |
| Artemis | `pf8` 卷内 `.ast`（277）/`.lua`（44）/`.iet`（1）源码；`.ast` 内联消息串（`text` 28,240 次、`name` 15,518 次；`docs/native-api/artemis.md` §Script containers/§The used surface）；`crates/crysirror-artemis/src/script.rs` 已能解析 `.asb`/Lua 源。每卷 20 B 循环 XOR pad = SHA-1(索引字节 `[7, 7+u32@3)`) | UTF-8（两 `.ipt` 注释 CP932；代码 ASCII；`system.ini` `CHARSET = UTF-8`） | `artemis:<卷>/<条目>#<行>:<序>`（Lua 字符串字面量位置）；`.iet`/`.asb` 文本按标签流记 `#<label>:<ordinal>` | `artemis:<条目>#<locator>` | `artemis_localization.py::extract_units` |
| Bishop/BSXX | `data/bsxx.dat`（`BSXScript 3.3`）：消息块 0x229E40–EOF（37,086 条 UTF-16LE 串 / 2,304,426 B）+ 偏移表 0x205AC0（37,086×4）；消息显示 `0x1D`（4×v2+v1+6 操作数、37,000 站点；`docs/native-api/bishop.md` §Compact command mapping、`changes/02-bishop-adapter/design.md` §02.7/§02.10.6）。记录 VM 的字符串族 `0x0D–0x1B` 语义已证，但它不是文本载体（`SATD-bishop-bsx-semantics` 的态） | UTF-16LE（标签/对象/文本三张名表；`bishop.md` §Execution） | `bishop:bsxx.dat#msg:<index>`（偏移表索引；`context` 记 op 0x1D 站点 RVA（若可定位）） | `bishop:bsxx.dat#msg:<index>` | `bishop_localization.py::extract_units` |

**抽取契约（09.1 冻结，五引擎共用）**：

1. `extract_units(game_root) -> [(key, source)]`：只读；同一输入重复运行得到逐项相同序列；返回前完成自校验（容器魔数/长度/索引边界），任一不符即具名失败携文件与偏移，不产出部分表。
2. 文本单元 = 引擎可见文本面的**整条**逻辑串（与运行时 `TextRun.text` 同边界）：Aoi 一行、Pasture 一池段、SRPG 一 JS 字面量/一记录文本字段/一项目文本、Artemis 一 `.ast` 行内串、Bishop 一消息索引。跨行拼接由适配器运行时完成，抽取不预先拼接（避免 key 与 TextRun 边界不一致）。
3. 只收含假名/汉字的单元（与 Pasture §8 段判据同族）；纯 ASCII、格式化模板（`%d`/`%s` 占位）默认不收，在覆盖率报告中计数为「非文本/格式化，具名不覆盖」。
4. `context` 列记录来源定位（文件+偏移/索引），供复核；`terms` 沿用术语列。
5. 抽取器是 Python 侧只读移植（pc2android 现有先例：krkr/qlie/reallive 均如此）；为抑制第二真相，每个抽取器必须与 CrySirror 适配器的清点数字交叉核对（fixture 单测 + env-gated 真实目录计数，数字取自各域 docs 的实测：Aoi 352 脚本 / Pasture 3,642 段 / SRPG 255 JS / Artemis 746 脚本（744 UTF-8 + 2 仅注释 CP932） / Bishop 37,086 串），任一漂移即具名失败。

## D3 替换/回写机制与失败可见

**覆盖产物（a 路线）**：

- 产物：`<staged 游戏根>/pc2android-l10n.tsv`——与标准表同列（`key source target context terms`），另加 `build` 列；UTF-8；`localization_table.py` 的转义/读写复用（新增 `write_override_artifact` 共用 `_escape`），**不引入 JSON**。`build` = 抽取期指纹（D2 各引擎：Aoi 归档条目表哈希、Pasture `game.exe` sha256、SRPG `data.dts` 头+库区摘要、Artemis 四卷索引哈希、Bishop `bsxx.dat` sha256；统一格式 `<engine>:<sha256>`）。
- 生成：`adapter.apply(staged_root, table)` 对五引擎 = 写覆盖散文件并返回报告 `{override_path, rows, matched_sources, build}`；写入前：目标行非空、key 前缀 = 本引擎、同 source 不得两 target、`build` 单值；写入前后对**原始游戏树**做哈希断言（新增文件不计入原始树；任何原始字节变化即失败）。若 staged 根已有同名产物（陈旧），具名失败不覆盖。
- 漂移守卫：抽取期指纹入 `build`；暂存期用同一抽取器重算 staged 树指纹，不一致即具名失败（表与构建不是同一份游戏）；运行期无法重算时以「运行时未命中计数」为漂移信号（见下）。

**运行时替换（a 路线，09.2a 冻结接口面，实现归共享能力 PR）**：

- 加载：宿主 `Options.translation: Option<PathBuf>` 显式指向覆盖产物（不做隐式目录扫描）；加载时校验表头、全部 key 前缀一致且等于 `build` 的 engine 段、`build` 单值、source/target 非空、同 source 不重复；任一不符 → 具名错误并终止会话（fail-closed，不静默回落原文冒充成功）。共享层不硬编码五引擎名单，只校验前缀自洽。
- 替换点：`crysirror-runtime::Runtime::submit` 在 `SceneState::apply_batch` 之前，对每条 `Command::PutVisual{Visual::Text(TextRun)}` 以 `TextRun.text` 做**整串精确匹配**（不子串、不模板、不正则）；命中则替换为 target，未命中保留原文。替换只改字符串，字体/字号/盒宽/layout_profile 原样；字形仍由共享 shaper 产出（不私有渲染）。
- 失败可见与计数：`Status.translation` 暴露 `{matched, missed, missing_glyphs}`；每个 key 首次命中在日志打一行 `translation: matched <key>`（有界，最多 1024 行，防日志洪泛）；未命中只计数不打逐行日志；`missing_glyphs` 非空即该串渲染红。表行为空/去重冲突在加载期即红，不等运行期。
- 换行/盒宽风险：替换发生在适配器完成分行之后；五引擎的分行多为脚本/记录自带换行或固定宽（CJK 字宽族近似），但仍可能出现越界。09.4 的落位截图若显示越界/裁切，按缺陷处理（前移替换点或调整盒模型，由 Ω 裁决），⊘ 静默裁切或缩字号冒充。
- 同一 source 多处出现：共享同一 target（表按 source 去重）；若两处需要不同译文，加载期无法区分——受限登记为设计限制，不伪造上下文键。

**逐引擎回写（b 路线，条件启用；默认不实现）**：

| 引擎 | 回写面 | 关键约束 | 等价/失败判据 |
|---|---|---|---|
| Aoi | 复制 VFS 归档，重写目标 BOX8 条目的 `AOIEV8` 字符串堆与代码内 2 字节名引用，XOR `0x5F` 后回写索引（偏移/长度） | 编码必须按原脚本判定（Shift-JIS/GBK），不得混写；跨编码即具名拒绝 | 非目标条目逐字节相等；352 脚本完整重解析；原始树哈希不变 |
| Pasture | 不推荐；若启用只允许 `.exe` 文本池等长（UTF-16 码元数 ≤ 原串）就地改写，指针槽/RVA id 不变 | 超长即拒绝该行（不移动段表）；PE 其余字节零改动 | 非池字节逐字节相等；池段重扫计数一致 |
| SRPG | 重写 `data.dts` 明文记录库中的 JS 单元与项目/事件文本字段；重排记录库并更新头偏移 | 受影响记录库之后的偏移必须同步；加密记录原样保留 | 非目标记录逐字节相等；解密/记录走查与原文 census 一致 |
| Artemis | 重写 `pf8` 目标条目载荷（Lua 源/`.iet`），按索引 SHA-1 重算 XOR pad 与目录偏移/长度 | pad 零硬编码；`.mp4` 明文例外不动 | 非目标条目逐字节相等；四卷重挂载解析一致 |
| Bishop | 重建消息块与 37,086 项偏移表；块在 EOF，可增长但须回写头/描述符 | 超预算即失败；操作码流不动 | 非消息区逐字节相等；37,086 偏移全走查 |

b 的启用判据：09.2 命中率证据（`missed` 中属于「可见文本但从不经 TextRun」的具名单元）∧ Ω/owner 批准 ∧ 该引擎回写单测（非文本字节等价 + 回读）绿。09.3 只实现「门关闭」的拒绝路径，不预写任何引擎的回写器。

## D4 语言门控与质量门

| 门 | 判定 | 失败形态 |
|---|---|---|
| 语言门（workbook/hymt3 共用） | 目标含假名（markup 外）或 target == source 且 source 含假名 → 该行拒绝；逐行清空 target 并 `record_remediation`；若全部行被拒 → 具名失败（不写覆盖产物、不构建） | 具名错误 + 修复记录；⊘ 静默保留日文 |
| markup/占位符 | 沿用 hymt3 的 markup token 与占位符校验；workbook 路线对含 `%`/`\n` 的 source 逐行比对占位符形态 | 行拒绝，计入修复记录 |
| 抽取源完整性 | 抽取器自校验 + 指纹；构建期重算 staged 指纹 | 具名失败，不带病构建 |
| 字形覆盖 | 目标串经宿主 CJK 面渲染；`Status.translation.missing_glyphs` 为空；设备截图无豆腐/缺字 | 红并具名到串与码点（可用时） |
| 三处命中 | 标题/菜单/场景三 key 均 `matched`；`missed` 不含三 key | 红；未过项具名，不以「不可达」豁免 |
| 假绿防线 | 证据绑 APK/installed sha256 + 日期；跳过的单元计数为缺口；⊘ 以冒烟截图/首句截图冒充 | 证据缺项即红 |

语言门谓词提升：现 `rgss3_localization.target_leaks_source_language`（`skills/pc2android/scripts/rgss3_localization.py:26`）是引擎中立谓词——09.1 把它提升到 `localization_table.py` 作为唯一实现，`rgss3_localization` 改为引用（保留公开名，行为零变化）；五引擎与 rgss3 共用同一门，不复制第二份。hymt3 的 `kana_residue`/`unchanged` 报告口径不变。

## D5 验收映射（标题/菜单/场景内文本各一处）

每引擎三处**可达文本面**（不是位图），判定方法统一：build APK（workbook 路线）→ 安装 → 导航到该面 → 断言宿主日志 `translation: matched <key>` 与 `missing_glyphs` 空 → before/after 截图落证据目录 → `localization-evidence.tsv` 绑 APK/installed sha256 与日期。三处未全过 = 该引擎翻译面红。

| 引擎 | 标题面 | 菜单面 | 场景面 |
|---|---|---|---|
| Aoi | ⚠️ 标题菜单是位图（`tit_a01..a04.iph`，03.11/`native.rs` 菜单表；无文本面）→ 记具名缺口；替代观测点 = 标题后首屏 MessageWnd OP 提示窗（`pro00` 的「要看ＯＰ么？」） | MessageWnd 选项行（`0x33` 文本，如「看/不看」），key `aoi:pro00.txt#<op>` | MessageWnd 首行（`0x30`/`0x32`；03.13 首句） |
| Pasture | ⚠️ 标题五项是 `pic\title.tad` 段 3–7 贴图、池内无文案（08.14 §6）→ 具名缺口；替代观测点 = 标题后引子首屏数据屏 | DATA 屏动作钮/确认提示池段（`存档`/`读档`/`算了`/`要保存数据吗？`，08.16 §4 标签表） | 引子首行（08.15：名「我」+ 两行正文 + DAY 1） |
| SRPG Studio | textUI 标题菜单（06.10：30 UI + 42 textUI 表，标题 4 draws；`gamelogo_frame` 原生 null 不画 logo） | 读档/配置 textUI 项 | 事件记录首条 message（`event.rs` 文本字段；当前 06 域部分 Open） |
| Artemis | Lua `title_init` 菜单文本（`.ast`/框架 `[text]`） | 读档/设置文本 | `.ast` 首行消息（`print` 消息族当前 Open，07 批4） |
| Bishop | `bsxx.dat` 标题脚本消息（0x1D） | 选项/存读档文本 | 首条消息（主消息窗口随 02 域落地） |

判定方法细节：

- 三 key 来自 `--export-table` 导出的标准表；译入 /tmp 的 workbook 副本（不入仓）；`--localization-source workbook` 构建；断言 `Status.translation.matched` 包含三 key 且 `missed` 不含；截图 before/after 由 `tests/test_localization_delivery.py` 存档。
- 「中文渲染完整」= `missing_glyphs` 空 + 截图像素变化落在该面的既有观测区域（沿用 `tests/test_delivery_path.py` 的 change/ambient 方法）；「译文落位」= 截图人工确认（证据目录）且非原文残留（语言门 + matched key）。
- Aoi/Pasture 的位图标题是**文本适配器不可达**的具名缺口：不伪造标题翻译、不以贴图替换冒充。替代观测点须在 evidence 中注明「标题后首屏」，并由 Ω/owner 确认这不构成硬门豁免（若 owner 要求标题位图也翻译，另立资源替换变更）。此点是本域唯一直面硬门的◉项，不得静默绕过。

## 风险表

| # | 风险 | 影响 | 处置 |
|---|---|---|---|
| R1 | Aoi/Pasture 标题菜单为位图，硬门「标题」无文本可验 | 三处文本面无法按字面满足 | 具名缺口 + 替代观测点（标题后首屏），Ω/owner 裁决；位图替换另立变更（D5） |
| R2 | Aoi 编码 GBK/Shift-JIS 均部分可解 | 错误解码造成源文本乱码/误配 | 保留原字节；按脚本判定编码并记录；语言门与人工抽检；解码失败具名 |
| R3 | Pasture `wsprintfW` 格式化文案（`DATA  %d`/`DAY   %d`）不在池 | 菜单/场景若依赖格式化文本不可精确匹配 | 默认不覆盖并计数；硬门改选池段静态文本（DATA 动作钮/提示）；模板行机制不预置 |
| R4 | SRPG data 段 loader 链/事件记录仅部分解码（`SATD-srpgstudio-event-loader-sequence`） | 场景文本抽取覆盖不全 | 抽取覆盖报告具名；09.4 场景 key 取已解码的首条 message；未解码部分记 Open |
| R5 | Artemis `print` 消息族、Bishop 主消息窗口尚未落地 | 09.4 场景面红 | 依赖各引擎域叶；09.4 按引擎红并具名，不假绿 |
| R6 | 替换在分行后，中文长度差异致盒宽溢出/裁切 | 译文落位失败 | 09.4 落位截图检查；越界按缺陷前移替换点或调盒模型（Ω 裁）；⊘ 缩字号/裁切冒充 |
| R7 | 共享能力 PR（09.2a）需 ADR 0105 记录 + Ω 裁决；F1 的「共享 crate 零 diff」只约束适配器 PR | 若被当作适配器 PR 审计会误判 | 09.2a 为独立共享能力 PR，SATD 记录在位；F1 显式豁免该 PR（D2 顶层行注明） |
| R8 | C5「零钩子」语义边界 | 若 Ω 判 a 越界，须回退 b | 提案已列相容性分析；回退方案 D1 表末行 |
| R9 | Python 抽取器与 CrySirror 适配器并存（第二真相） | 抽取数字/边界漂移 | 交叉读：fixture 单测 + env-gated 真实目录计数与 docs census 对齐，漂移即红 |
| R10 | 游戏文本/译文/术语表入仓 | 合规与分发风险 | 抽取只读、产物只落 /tmp/构建输出；fixture 手工合成；评审 grep 守卫 |
| R11 | 无设备/门控缺失下的假绿 | 翻译面未验 | `PC2A_DEVICE_TEST` 三态门控沿用（未设 skip 并计缺口、设而无设备 Fatal）；证据绑 sha/日期 |
| R12 | 同 source 多义（同一日文需不同译文） | 运行时按 source 去重无法区分 | 登记设计限制；出现即具名该 source，改由 b 路线或位图/资源另裁 |

## 附：顶层 D2 表补行（交编排者粘贴，09 域加入后 wave 仍按 `无` 解析）

| 域 | T（改写文件） | 依赖 | 被依赖方 | 接口面 | 禁止 |
|---|---|---|---|---|---|
| 09-localization | game-pc2and：`skills/pc2android/scripts/localization_adapters.py`、新增 `skills/pc2android/scripts/{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`、`skills/pc2android/scripts/localization_table.py`、`skills/pc2android/scripts/studio_options.py`、`skills/pc2android/{README.md,SKILL.md,CHANGELOG.md}`；`tests/test_{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`、`tests/test_localization_override.py`、`tests/test_localization_delivery.py`（均新）；CrySirror（独立共享能力 PR，ADR 0105 SATD）：`crates/crysirror-runtime/{src/runtime.rs,src/translation.rs,SATD.md}`、`crates/crysirror-runtime/tests/translation_override.rs`、`crates/crysirror-desktop/src/app/embedded.rs`、`crates/crysirror-mobile/src/{lib.rs,android.rs}`；`skills/pc2android/templates/crysirror-host/**` | 无 | 05-integration | `localization_adapters.adapter_for` 五引擎分支；`pc2android.py#plan_localization`（05 单写接线）；覆盖产物 `pc2android-l10n.tsv`（标准表同列 + `build` 列）；`Options.translation`、`Status.translation{matched,missed,missing_glyphs}` | 不改 02–08 域适配器实现与注册行；⊘ 重写原始游戏档案；⊘ 游戏数据/文本/字体入仓；⊘ 运行时翻译 JSON；⊘ 适配器内翻译钩子；⊘ 无 ADR 0105 记录的共享 API 改动；⊘ 以冒烟绿冒充翻译面；C5 边界订正交 Ω；F1 共享零 diff 仅约束适配器 PR（09.2a 为共享能力 PR，另行审计） |
