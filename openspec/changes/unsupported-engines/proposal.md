# Proposal: unsupported-engines

## Why

用户原话（逐字，症状编号 S1–S7 与各域叶行「溯源」一致）：

- S1「梳理一下目前download下还不支持的游戏引擎有哪些」
- S2「对于不支持的引擎，评估支持难度」
- S3「1 2 3 4 并行分头做，在pc2and立openspec，改crysirror，你来协调和验证」
  （1–4 = S2 评估给出的推荐顺序：①天狗之廊 Unity ②卧底治安官 Unity ③Bishop 黑教室 ④Aoi/NekoPack）
- S4（S1 裁决，首轮）Unity 路线「只做天狗之廊」；④「两个独立域并行」；「完整 adopt 契约」；症状锚「APK 真机启动到标题」
- S4′（2026-12-05 追加裁决，逐字）「我不装unity，必须激活的话可以先移除。其他不需要我的许可，自行派发并驱动完成」→ Unity 域整体移除；其余全程自主推进至法定停点。
- S5（既有原则，`pc2and 项目最大原则：全自动与自愈流程`）工具链缺失时自动补齐，只有无法自动的步骤才停。
- S6（既有裁决，`修复完成后需要独立提交PR给crysirror原仓库`）CrySirror 改动以独立 PR 上游，从个人 fork 发出。
- S7（S3 原话中的角色定义）「你来协调和验证」→ Ω ≡ 编排者：集成与裁决的唯一越域者，代理汇报须经 Ω 复验。
- S8（2026-12-05 追加裁决，逐字）「新说魔法少女、七人 The Motion、NekoPack都需要独立完成接入」→ 三者各立独立域接入：`06-srpgstudio-adapter`（新说魔法少女）、`07-artemis-adapter`（七人 The Motion；Artemis Engine Rev.3083）、`08-prison-adapter`（cabi；用户称 NekoPack，引擎身份以探针为准——PDB 工程名 `Prison`；接入形态为逻辑移植类，非脚本 VM）。

现状事实（2026-12-05 实测 ⊢）：

- `detect_engine` 对下列目录全部返回 `unknown`：`~/Downloads/黑教室`、`~/Downloads/巢作龙`（cabi、Unity 的天狗之廊与卧底治安官同为 `unknown`，均已移出范围）。
- 黑教室：Bishop 引擎，`.bsa` 归档头为明文 `BSArc` + `BSS-Graphics` 段名；包内含 `COPYING_lua`，脚本系统为 Lua；15 个 `.bsa`，单个最大 1.6 GB。
- 巢作龙：Aoi/AGS 引擎，`AGS.dll`/`AoiLib.dll`/`AoiOgg.dll`；**19** 个 `*.vfs` 共 531,528,773 B（初记 10 系 `head` 截断，2026-12-05 复点更正），段魔数 `AOIBOX8`/`AOIEV8`，文件表明文（`ANI_A00A.iph`）；`dragon.sav` 是目录。
- CrySirror 共享格式现状 ⊢：`crysirror-formats-arc` **已实现** `aoi/vfs`（`legacy/e.rs`）、`aoi/agf` 与 `aoi/iph`（`images_c.rs`）、`aoi/aog`（`files.rs`），且无任何适配器消费——Aoi 的格式层现成，缺口只在脚本 VM。Bishop 的格式在共享 crate 中无实现（cabi 已移出，不计）。
- cabi（用户称 NekoPack）：初由 `.tad` + `.hlsl` + `system/system.dat` 推定为 NekoPack，规划期静态探针**证伪了"脚本化引擎"前提**——包内无任何脚本载体，剧情文本以 UTF-16 硬编码在 `game.exe`，属原生逻辑经营 SLG；08.1 探针进一步确证引擎身份为 **Prison**（PDB/UTF-16 `Prison`，零 `NEKO` 签名，D3D11/D2D/XAudio2 栈），原生逻辑 876 函数 / 294 KB，移植规模 L、可行。依 S8 在 08 域以逻辑移植形态接入；`.tad` 契约已确证：`<数量> q<字节长> q` + PNG 字节流串联（210/210 同形）。
- 前人成果检索 ⊢：GARbro `ArcFormats/Bishop/{ArcBSA,ArcBSC,ArcPK,ImageBSG,ImageGSA}.cs`、`ArcFormats/Aoi/{ArcBOX,ArcVFS,AudioAOG,ImageAGF}.cs`（`ArcVFS` Tag 为 `VFS/AOI`）、`ArcFormats/Nekopack/ArcNEKO{,2,3}.cs`；GARbro **无** `.tad` 图片解码器；VNTranslationTools `Scripts/` **无**这三者的脚本实现。
- 上游先例 ⊢：`883f732e Add CMVS and CVNS engine adapters` 单提交自含 crate + `crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/cmvs.rs}` + 文档——本变更两份 PR 对齐此形态；新增工作区 crate 还需根 `Cargo.toml` 的 members 行（同属 PR 级共享面）。
- CrySirror 分析边界 ⊢：`docs/ENGINE_ONBOARDING.md`「Analysis permissions do not authorize execution of an original EXE/DLL, emulator, debugger target or shader compiler」→ 仅静态检查。

## What Changes

- **changes/02-bishop-adapter**（黑教室）：CrySirror 新增 `crysirror-bishop` 工作区 crate，adopt 模式——`.bsa` 归档读取、`.bsg/.gsa` 图片解码、Lua 脚本系统与原生 syscall 契约；自含 launch 注册与探测；独立 PR 上游。
- **changes/03-aoi-adapter**（巢作龙）：CrySirror 新增 `crysirror-aoi` crate，adopt 模式——`VFS/AOI` 归档、`AGF` 图片、`AOG` 音频、脚本 VM 契约；自含 launch 注册与探测；独立 PR 上游。
- **changes/06-srpgstudio-adapter**（新说魔法少女，S8）：CrySirror 新增 `crysirror-srpgstudio` crate，adopt 模式——**SRPG Studio 1.316（SapphireSoft）**：`SDTS` 记录库（分记录 CryptoAPI 加密，密钥派生待静态恢复）、`SRTS` 媒体池、255 个 UTF-16LE JavaScript 脚本运行于 Windows JScript，宿主 API 为嵌入 typelib `MyScriptLib`/`IRootItem`（实测调用面 `root.*` 101 成员 + `ScriptCall_*` 27）；JS 运行时选型与"不带入第二套通用引擎"的关系在域文档裁决；独立 PR 上游。
- **changes/07-artemis-adapter**（七人 The Motion，S8）：CrySirror 新增 `crysirror-artemis` crate（引擎名待探针），adopt 模式——`pf8.` 分卷归档、Lua（luabind）脚本系统与原生绑定面；独立 PR 上游。
- **changes/08-prison-adapter**（cabi，S8）：以**逻辑移植**形态接入——`.tad` 图片（契约已确证）、`system.dat` 数据表、exe 内嵌文本与原生游戏逻辑的逆向复刻；独立 PR 上游；形态与 VM 适配器不同，验收以域文档为准。
- **changes/05-integration**（Ω 单写）：`pc2android.py` 引擎检测表接线、各游戏的端到端症状锚、fork main 集成分支、各上游 PR 的时序、文档与 CHANGELOG。

## Non-Goals

- Unity 全线（天狗之廊 2022.3、卧底治安官 6000.0）——S4′ 裁决移除：用户不装 Unity Editor，而构建必须账号激活。另注：天狗之廊的明文日文在全部资源文件中严格判据实测不存在（剧本压缩于 UnityFS bundle 或加密），可翻译性未证实；卧底治安官自带简体中文（`Locale/zh-CN/LocaleData.json`），是移植问题而非本地化问题。Unity 重打包路线如需重启，另立变更。
- cabi（用户称 NekoPack）——规划期探针证实**非脚本化引擎**（文本硬编码 exe、原生逻辑 SLG），不存在"VM 适配"对象；依 S8 改以**逻辑移植**形态独立接入（域 08），`changes/04-prison-adapter/` 保留为该结论的证据档。
- （S8 已撤回）七人 The Motion 与新说魔法少女原列为非目标，现各立域 07/06 接入；"从零无前人"的风险评级不变，由 W0 探针量化。
- 各适配器的 Integrated 模式、以及既有适配器语义的任何改动。
- 各引擎的文本翻译（本变更只到「APK 启动到标题」；翻译管线接入待各适配器合入后另立变更）。
- `pc2android.py` 中与两个引擎无关的既有行为；用户在途的 krkr/willplus 本地化 WIP。
- Windows 真机验证：本机为 macOS，构建产物以 Android 模拟器验收。

## Impact

- Affected specs: 新增 `orchestration`（一级）与 `bishop-adapter`、`aoi-adapter`、`srpgstudio-adapter`、`artemis-adapter`、`prison-adapter`、`engine-onboarding` 各域级规格（`changes/04-prison-adapter/specs/` 随域停用，不转正）。能力重叠检索 ⊢：主 specs 现有 `localization-core`、`qlie-*`、`rpgm-translation`、`translation-defaults`、`studio-options-catalog`、`release-docs`，均不覆盖这两个引擎 → 裁决为 ADDED 而非 MODIFIED。
- Affected code:
  - game-pc2and：`skills/pc2android/scripts/pc2android.py`、`tests/test_engine_onboarding.py`(新)、`skills/pc2android/{SKILL.md, CHANGELOG.md}`、`README.md`、`README.zh-CN.md`、`.github/workflows/ci.yml`。
  - CrySirror（fork `SpellingDragon/CrySirror`，各适配器独立 PR 上游）：`crates/crysirror-{bishop,aoi,srpgstudio,artemis,prison}/`（新）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/<engine>.rs}`（注册与探测，随各 PR）、根 `Cargo.toml` 两行、`docs/native-api/{bishop,aoi}.md` 与 `README.md` 索引行、`docs/validation/{bishop,aoi}.md`、`docs/NATIVE_ADAPTERS.md`。
- Risks:
  - 两个引擎的脚本层各有一个硬未知：Bishop 的剧本容器 `bsxx.dat`（`BSXScript 3.3`，4.5 MB）不透明且 `kkmp.exe` 疑加壳；Aoi 的 `AOIEV8` 指令与 syscall 分母须静态逆向 `AGS.dll`。adopt 契约要求全量清单，探针证伪或超规模走 D6。
  - Aoi 视频为 Indeo 5，共享 `crysirror-video` 无解码器——走 ADR 0105 登记为共享缺口。
  - 两份 PR 在 `launch/{Cargo.toml,core.rs,detect.rs}`、根 `Cargo.toml`、`docs/native-api/README.md` 与 `NATIVE_ADAPTERS.md` 上有相邻行冲突——各域独立 worktree 避免工作区互踩，PR 级冲突由 Ω 顺序 rebase 消解。
  - CrySirror 规则只允许静态检查：VM 语义若无法从脚本字节 + DLL 导出表静态恢复，该域 blocked。
  - 叶总数 >20：W1 先走麻雀（最可行一域打通最短链）再扩规模（✗R34）；规划期证据倾向 Aoi 为麻雀域（共享 crate 已有 `aoi/{vfs,iph,agf,aog}`，脚本已解密 352/352）。
