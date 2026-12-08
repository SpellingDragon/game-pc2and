# Capability Spec: localization-adapters

本能力为五引擎（Aoi/AGS、Pasture/cabi、SRPG Studio、Artemis、Bishop/BSXX）提供本地化适配：只读抽取、标准表、运行时覆盖产物与翻译面硬门验收。契约本体与证据见域 `design.md`（D1–D5）与各引擎域文档。

## ADDED Requirements

### Requirement: 五引擎只读抽取 [L1]

`localization_adapters.adapter_for` MUST 为五引擎各提供一个可抽取的适配器；`extract_units(game_root)` MUST 只读、确定性（同输入重复运行逐项相同），未知容器/截断/索引越界 MUST 具名失败（携文件与偏移），MUST NOT 产出部分表；抽取产物与抽取计数 MUST 与对应域文档的实测 census 交叉一致（Aoi 352 脚本 / Pasture 3,642 段 / SRPG 255 JS / Artemis 744 脚本 / Bishop 37,086 串），任一漂移 MUST 具名失败。

#### Scenario: 未知容器具名失败

- Given 一份被截断的引擎容器（如 `< 0x400` 的 `bsxx.dat` 或非 `AOIEV8` 的 BOX8 条目）
- When 调用该引擎的 `extract_units`
- Then 抛出带文件名与偏移的具名错误，且不返回任何条目

#### Scenario: 重复抽取稳定

- Given 同一只读游戏目录
- When 连续两次调用 `extract_units`
- Then 返回逐项相同的 `(key, source)` 序列，且游戏目录哈希前后一致

### Requirement: 覆盖产物单一格式 [L2]

译文运行时载体 MUST 是标准表同列的 TSV 覆盖散文件 `pc2android-l10n.tsv`（另加 `build` 列）；MUST NOT 使用运行时翻译 JSON；该文件 MUST 位于 staged 游戏根且不修改任何原始档案字节（原始树哈希前后一致）；`build` 列 MUST 单值并等于抽取期指纹。

#### Scenario: 原始档案零改写

- Given 一次 workbook 路线的五引擎构建
- When 适配器写出覆盖产物
- Then 原始游戏树哈希不变，新增文件仅为 `pc2android-l10n.tsv`

#### Scenario: 构建指纹不一致被拒

- Given 一份 `build` 指纹与 staged 游戏树不匹配的覆盖产物
- When 暂存期校验
- Then 具名失败，不进入 APK

### Requirement: 运行时精确替换 [L3]

共享 text/runtime 层 MUST 仅在 `TextRun.text` 与 source 整串精确相等时替换为 target；MUST NOT 子串/模板/正则替换；同一 source 对应不同 target、空 source/target、key 前缀与 `build` 的 engine 段不一致、表头损坏 MUST 在加载期具名失败并终止会话；未命中 MUST 保留原文并计数（`Status.translation.missed`），每个 key 首次命中 MUST 以有界日志可见；替换 MUST NOT 改动字体、字号、盒宽与字形来源（共享 shaper）。

#### Scenario: 未命中保留原文

- Given 覆盖表不含 `pro00` 的某行 source
- When 该行作为 `TextRun` 提交
- Then 提交的文本仍为原文，`missed` 加一，且不产生替换日志该 key 的命中行

#### Scenario: 同 source 多 target 被拒

- Given 覆盖表含同一 source 的两行不同 target
- When 加载覆盖表
- Then 具名失败并终止会话，不渲染任何替换

### Requirement: 语言门 [L4]

workbook 与 hymt3 两路线在写覆盖产物前 MUST 过语言门：目标含假名（markup 外）或 target == source 且 source 含假名的行 MUST 被清空 target 并记修复；若全部行被拒 MUST 具名失败；markup/占位符沿用 hymt3 既有校验。

#### Scenario: 假名残留被拒

- Given 一行 target 仍含平假名（不在 markup 内）
- When 构建前过语言门
- Then 该行 target 清空、记一条修复记录，且不进入覆盖产物

#### Scenario: 全拒即失败

- Given 所有目标行都被语言门拒绝
- When 继续构建
- Then 具名失败（不产出覆盖产物，不打包 APK）

### Requirement: 翻译面硬门验收 [L5]

每引擎 MUST 在真机以标题、菜单、场景内文本各一处可达文本面验证中文渲染完整（`Status.translation.missing_glyphs` 空、无豆腐/缺字）与译文落位（三 key 均 `matched`、非原文残留、截图落档）；证据 MUST 绑 APK/installed sha256 与日期；位图标题/菜单等文本适配器不可达项 MUST 具名记缺口，MUST NOT 计为通过或静默豁免。

#### Scenario: 三处未全过为红

- Given 某引擎仅场景文本命中、菜单文本未命中
- When 运行翻译面验收
- Then 该引擎判红并具名未命中单元，构建只作内部验证件

#### Scenario: 位图标题具名缺口

- Given 某游戏标题菜单为贴图（如 Aoi `tit_a01..a04.iph`）
- When 记录翻译面证据
- Then evidence 中记「标题=位图，文本不可达」并以标题后首屏文本作替代观测，且由 Ω/owner 确认口径

### Requirement: 回写逃生门默认关闭 [L6]

归档回写 MUST 默认关闭；仅当命中率证据证明某引擎存在不经 `TextRun` 的可见文本且经 Ω/owner 批准时才启用；启用时 MUST 保非文本字节逐字节相等、回读一致、原始树哈希不变，失败 MUST fail-closed（不产出半覆盖档案）。

#### Scenario: 无证据不得启用回写

- Given 某引擎无「TextRun 外可见文本」的具名证据
- When 尝试使用归档回写路线
- Then 管线具名拒绝，仅允许运行时覆盖产物路线
