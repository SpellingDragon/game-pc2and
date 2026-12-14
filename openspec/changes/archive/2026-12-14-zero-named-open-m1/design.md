# Design: zero-named-open-m1

## D1 症状三件与 M1/M2 边界裁决

### 症状三件（用户原话锚定）
1. **问题定义**：用户实机安装《新説魔法少女》冷启动黑屏近一分钟且整局无音乐；盘点证实六台 `~/Downloads` CrySirror 包（Aoi、Pasture、Artemis、SRPG Studio、Bishop、WillPlus）均带未闭环的具名 Open / `Partial`——**用户裁决：所有具名 Open 均视为未达标交付；本次只做 M1，M2 待 M1 完成并提交后另起变更推进；现有未达标包先移出 `~/Downloads`，文档在变更完成后统一更新；严格遵守多级规划且共享层改动逐项报批**。后续用户补充反馈基于 KiriKiri2/KAG3 + HY-MT3 打包的实机 APK 遇 `\b`（`0x08`）触发 `I/O: invalid positioned glyph` 致命崩溃，经实证现有修复无法拦截或容错，遂修订本变更增设域 `09-glyph-control-and-l10n-guard` 一并闭环。
2. **直译测试草案（用户视角端到端）**：
   - 静态门禁直译锚（`tests/test_zero_open_gate.py`）：对六台引擎逐一机检 M1 清零契约——M1 清单内的音频、原生存读档、核心玩法、可达菜单/按键、视效转场不得处于 `Open`/`Pending`/`Partial` 状态；验收 `delivery-steps.tsv` 中引擎自身未实现项不得以 `gap` 放行。**首日即红（6/6 全红）**。
   - 控制字符与译文清洗直译锚（`tests/test_glyph_control_l10n_guard.py`）：对 HY-MT3 校验、`localization_table`/`krkr_localization` 回写闸门以及 `crysirror-krkr`/`crysirror-willplus` `glyph_run` 防御逐层校验——`\x08oxed{`、非法 `Cc` 控制符与结构化泄漏首日即红，修复后全层拦住且 `bold=true` 绘制 `"\b"` 零崩溃。
   - 真机五平面直译锚（`tests/test_delivery_path.py`）：每台最终交付 APK 在设备/模拟器上完整通过「控制面 + 菜单/模态/存读面 + 翻译面 + 游玩核心循环面 + **音频实机非静音面**」，零具名 Open 错误、零 `Blocked` 停机，且 `runtime-evidence.tsv` 绑定当前源码与安装 APK SHA-256；用户反馈 KiriKiri 样本额外在模拟器实操推进经过原崩溃点（`seal_094_08.ks` → `seal_094_10.ks#79`）截屏并绑定 SHA-256。
3. **必答一问预答**（“本变更全部完成后，用户还会拿到带 M1 具名 Open、静音、不可存读或一按按钮/进主玩法就停机的交付包吗？”）：**不会**。门禁脚本与五平面真机验收同时拦截任何 M1 具名 Open 与静音包；且 M2 长尾分母单独造册结转，绝不在 M1 伪装关闭。

### M1 vs M2 冻结边界与契约常数
- **M1 清零范围**：六台引擎所有直接影响玩家实机可玩闭环的具名 Open / `Partial`——① 全音频（BGM + SE + 语音实机发声及淡入淡出）② 原生存读档闭环与可达菜单/设置/回标题 ③ 核心玩法循环推进不撞 Open/Blocked ④ 实机可达按键/虚拟键映射 ⑤ 可达视效/精灵/转场/动画/视频（其中涉及共享 crate 的项一律经 `◉ 共享层报批`）。
- **M2 结转范围（显式造册、M1 不伪装关闭）**：经静态/运行时实证目标游戏主流程不触达的冷门分母、调试/剖析/编辑器接口、跨平台安全拒绝项（如 `callShellExecute`/`purchase`/`trophy`）与主机宿主矩阵（PS Vita/Switch）。
- **共享层报批不变量**：在未获用户针对具体共享能力提交的明示批准前，所有域工作树对 `crates/crysirror-{core,runtime,text,audio,image,scene,lua}/` 的 diff 必须为空；获批后的共享层改动须按 ADR 独立成提交、更新 `docs/api` 并跑全仓回归。
- `[K1]` 未达标旧交付 APK 暂存子目录 ≔ `unqualified-staging-2026-12-12`
- `[K2]` M1 门禁模式标识符 ≔ `zero-named-open-m1-gate`

## D2 域表（9 域，同波并发触碰集 T 零相交；跨阶段复用路径按 DAG 顺序或 Ω 串行错峰）

| 域 | 职责 | 触碰集 T（写集） | 依赖 | 共享层报批点（◉） |
|---|---|---|---|---|
| 01-delivery-gate | 移出 `~/Downloads` 六台未达标包至 `[K1]` 暂存、落盘首日红锚测试、升级五平面验收与 `[K2]` 零 Open 门禁契约 | `tests/test_zero_open_gate.py`, `tests/test_delivery_path.py`, `skills/pc2android/README.md`, `skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/crysirror_pad.py` | 无 | 无 |
| 02-willplus-m1 | 清零 `crysirror-willplus` 全部 8 项 `Partial` 并补齐集成单测与文档 | `CRYSIRROR_SOURCE`: `crates/crysirror-willplus/`, `docs/native-api/willplus.md` | 无 | 无 |
| 03-aoi-m1 | 清零 `0x40` BGM、`dragon.sav` 原生存读、UI 菜单 `0x60..0x81`、精灵/转场 `0x52`/`0x53`、`0x07` 等待与 `0xe1` 视频 | `CRYSIRROR_SOURCE`: `crates/crysirror-aoi/`, `docs/native-api/aoi.md` | 无 | `03.5` `iv50` 共享视频解码（◉） |
| 04-pasture-m1 | 清零画廊/委托/网络/技能四屏 Open、`examination-flow` 体检核心循环与 `patient-records`/`choice-menus`、游玩路径调度/命令、`save.dat` 恢复、10 动态音频点 | `CRYSIRROR_SOURCE`: `crates/crysirror-pasture/`, `docs/native-api/pasture.md` | 无 | 无 |
| 05-srpgstudio-m1 | 合入已测绿音频（垂直切片）、清零 `LoadSaveManager` 12 入口、战备/战斗地图闭环、事件指令体求值与参数、核心 `ROOT_MEMBERS` Open 与按键/设置/回标题 | `CRYSIRROR_SOURCE`: `crates/crysirror-srpgstudio/`, `docs/native-api/srpgstudio.md` | 无 | 无 |
| 06-artemis-m1 | 清零音频淡入淡出、`ui.asb` `load`/`qsave`/`qload`/`blog` 与键位路由、原生存档/Pluto、转场/动画/视频及可达 Open tags | `CRYSIRROR_SOURCE`: `crates/crysirror-artemis/`, `docs/native-api/artemis.md` | 无 | `06.3` 共享 Pluto/Lua5.1（◉）、`06.4` 共享转场/视频（◉） |
| 07-bishop-m1 | 清零 BGM/SE/语音 `crysirror_audio` 绑定、原生存读 `OutputData`/`InputData`、消除 Game `Blocked` 停机、选项 `0x33`/`0x34`、设置菜单与六单元交互/回标题、`.layout` 动画 | `CRYSIRROR_SOURCE`: `crates/crysirror-bishop/`, `docs/native-api/bishop.md` | 无 | 无 |
| 08-integration-and-delivery | 按台合并至 `fork-main-integration` + 独立 PR、六台 APK 重建与五平面真机重验、放行入 `~/Downloads`、统一更新 `CHANGELOG.md` 等对外文档 | `fork-main-integration`, `skills/pc2android/CHANGELOG.md`, `acceptance/runtime-evidence.tsv`（与 `09.4` 由 Ω 串行写入） | 01-delivery-gate#01.3、09-glyph-control-and-l10n-guard#09.2 | 无 |
| 09-glyph-control-and-l10n-guard | 纳入用户反馈 KiriKiri `\x08` `invalid positioned glyph` 崩溃：HY-MT3 非法控制字符与结构化泄漏拦截、本地化表/适配器回写安全闸门、`crysirror-krkr` 与 `crysirror-willplus` `glyph_run` 零共享改动防御及 KiriKiri 样本模拟器关键路径复现 | `skills/pc2android/scripts/{pc2android.py,think_leak.py,localization_table.py,krkr_localization.py}`, `tests/test_glyph_control_l10n_guard.py`, `acceptance/runtime-evidence.tsv`, `acceptance/runtime-evidence-krkr.tsv`, `CRYSIRROR_SOURCE`: `crates/crysirror-krkr/src/natives.rs`, `crates/crysirror-krkr/tests/`, `crates/crysirror-willplus/src/vm.rs`, `crates/crysirror-willplus/tests/`（按阶段错峰复用已完结的 `01`/`02` 路径，并与 `08` 由 Ω 串行写入 `runtime-evidence.tsv`） | 01-delivery-gate#01.2、02-willplus-m1 | 无（零共享 crate 改动） |

> 注：D2「依赖」列遵循 `wave.py` 域级公共前置语法（`08` 全域共享 `01-delivery-gate#01.3` 与 `09-glyph-control-and-l10n-guard#09.2`；`09` 挂载 `01-delivery-gate#01.2` 与已完结的 `02-willplus-m1`，确保跨阶段复用 `pc2android.py` 与 `crysirror-willplus/src/vm.rs` 零并发冲突）。`08` 域逐叶差异前置（`08.1` 另挂 `02-willplus-m1#02.3 ∧ 09-glyph-control-and-l10n-guard#09.3`、`08.2`–`08.6` 各挂对应引擎末叶、`08.7` 另挂 `08.1..08.6 ∧ 09-glyph-control-and-l10n-guard#09.4`）下沉至 `changes/08-integration-and-delivery/tasks.md`，避免域级整波阻塞；`08` 与 `09.4` 对 `acceptance/runtime-evidence.tsv` 的写入由 Ω 单模拟器串行调度错峰执行。

## D3 波次表（波次 = 汇报分组；解锁 = 依赖叶入基线，禁止整波等待）

| 波次 | 包含任务 | 启动门与并发语义 |
|---|---|---|
| **W0 门禁与垂直切片** | `01.1`（移出未达标包暂存）、`01.2`（首日红锚门禁脚本落盘）、`05.1`（SRPG 音频垂直切片提交与验证） | 规划自审 S5 通过即启动；`01.1`/`01.2` 与 `05.1` 触碰集零相交 |
| **W1 音频与低债清零** | `01.3`（harness 升级五平面+WillPlus）、`02.1`–`02.3`（WillPlus 8 Partial 全清）、`03.1`（Aoi BGM）、`04.1`（Pasture 10 动态音频+四屏 Open）、`06.1`（Artemis 音频淡入淡出+路由）、`07.1`（Bishop 音频接线） | `01.2` 门禁完成即按 crate 专属目录并发派发 `implement` 子代理写码，编译/测试由 Ω 统一串行调度 |
| **W2 原生存读与核心玩法** | `03.2`–`03.4`（Aoi 原生存读/UI/精灵转场）、`04.2`–`04.4`（Pasture 体检核心循环/剧情命令/`save.dat`）、`05.2`–`05.5`（SRPG 存读/地图战备/事件体/核心 root+按键）、`06.2`（Artemis 可达 Open tags）、`07.2`–`07.5`（Bishop 存读/消除 Blocked/选项/设置与动画）、`09.1`–`09.3`（控制字符/结构化泄漏校验、回写闸门与 `krkr`/`willplus` 渲染防御） | 叶粒度解锁：某引擎 W1 叶回收即刻派发该引擎 W2 子代理写码，`09.1`/`09.3` 在 `01.2` 后与剩余引擎叶并发写码；编译/测试由 Ω 串行调度 |
| **W3 共享层报批项** | `03.5`（Aoi `iv50` 视频，◉）、`06.3`（Artemis Pluto/Lua5.1 原生存档，◉）、`06.4`（Artemis 转场/动画/视频，◉） | 每一项进入写码前必须停在法定停点 `◉ 共享层报批`，经用户逐项批复共享层方案后再实施 |
| **W4 逐台集成与五平面真机验收** | `08.1`–`08.6`（六台各自集成、建包、五平面真机重验、独立 PR、达标放行入 `~/Downloads`）、`09.4`（KiriKiri 用户反馈样本重建与模拟器关键路径实操验收） | 某台引擎自身全部 M1 叶、`01.3` 与 `09.2`（WillPlus 另需 `09.3`）完成即解锁该台验收叶；`09.4` 在 `09.1`–`09.3` 完成后解锁；编译、打包与单模拟器跑机全部由 Ω 统一串行调度 |
| **W5 统一文档与收口** | `08.7`（六台与 `09.4` 全达标后统一更新 `CHANGELOG.md`、核对 `README.md` 与冻结 M2 结转清册）+ `F1`–`F4` | 严格满足用户要求“完成变更后再更新文档” |

## D4 合并规则、资源纪律与工作树复用

1. **单集成工作树与资产复用纪律（磁盘紧张硬约束）**：
   - 严禁为六台引擎分别克隆独立 worktree 或创建多份 Rust `target/` 目录；全部引擎开发统一复用单一 CrySirror 集成工作树（通过环境变量 `CRYSIRROR_SOURCE` 指向基于 `fork-main-integration` `9a7d1631` 且已含测绿 SRPG 音频与 `--release` 缓存的集成树），只按 crate 目录（`crates/crysirror-{willplus,aoi,pasture,srpgstudio,artemis,bishop,krkr}/`）划分互不重叠的写白名单。
   - **开发与资源解耦**：代码逆向与修改尽量派发 `implement` 子代理并发完成（每代理限定单 crate 源码读写，**禁止子代理自行运行 `cargo build`/`cargo test`/APK 打包/模拟器操作**）；所有占用计算与存储资源的重操作（`cargo test --release`、APK 构建、资源转码、单模拟器真机验收）**全部由 Ω 统一串行调度**，严防多编译并发抢占 CPU/磁盘或污染共享 `target/`。
   - 打包与真机验证复用已有集成库资产与统一缓存目录，不重复拷贝大体积游戏目录与中间产物。
2. **共享层保护规则**：每次合并与提交前执行 `git diff 9a7d1631..HEAD -- crates/crysirror-{core,runtime,text,audio,image,scene,lua}/` 检查；凡无对应用户 `◉ 共享层报批` 记录的共享层 diff 一律拒合。获批的共享能力须走独立提交与独立 PR，并重生成 `docs/api`。
3. **资产卫生守卫**：任何代码、测试、文档与提交不得引入游戏文本/二进制/字体/个人路径（`/Users/`、`~/Downloads`、`/tmp/wt-`）。
4. **验证与提交永不串联**：每次 `cargo test --release` / `python3 -m unittest` 由 Ω 独立串行执行并核实 exit 0 与非空计数（`N passed`，禁止 `0 passed`），再单独执行按路径精确 `git add` + `git commit`（每台引擎单独整理至其 PR 分支）。
5. **文档更新时机**：在 `08.1`–`08.6` 与 `09.4` 全部过门前，不得修改 `skills/pc2android/CHANGELOG.md` 宣称交付达标；待六台与 KiriKiri 反馈样本全部重验过门后由 `08.7` 统一更新发布文档并勘误 `v2.8.1`。

## D5 三级验收矩阵

| 层级 | 验收对象 | 判据与命令 |
|---|---|---|
| **L1 单元与合成回归** | 每个域叶与修改模块 | Rust：`cargo test --release -p crysirror-<engine> -- <test_filter>`（exit 0 ∧ `N passed` ∧ 非 `0 passed`）；Python：`python3 -m unittest <module.Case.test> -v`（exit 0）；新改并发/状态机用例重复运行 ≥10 次 |
| **L2 静态零 M1-Open 与零售套件门禁** | 每台引擎 M1 清零契约 | `python3 -m unittest tests.test_zero_open_gate -v`（六台引擎 M1 零 Open/Partial 全部绿灯）+ 各引擎 `cargo test --release -p crysirror-<engine>` 带零售目录环境变量全绿 + `validate.sh closure/claims/constants` 全绿 |
| **L3 真机五平面互动路径验收** | 六台最终交付 APK | `PC2A_PAD_INPUT=1 python3 -m unittest tests.test_delivery_path -k <engine> -v`：控制面 + 菜单/模态/存读面 + 翻译面 + 核心玩法面 + **音频实机非静音面**全部通过，引擎侧 `gap == 0`（仅实证原游戏无此项记 `absent`），零 Open/Blocked 错误，`validate.sh runtime-evidence` 绑定源码/APK/安装态同一 SHA-256 |

## D6 风险与 M2 结转清册策略

- **风险 1（共享层报批阻塞）**：若用户在 `◉` 停点拒绝某共享 crate 改动（例如拒绝引入 `iv50` 视频解码器或 Pluto 序列化），不得暗自跳过或弱化门禁；立即停在 `◉ 重大取向裁定`，给出候选处置（改写为外部转码预处理 / 明确调整 M1 范围至 M2 / 另设独立共享层变更）。
- **风险 2（Bishop / SRPG 工作量密度高）**：两台核心玩法与脚本指令体量最大，W2 内部按「音频 → 存读 → 主循环阻断点 → 菜单/按键」切分为独立可测叶，避免 R4 偏大孙任务，逐叶落地、逐叶验收。
- **风险 3（WillPlus 零售语料与基线）**：`九人-CrySirror.apk` 需核对原始未打包游戏源目录位置以便重建；若原始目录需用户提供路径，停在 `◉ 资源门缺凭据` 报请确认，不编造输入。
- **M2 结转清册**：六个引擎域的 `design.md` 均设「M2 结转清册」专节，逐项登记本档不处理的冷门分母/长尾导出/调试指令，供 M1 归档提交后直接作为 M2 新档输入。
