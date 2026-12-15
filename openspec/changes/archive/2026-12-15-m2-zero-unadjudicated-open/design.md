# Design: m2-zero-unadjudicated-open

## D1 症状与修法

| 症状编号 | 用户原话 | 修法路径 | 承载叶 |
|---|---|---|---|
| P1 | 仅归档与口径规范 | ADR-1: 每台引擎在 crate 内建 open-ledger.tsv（id/surface/native_status/category/evidence），门禁扫描器只读账本与清册投影并计未裁定数；全部 Open 行必须归入五类规范 token 之一：implemented / unsupported / host-substitute / unreachable / preprocess-substitute。；ADR-2: 能经格式转换解决的资源类项保持引擎侧 Open 不动，由 pc2android 的资源预处理（transcode_aoi_iv50_movies / resource_preprocess.preprocess_assets）承担，账本标 preprocess-substitute 并绑定真实转换凭据。；ADR-3: 非 M1 引擎的原生未汉化脚本控制字符在共享文本布局提交前统一过滤（场景层防线保留）；共享 Lua VM 不实现全态序列化，快照保持具名拒绝并归档。两者作为独立公共 PR 交付。；ADR-4: 引擎仓无 openspec，引擎叶验证命令统一为 game-pc2and 侧 unittest（经 CRYSIRROR_SOURCE 读引擎 worktree），变异补丁用 ../ 相对路径定位引擎文件（延续 M1 先例）。；ADR-5: 对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。 | `01-docs-and-inventory#01.1`, `01-docs-and-inventory#01.2`, `01-docs-and-inventory#01.3`, `01-docs-and-inventory#01.4`, `02-long-tail#02.1`, `02-long-tail#02.2`, `02-long-tail#02.3`, `02-long-tail#02.4`, `02-long-tail#02.5`, `03-shared-layer#03.1`, `03-shared-layer#03.2`, `04-zero-open-gate#04.1`, `04-zero-open-gate#04.2`, `04-zero-open-gate#04.3`, `04-zero-open-gate#04.4`, `04-zero-open-gate#04.5`, `04-zero-open-gate#04.6`, `05-playable-loop-remediation#05.3`, `05-playable-loop-remediation#05.6`, `05-playable-loop-remediation#05.8` |
| P2 | 对于资源类型的处理，只要能够通过格式转换解决的，都可以跳过实现，保持open。相关问题通过Pc2and的资源预处理逻辑解决 | ADR-1: 每台引擎在 crate 内建 open-ledger.tsv（id/surface/native_status/category/evidence），门禁扫描器只读账本与清册投影并计未裁定数；全部 Open 行必须归入五类规范 token 之一：implemented / unsupported / host-substitute / unreachable / preprocess-substitute。；ADR-2: 能经格式转换解决的资源类项保持引擎侧 Open 不动，由 pc2android 的资源预处理（transcode_aoi_iv50_movies / resource_preprocess.preprocess_assets）承担，账本标 preprocess-substitute 并绑定真实转换凭据。；ADR-4: 引擎仓无 openspec，引擎叶验证命令统一为 game-pc2and 侧 unittest（经 CRYSIRROR_SOURCE 读引擎 worktree），变异补丁用 ../ 相对路径定位引擎文件（延续 M1 先例）。 | `02-long-tail#02.1`, `02-long-tail#02.4`, `04-zero-open-gate#04.3` |
| P3 | 完整多级+fork基线 | ADR-4: 引擎仓无 openspec，引擎叶验证命令统一为 game-pc2and 侧 unittest（经 CRYSIRROR_SOURCE 读引擎 worktree），变异补丁用 ../ 相对路径定位引擎文件（延续 M1 先例）。；ADR-5: 对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。 | `04-zero-open-gate#04.2`, `04-zero-open-gate#04.4`, `04-zero-open-gate#04.6`, `05-playable-loop-remediation#05.3` |
| P4 | bishop的包游玩时黑屏，这个问题在这次是否也修复了 | ADR-5: 对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。 | `05-playable-loop-remediation#05.1`, `05-playable-loop-remediation#05.2` |
| P5 | 注意到七人之前游玩一个场景，到晚上的时候报异常卡死。还注意到七人每次按压抬起会连续过两条对白 | ADR-5: 对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。 | `05-playable-loop-remediation#05.4`, `05-playable-loop-remediation#05.5`, `05-playable-loop-remediation#05.6` |
| P6 | 另外QLIE的似乎有长期运行内存泄漏的情况，或者就是save界面加载有内存访问冲突情况，经常发现在持续游玩时或者进入save时提示native session paniced，也需要关注 | ADR-5: 对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。 | `05-playable-loop-remediation#05.7` |

## ADR 架构决策记录

### ADR-1：每引擎 open-ledger.tsv 裁定账本作为长尾清册单一真相，五类终态取代分层豁免（常规）

- **决策**：每台引擎在 crate 内建 open-ledger.tsv（id/surface/native_status/category/evidence），门禁扫描器只读账本与清册投影并计未裁定数；全部 Open 行必须归入五类规范 token 之一：implemented / unsupported / host-substitute / unreachable / preprocess-substitute。
- **否决备选方案**：沿用 M1 门禁硬编码引擎专有名清单（否决理由：每加一行都要改门禁代码，豁免仍在，未裁定不可计。）；其余长尾项全部补实现（否决理由：与用户裁决相反；冷门不可达项无游玩收益且成本巨大。）
- **权衡**：需逐引擎逐行取证落账并改 README/SATD 文档口径；换取门禁可计、可审计的单一真相。
- **承载叶**：`02-long-tail#02.1`, `02-long-tail#02.2`, `02-long-tail#02.3`, `02-long-tail#02.4`, `02-long-tail#02.5`, `04-zero-open-gate#04.1`

### ADR-2：资源预处理替代作为合法终态（用户裁决）（高风险）

- **决策**：能经格式转换解决的资源类项保持引擎侧 Open 不动，由 pc2android 的资源预处理（transcode_aoi_iv50_movies / resource_preprocess.preprocess_assets）承担，账本标 preprocess-substitute 并绑定真实转换凭据。
- **否决备选方案**：在引擎适配器内逐个实现私有解码器（否决理由：违背共享能力原则，且与既有格式转换管线重复。）；把资源类项一律标为不可达（否决理由：不真实：它们可经预处理消解，必须独立成类。）
- **权衡**：账本校验需耦合到 resource_preprocess 的转换表，转换缺失时阻断交付。
- **承载叶**：`04-zero-open-gate#04.3`, `01-docs-and-inventory#01.4`

### ADR-3：共享层改动走预批 ADR 与上游公共 PR：GlyphRun 共享过滤 + Lua 快照债裁定（高风险）

- **决策**：非 M1 引擎的原生未汉化脚本控制字符在共享文本布局提交前统一过滤（场景层防线保留）；共享 Lua VM 不实现全态序列化，快照保持具名拒绝并归档。两者作为独立公共 PR 交付。
- **否决备选方案**：各引擎适配器各自过滤控制字符（否决理由：重复且漏网，违背共享层统一边界。）；为快照实现共享 Lua 全态序列化（否决理由：非游玩主链需求，风险高收益低，裁定为具名拒绝并归档。）
- **权衡**：共享 crate 变更需独立上游 PR 评审；换取跨引擎一致防御。
- **承载叶**：`03-shared-layer#03.1`, `03-shared-layer#03.2`

### ADR-4：跨仓见证：引擎叶以 game-pc2and 门禁单测作证，变异补丁经相对路径指向引擎 worktree（常规）

- **决策**：引擎仓无 openspec，引擎叶验证命令统一为 game-pc2and 侧 unittest（经 CRYSIRROR_SOURCE 读引擎 worktree），变异补丁用 ../ 相对路径定位引擎文件（延续 M1 先例）。
- **否决备选方案**：在 crysirror 仓另立第二份 plan.json（否决理由：双真相漂移，且技能栅栏只认单仓。）；引擎叶直接 cargo test 作 verify（否决理由：claims 变异与 closure 锚无法在 game-pc2and 侧落地，且需绝对路径。）
- **权衡**：变异补丁路径与引擎 worktree 位置绑定（本机临时路径），换取门禁可机判。
- **承载叶**：`04-zero-open-gate#04.2`, `02-long-tail#02.1`

### ADR-5：M2 扩域：M1 未达成正确可玩闭环的引擎在 M2 一并修复（用户 2026-12-15 裁决）（高风险）

- **决策**：对 M1 交付中未达到正确可玩闭环的引擎——Bishop（Game 场景黑屏与 13 项缺口）、SRPG Studio（纸面通过、渲染占位）、Artemis（夜间场景异常卡死与按压连过两条对白）以及 QLIE（长时间游玩/进入存档 native session panic）——在 M2 追加修复域 05-playable-loop-remediation；WillPlus 仅复核指针输入口径。
- **否决备选方案**：仅归档裁定、把缺陷留给后续变更（否决理由：用户 2026-12-15 明确裁决所有 M1 没有正确可玩性闭环的放 M2 本次一并修复。）；保留 M1 的具名 gap 放行口径（否决理由：具名 gap 与黑屏正是纸面通过的来源，正确可玩闭环要求真实画面与完整交互。）
- **权衡**：M2 范围从归档口径扩展到引擎修复，需改已签 plan.json 并重新签字；换取六台真正可玩闭环。
- **承载叶**：`05-playable-loop-remediation#05.1`, `05-playable-loop-remediation#05.2`, `05-playable-loop-remediation#05.3`, `05-playable-loop-remediation#05.4`, `05-playable-loop-remediation#05.5`, `05-playable-loop-remediation#05.6`, `05-playable-loop-remediation#05.7`, `05-playable-loop-remediation#05.8`

## 架构组件端口与状态主权增量

- **strict_edges**：开启（闭合拓扑拦截未声明跨模块暗边）

### 模块与端口增量

| 模块 (Op) | 路径前缀 | 端口 (Op / Breaking) | 签名 | 公开符号 | 承载叶 |
|---|---|---|---|---|---|
| `census` (`+ add`) | `skills/pc2android/scripts/open_census.py` | `census_scan` (`+ add`, compat) | scan_engine(root, engine) -> dict / unadjudicated(report) -> int | `scan_engine`, `unadjudicated`, `CATEGORIES`, `load_ledger` | `04-zero-open-gate#04.1` |
| `delivery` (`~ modify`) | `skills/pc2android/scripts/pc2android.py` | `delivery_zero_open` (`~ modify`, compat) | evaluate_delivery_steps_zero_open(tsv_text) -> list ; stage_crysirror_game(...) | `evaluate_delivery_steps_zero_open`, `stage_crysirror_game` | `04-zero-open-gate#04.4` |
| `preprocess` (`~ modify`) | `skills/pc2android/scripts/resource_preprocess.py` | `asset_conversion` (`~ modify`, compat) | preprocess_assets(root, report_path=None) -> dict | `preprocess_assets`, `AUDIO_CONVERSIONS`, `IMAGE_CONVERSIONS` | `04-zero-open-gate#04.3` |
| `inventory` (`~ modify`) | `tools/native_api_inventory.py` | `inventory_profiles` (`keep`, compat) | TITLES profiles for five engines; --check drift mode（公开面 TITLES/main 保持） | `TITLES`, `main` | `01-docs-and-inventory#01.1` |
| `engine_aoi` (`~ modify`) | `crates/crysirror-aoi` | `syscall_inventory` (`keep`, compat) | Status {Handled, Recorded, Open, OriginalNoop}; INVENTORY | `Status`, `INVENTORY` | `02-long-tail#02.1`, `01-docs-and-inventory#01.1` |
| `engine_pasture` (`~ modify`) | `crates/crysirror-pasture` | `behaviour_table` (`keep`, compat) | BEHAVIOURS: [Behaviour; 27] | `BEHAVIOURS` | `01-docs-and-inventory#01.2` |
| `engine_srpgstudio` (`~ modify`) | `crates/crysirror-srpgstudio` | `root_members` (`keep`, compat) | ROOT_MEMBERS / Status::{Handled, Open} | `ROOT_MEMBERS` | `02-long-tail#02.2` |
| `engine_artemis` (`~ modify`) | `crates/crysirror-artemis` | `host_map_routes` (`keep`, compat) | Route::{Unsupported, Open, ...}; NATIVE_TAGS | `Route`, `NATIVE_TAGS` | `01-docs-and-inventory#01.3`, `02-long-tail#02.3` |
| `engine_bishop` (`~ modify`) | `crates/crysirror-bishop` | `native_api` (`keep`, compat) | API: &[ApiEntry]; call_native(...) | `API`, `call_native` | `02-long-tail#02.4`, `03-shared-layer#03.2` |
| `engine_willplus` (`keep`) | `crates/crysirror-willplus` | `willplus_vm` (`keep`, compat) | 零 Open/零 Partial 账本 | `Machine` | - |
| `shared_text` (`~ modify`) | `crates/crysirror-text` | `glyph_control_filter` (`keep`, compat) | layout skips control chars before positioned glyph submission | `PositionedGlyph` | `03-shared-layer#03.1` |
| `shared_scene` (`~ modify`) | `crates/crysirror-scene` | `glyph_run_paint` (`keep`, compat) | Paint::GlyphRun validate keeps control-char rejection | `Paint`, `GlyphRun` | `03-shared-layer#03.1` |
| `shared_lua` (`keep`) | `crates/crysirror-lua` | `lua_vm` (`keep`, compat) | Lua arenas, no state serialisation (refusal stays named) | `Lua` | - |

### 依赖边增量

| 依赖边 | Op | 契约 | 理由 | 承载叶 |
|---|---|---|---|---|
| `delivery -> preprocess` | `keep` | `asset_conversion` | 既有导入：staging 管线在 pc2android.py:48 调用 resource_preprocess（补声明消除 strict_edges 暗边） | - |
| `delivery -> census` | `+ add` | `census_scan` | 交付评估调用 census 扫描结果阻断未裁定 Open | `04-zero-open-gate#04.4` |
| `census -> preprocess` | `+ add` | `asset_conversion` | census 校验 preprocess-substitute 行的转换凭据 | `04-zero-open-gate#04.3` |

### 状态主权表（Authority / Projection）

| 状态ID | 类型 | Op | 载体 | 承载模块 | derived_from | invalidated_by | rebuilt_by | 承载叶 |
|---|---|---|---|---|---|---|---|---|
| `ledger_aoi` | `authority` | `+ add` | `crates/crysirror-aoi/open-ledger.tsv` | `engine_aoi` | - | - | - | `02-long-tail#02.1` |
| `ledger_pasture` | `authority` | `+ add` | `crates/crysirror-pasture/open-ledger.tsv` | `engine_pasture` | - | - | - | `01-docs-and-inventory#01.2` |
| `ledger_srpgstudio` | `authority` | `+ add` | `crates/crysirror-srpgstudio/open-ledger.tsv` | `engine_srpgstudio` | - | - | - | `02-long-tail#02.2` |
| `ledger_artemis` | `authority` | `+ add` | `crates/crysirror-artemis/open-ledger.tsv` | `engine_artemis` | - | - | - | `02-long-tail#02.3` |
| `ledger_bishop` | `authority` | `+ add` | `crates/crysirror-bishop/open-ledger.tsv` | `engine_bishop` | - | - | - | `02-long-tail#02.4` |
| `census_report` | `projection` | `+ add` | `staging open-census step report` | `census` | ledger_aoi/ledger_pasture/ledger_srpgstudio/ledger_artemis/ledger_bishop | load_ledger 检出任一引擎账本或状态表变更即失效 | scan_engine 重扫重建 | `04-zero-open-gate#04.2` |

## 核心逻辑增量（时序分叉与状态机异常三态）

#### 时序分叉 SEQ-GATE-SCAN：交付门禁清册扫描：分层豁免固定清单 vs 通用单层五类裁定

- **参与者**：Omega、census、engines、delivery、HumanReviewer | **等价性**：`behavioral_change` | **承载叶**：`04-zero-open-gate#04.1`, `04-zero-open-gate#04.2`, `04-zero-open-gate#04.3`, `04-zero-open-gate#04.4`
- **共享前置（shared_prefix）**：`Omega -> delivery`: 请求评估交付步骤与清册状态
- **分叉点（divergence_point）**：清册分母识别与未裁定判定方式

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | M1 门禁只检查硬编码具名清单，其余 Open 隐式豁免放行 | census 通用扫描全部清册行，逐行要求五类终态之一且证据在场，未裁定即阻断 |
| 控制流分支 | `delivery -> engines`: 按固定字符串清单核对 M1 项，未命中者视为通过（约六百项长尾 Open/SATD 无裁定仍放行）；`HumanReviewer -> delivery`: 看到「零具名 Open」宣称但清册混用多种状态词（口径不可计、不可审） | `census -> engines`: 读各引擎 open-ledger.tsv 与清册投影，计未裁定数与五类分布（拒绝任何 tier_exempt 分层豁免配置）；`delivery -> census`: 将 open-census 结果接入交付评估，未裁定>0 或存在豁免即失败；`HumanReviewer -> census`: 在审阅台核查五类分布与证据列，确认无未裁定（口径统一为五类术语） |

- **共享收尾（shared_suffix）**：`delivery -> Omega`: 输出单层零未裁定判定与步骤行

#### 状态机 SM-OPEN-ROW：清册行裁定状态机（UNADJUDICATED → 五类终态）

- **状态集**：`UNADJUDICATED`, `IMPLEMENTED`, `UNSUPPORTED`, `HOST_SUBSTITUTED`, `STATICALLY_UNREACHABLE`, `PREPROCESS_SUBSTITUTE`
- **不变量**：
  - □ 每条清册行恰有一个终态或 UNADJUDICATED；门禁只放行未裁定数为 0 的引擎
  - □ PREPROCESS_SUBSTITUTE 行必须绑定 resource_preprocess 中真实存在的转换
  - □ UNSUPPORTED 行必须携带理由且在白名单内
  - □ STATICALLY_UNREACHABLE 行必须附静态证据（调用点普查或类型库计数）

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-IMPL` (`+ add`) | `UNADJUDICATED -> IMPLEMENTED` | `裁定为游玩可达` / 证据显示该行在可玩链路被触达 / 补实现并标 implemented | 账本不写半成品行，保持 UNADJUDICATED | 无驻留态 | 补证后重扫幂等 | `02-long-tail#02.1` |
| `T-UNSUP` (`+ add`) | `UNADJUDICATED -> UNSUPPORTED` | `裁定为政策/平台拒绝` / 理由具名且归入白名单 / 账本标 unsupported 并固化白名单 | 未登记拒绝保持 UNADJUDICATED | 无驻留态 | 重扫幂等 | `01-docs-and-inventory#01.3`, `02-long-tail#02.3` |
| `T-HOST` (`+ add`) | `UNADJUDICATED -> HOST_SUBSTITUTED` | `裁定为宿主服务替代` / 宿主提供等价能力（窗口/时钟/输入/图形/文本） / 账本标 host-substitute | 账本不落半成品 | 无驻留态 | 重扫幂等 | `01-docs-and-inventory#01.2` |
| `T-UNREACH` (`+ add`) | `UNADJUDICATED -> STATICALLY_UNREACHABLE` | `裁定为静态不可达` / 附调用点普查/未调用成员计数等证据 / 账本标 unreachable 并保留证据引用 | 缺证据不落账 | 无驻留态 | 补证后重扫幂等 | `02-long-tail#02.1`, `02-long-tail#02.2`, `02-long-tail#02.4` |
| `T-PRE` (`+ add`) | `UNADJUDICATED -> PREPROCESS_SUBSTITUTE` | `裁定为资源预处理替代` / resource_preprocess 存在该格式真实转换 / 账本标 preprocess-substitute 并绑定转换 | 转换缺失时拒绝落账并阻断 | 无驻留态 | 补转换后重扫幂等 | `04-zero-open-gate#04.3`, `01-docs-and-inventory#01.2` |

## D2 域表

| 域 | 职责 | 依赖 | 被依赖方 | 接口面 | 禁止 |
|---|---|---|---|---|---|
| 01-docs-and-inventory | 统一五类裁定术语与生成工具：inventory 五引擎 profile、Pasture 宿主替代重标、Artemis 政策白名单固化 | 无 | 无 | docs/native-api/* 生成投影与 open-adjudication.md 术语口径；tools/native_api_inventory.py --check | 禁止文档与代码状态双写不一致；禁止在门禁脚本硬编码引擎专有名清单 |
| 02-long-tail | 五台引擎逐台建立 open-ledger.tsv，将全部长尾 Open/SATD/未达分母裁定归入五类终态并修文档漂移，WillPlus 零遗留回归 | 无 | 无 | 各引擎 crates/crysirror-<e>/open-ledger.tsv 账本与 SATD.md/docs 口径 | 禁止无证据的「静态不可达」或「资源预处理替代」归类；禁止删除仍具约束力的拒绝路径 |
| 03-shared-layer | 共享文本布局 GlyphRun 控制字符统一过滤与共享 Lua 快照债裁定，作为上游公共 PR 交付 | 无 | 无 | crysirror-text/crysirror-scene 共享提交边界；docs/validation/glyph-control-shared.md 行为证据 | 禁止把过滤逻辑私有化到单个引擎适配器；禁止未走共享 ADR 直接修改共享 crate 契约 |
| 04-zero-open-gate | 通用清册扫描器与单层零未裁定门禁测试、资源预处理替代绑定、delivery_gate 接入、发布文档与真机证据绑定 | 无 | 无 | skills/pc2android/scripts/open_census.py scan_engine/unadjudicated 与 tests/test_open_census_core.py | 禁止保留 M2 分层豁免分支；禁止以固定字符串清单替代通用清册扫描 |
| 05-playable-loop-remediation | 对 M1 未正确可玩闭环的引擎在 M2 一并修复：Bishop Game 场景黑屏与缺口、SRPG 渲染、Artemis 双推进与夜间异常、QLIE 长时/存档 panic；WillPlus 输入口径复核 | 无 | 无 | 各引擎适配器修复 + 真机复现/回归证据；runtime-evidence 重绑 | 禁止以具名 gap/黑屏未渲染作为通过；禁止跳过真机复现只用静态单测宣称可玩 |

## D3 波次表

| 波次 | 工作项 | 并发与合单依据 | 解锁前置 |
|---|---|---|---|
| W1 | 01-docs-and-inventory#01.1 ∥ 03-shared-layer#03.1 ∥ 04-zero-open-gate#04.1 ∥ 05-playable-loop-remediation#05.1 ∥ 05-playable-loop-remediation#05.2 ∥ 05-playable-loop-remediation#05.3 ∥ 05-playable-loop-remediation#05.4 ∥ 05-playable-loop-remediation#05.5 ∥ 05-playable-loop-remediation#05.6 ∥ 05-playable-loop-remediation#05.7 ∥ 05-playable-loop-remediation#05.8 | 拓扑波次自动推导与触碰集合单 | S5 主动审阅 --ack 签字与首日红在档 |
| W2 | 01-docs-and-inventory#01.2 ∥ 01-docs-and-inventory#01.3 ∥ 01-docs-and-inventory#01.4 ∥ 02-long-tail#02.1 ∥ 02-long-tail#02.2 ∥ 02-long-tail#02.4 ∥ 02-long-tail#02.5 | 拓扑波次自动推导与触碰集合单 | W1 前置叶完成落账 |
| W3 | 02-long-tail#02.3 ∥ 03-shared-layer#03.2 | 拓扑波次自动推导与触碰集合单 | W2 前置叶完成落账 |
| W4 | 04-zero-open-gate#04.2 | 拓扑波次自动推导与触碰集合单 | W3 前置叶完成落账 |
| W5 | 04-zero-open-gate#04.3 | 拓扑波次自动推导与触碰集合单 | W4 前置叶完成落账 |
| W6 | 04-zero-open-gate#04.4 | 拓扑波次自动推导与触碰集合单 | W5 前置叶完成落账 |
| W7 | 04-zero-open-gate#04.5 | 拓扑波次自动推导与触碰集合单 | W6 前置叶完成落账 |
| W8 | 04-zero-open-gate#04.6 | 拓扑波次自动推导与触碰集合单 | W7 前置叶完成落账 |

## D4 合并规则

### 叶级精确写面

- `01-docs-and-inventory#01.1`：`tools/native_api_inventory.py`, `tests/test_open_census_inventory.py`
- `01-docs-and-inventory#01.2`：`crates/crysirror-pasture/open-ledger.tsv`, `crates/crysirror-pasture/SATD.md`, `crates/crysirror-pasture/README.md`, `crates/crysirror-pasture/src/rules.rs`, `crates/crysirror-pasture/tests/open_ledger.rs`, `docs/native-api/pasture.md`, `tests/test_open_census_pasture.py`
- `01-docs-and-inventory#01.3`：`crates/crysirror-artemis/src/host_map.rs`, `crates/crysirror-artemis/tests/open_ledger.rs`, `docs/native-api/artemis.md`, `tests/test_open_census_artemis.py`
- `01-docs-and-inventory#01.4`：`docs/native-api/open-adjudication.md`, `tests/test_open_census_vocab.py`
- `02-long-tail#02.1`：`crates/crysirror-aoi/open-ledger.tsv`, `crates/crysirror-aoi/SATD.md`, `crates/crysirror-aoi/README.md`, `crates/crysirror-aoi/tests/open_ledger.rs`, `docs/native-api/aoi.md`, `tests/test_open_census_aoi.py`
- `02-long-tail#02.2`：`crates/crysirror-srpgstudio/open-ledger.tsv`, `crates/crysirror-srpgstudio/SATD.md`, `crates/crysirror-srpgstudio/tests/open_ledger.rs`, `docs/native-api/srpgstudio.md`, `tests/test_open_census_srpg.py`
- `02-long-tail#02.3`：`crates/crysirror-artemis/open-ledger.tsv`, `crates/crysirror-artemis/SATD.md`, `crates/crysirror-artemis/README.md`, `crates/crysirror-artemis/tests/open_ledger.rs`, `docs/native-api/artemis.md`, `tests/test_open_census_artemis.py`
- `02-long-tail#02.4`：`crates/crysirror-bishop/open-ledger.tsv`, `crates/crysirror-bishop/SATD.md`, `crates/crysirror-bishop/README.md`, `crates/crysirror-bishop/tests/open_ledger.rs`, `docs/native-api/bishop.md`, `tests/test_open_census_bishop.py`
- `02-long-tail#02.5`：`crates/crysirror-willplus/open-ledger.tsv`, `docs/native-api/willplus.md`, `tests/test_open_census_willplus.py`
- `03-shared-layer#03.1`：`crates/crysirror-text/src/lib.rs`, `crates/crysirror-scene/src/layer.rs`, `crates/crysirror-text/tests/glyph_control.rs`, `docs/validation/glyph-control-shared.md`, `tests/test_open_census_glyph.py`
- `03-shared-layer#03.2`：`crates/crysirror-bishop/SATD.md`, `crates/crysirror-bishop/open-ledger.tsv`, `docs/native-api/open-adjudication.md`, `tests/test_open_census_snapshot.py`
- `04-zero-open-gate#04.1`：`skills/pc2android/scripts/open_census.py`, `tests/test_open_census_core.py`
- `04-zero-open-gate#04.2`：`tests/test_open_census_core.py`, `tests/test_zero_open_gate.py`
- `04-zero-open-gate#04.3`：`skills/pc2android/scripts/resource_preprocess.py`, `skills/pc2android/scripts/open_census.py`, `tests/test_resource_preprocess.py`, `tests/test_open_census_preprocess.py`
- `04-zero-open-gate#04.4`：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/open_census.py`, `tests/test_open_census_delivery.py`, `tests/test_delivery_path.py`
- `04-zero-open-gate#04.5`：`skills/pc2android/CHANGELOG.md`, `skills/pc2android/README.md`, `tests/test_open_census_release.py`
- `04-zero-open-gate#04.6`：`openspec/changes/m2-zero-unadjudicated-open/acceptance/runtime-evidence.tsv`, `tests/test_open_census_evidence.py`, `tests/test_delivery_path.py`
- `05-playable-loop-remediation#05.1`：`crates/crysirror-bishop/src/vm.rs`, `crates/crysirror-bishop/src/adapter.rs`, `crates/crysirror-bishop/src/image.rs`, `tests/test_playable_loop_bishop.py`
- `05-playable-loop-remediation#05.2`：`crates/crysirror-bishop/src/vm.rs`, `crates/crysirror-bishop/src/title_scene.rs`, `crates/crysirror-bishop/src/units/mod.rs`, `tests/test_playable_loop_bishop.py`
- `05-playable-loop-remediation#05.3`：`crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/src/script_js.rs`, `crates/crysirror-srpgstudio/src/picture.rs`, `tests/test_playable_loop_srpg.py`
- `05-playable-loop-remediation#05.4`：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/bindings.rs`, `tests/test_playable_loop_artemis.py`
- `05-playable-loop-remediation#05.5`：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/host_map.rs`, `tests/test_playable_loop_artemis.py`
- `05-playable-loop-remediation#05.6`：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/save.rs`, `crates/crysirror-artemis/src/host_map.rs`, `tests/test_playable_loop_artemis.py`
- `05-playable-loop-remediation#05.7`：`crates/crysirror-qlie/src/machine.rs`, `crates/crysirror-qlie/src/adapter.rs`, `crates/crysirror-qlie/src/expression.rs`, `tests/test_playable_loop_qlie.py`
- `05-playable-loop-remediation#05.8`：`crates/crysirror-willplus/src/message.rs`, `tests/test_playable_loop_willplus.py`

### 架构禁止依赖边

- 禁止依赖边 `census -> delivery`：扫描器为底层模块，禁止反向导入交付评估器
- 禁止依赖边 `census -> inventory`：门禁只读账本投影，禁止反向依赖文档生成器

## D5 三级验收

- 一级直译症状锚：`CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v`（首日红日志 `acceptance/red/m2-open-census-day1.log`）
- 域级规格验收：各域 `specs/*/spec.md` 场景与 `acceptance/claims.tsv` 双向闭合
- 叶级三锚验收：每叶绑定正锚、负锚与非测试消费者锚并经 `leaf done` 落账

## 约束

- [C101] (MUST, witness=test) 通用清册五类裁定扫描器：当 扫描引擎清册，则 未知类别或空证据行被拒且未裁定计数准确
- [C102] (MUST, witness=test) 单层零未裁定门禁：当 对六台引擎 live 清册单层扫描，则 未裁定数为 0 且分层豁免被拒
- [C103] (MUST, witness=test) 资源预处理替代绑定：当 账本标注 preprocess-substitute，则 对应转换须在 resource_preprocess 真实存在
- [C104] (MUST, witness=test) 交付门单层规则接入：当 评估交付步骤，则 任何未裁定或豁免配置均阻断交付
- [C105] (MUST, witness=test) 发布文档口径：当 读取 README/CHANGELOG，则 文档记录单层零未裁定口径且无豁免声明
- [C106] (MUST, witness=test) 真机证据绑定：当 校验 runtime-evidence.tsv，则 artifact 与 installed SHA 一致且 gap=0
- [C107] (MUST, witness=test) inventory 五引擎 profile：当 运行生成/检查，则 五个 profile 生成投影且漂移被拦截
- [C108] (MUST, witness=test) Pasture 宿主替代重标：当 扫描 BEHAVIOURS，则 13 条 Open 行归入终态且无回流 Open
- [C109] (MUST, witness=test) Artemis 政策拒绝白名单：当 扫描 host_map，则 23 项 Unsupported 固定白名单且未登记拒绝被拒
- [C110] (MUST, witness=test) 五类裁定术语口径：当 校验术语文档，则 五类术语与反例齐备且无混用状态词
- [C111] (MUST, witness=test) Aoi 长尾裁定：当 扫描 Aoi 清册与账本，则 全部行有终态且重开 Open 被拒
- [C112] (MUST, witness=test) SRPG 长尾裁定：当 扫描 SRPG 清册与账本，则 全部行有终态且重开 Open 被拒
- [C113] (MUST, witness=test) Artemis 长尾裁定：当 扫描 Artemis 清册与账本，则 全部行有终态且重开 Open 被拒
- [C114] (MUST, witness=test) Bishop 长尾裁定：当 扫描 Bishop 清册与账本，则 全部行有终态且重开 Open 被拒
- [C115] (MUST, witness=test) WillPlus 零遗留：当 扫描 WillPlus 清册，则 零 Open/零 Partial 保持
- [C116] (MUST, witness=test) 共享 GlyphRun 控制字符过滤：当 非 M1 引擎提交控制字符，则 共享布局过滤且场景层拒绝仍在
- [C117] (MUST, witness=test) 共享 Lua 快照债裁定：当 检查快照拒绝路径，则 具名拒绝保持且账本归档
- [C118] (MUST, witness=test) Bishop Game 场景渲染修复：当 进入 Bishop 游玩场景，则 背景与场景图真实渲染且非黑屏
- [C119] (MUST, witness=test) Bishop 游玩缺口闭环：当 检查 Bishop 菜单/存读/回溯等项，则 可实现项闭环，确无项转 absent，无 open gap
- [C120] (MUST, witness=test) SRPG Studio 渲染对齐：当 进入 SRPG 游玩场景，则 场景图与地图渲染真实且非占位框
- [C121] (MUST, witness=test) Artemis 按压只推进一条对白：当 一次物理按压，则 仅消耗一次 @ 点击等待，不连跳两条
- [C122] (MUST, witness=test) Artemis 夜间场景不再异常卡死：当 游玩到夜间场景，则 无异常卡死并完成该场景
- [C123] (MUST, witness=test) Artemis 具名 gap 复核闭环：当 检查 Artemis 16 项具名 gap，则 可实现项实现，确无项 absent，无 open gap
- [C124] (MUST, witness=test) QLIE 长时/存档无 native session panic：当 长时游玩或进入存档界面，则 无内存泄漏/访问冲突 panic 并完成存读
- [C125] (MUST, witness=test) WillPlus 指针驱动菜单复核：当 以指针点击驱动 WillPlus 标题/菜单，则 真实可玩证据成立，harness 口径一致
