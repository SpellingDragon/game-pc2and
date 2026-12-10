# Design: unsupported-engines

符号见 SKILL §〇。本文 ≡ 静态决策（D 表）；驱动方式与当场账在 ORCHESTRATION.md。

> 勘误 2026-12-05：初版含 01-unity-rebuild 域；用户裁决「不装 Unity，必须激活则移除」后该域整体移除（见 proposal S4）。同轮依上游先例（`883f732e Add CMVS and CVNS engine adapters`：crate + launch 注册 + 文档单提交自含）修正注册归属——注册行随各适配器域走，不再由 05 单写。

## D1 路线裁决（各域路线与 PR 互不依赖）

| 域 | 游戏 | 引擎 | 路线 | 仓 | 模式 |
|---|---|---|---|---|---|
| 02-bishop-adapter | 黑教室 | Bishop（Lua + `.bsa`） | CrySirror 适配器 | CrySirror fork → 上游 PR | adopt |
| 03-aoi-adapter | 巢作龙 | Aoi/AGS（`VFS/AOI`） | CrySirror 适配器 | 同上 | adopt |
| 06-srpgstudio-adapter | 新说魔法少女 | SRPG Studio（SapphireSoft 1.316；`SDTS/SRTS/SDAT` 容器；JScript 脚本） | CrySirror 适配器 | 同上 | adopt（W0 探针：可行；JS 复用 `crysirror-script-js`；宿主 API 分母未知，语义有厂商公开文档可参） |
| 07-artemis-adapter | 七人 The Motion | Artemis Engine Rev.3083（iMel；`pf8` 归档每卷 20 B 循环 XOR；Lua 5.1 源码 + luabind） | CrySirror 适配器 | 同上 | adopt（W0 探针：可行；绑定面全集因 luabind 运行期注册不可静态闭合，按脚本语料清点） |
| 08-prison-adapter | cabi（用户称 NekoPack；PDB `Prison`） | 原生逻辑 SLG（文本内嵌 exe） | **逻辑移植**（非 VM 适配） | 同上 | 逐游戏逻辑复刻（ akin to CM3D2） |

Unity 游戏不在本次范围（S4）。cabi（用户称 NekoPack）的"脚本化引擎"前提经探针证伪，但依 S8 以**逻辑移植**形态在 08 域接入；引擎身份经 08.1 探针确证为 **Prison**（crate `crysirror-prison`）。各适配器各自独立 PR、自含宿主注册，形态对齐上游先例 `883f732e`；06/07/08 依 S8（2026-12-05）加入。

## D2 域表（边界 ∋ 触碰集 T）

| 域 | T（改写文件，CrySirror 仓内相对路径） | 依赖 | 被依赖方 | 接口面 | 禁止 |
| 09-localization | game-pc2and：`skills/pc2android/scripts/localization_adapters.py`、新增 `skills/pc2android/scripts/{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`、`skills/pc2android/scripts/localization_table.py`、`skills/pc2android/scripts/studio_options.py`、`skills/pc2android/{README.md,SKILL.md,CHANGELOG.md}`；`tests/test_{aoi,pasture,srpgstudio,artemis,bishop}_localization.py`、`tests/test_localization_override.py`、`tests/test_localization_delivery.py`（均新）；CrySirror（独立共享能力 PR，ADR 0105 SATD）：`crates/crysirror-runtime/{src/runtime.rs,src/translation.rs,SATD.md}`、`crates/crysirror-runtime/tests/translation_override.rs`、`crates/crysirror-desktop/src/app/embedded.rs`、`crates/crysirror-mobile/src/{lib.rs,android.rs}`；`skills/pc2android/templates/crysirror-host/**` | 无 | 05-integration | `localization_adapters.adapter_for` 五引擎分支；`pc2android.py#plan_localization`（05 单写接线）；覆盖产物 `pc2android-l10n.tsv`（标准表同列 + `build` 列）；`Options.translation`、`Status.translation{matched,missed,missing_glyphs}` | 不改 02–08 域适配器实现与注册行；⊘ 重写原始游戏档案；⊘ 游戏数据/文本/字体入仓；⊘ 运行时翻译 JSON；⊘ 适配器内翻译钩子；⊘ 无 ADR 0105 记录的共享 API 改动；⊘ 以冒烟绿冒充翻译面；F1 共享零 diff 仅约束适配器 PR（09.2a 为共享能力 PR，另行审计） |
|---|---|---|---|---|---|
| 02-bishop-adapter | `crates/crysirror-bishop/**`、`docs/native-api/{bishop.md,README.md 索引行}`（索引行**手工同步**——Ω 更正 2026-12-05 晚：生成器在 upstream 基线即失败，`CMVS no-effect routes disagree with the recorded x64 dispatcher`，`--check` 不可作门禁，⊘ 改该工具）、`docs/validation/bishop.md`、`docs/NATIVE_ADAPTERS.md`（Bishop 段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/bishop.rs}`（注册行）、根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 两行及 `Cargo.lock` | 无 | 05-integration | `crysirror_bishop::adapter::{register, Config}`；`detect::bishop::detect` | 改共享 crate API（需扩展先记 ADR 0105 由 Ω 裁）；改他域 crate |
| 03-aoi-adapter | `crates/crysirror-aoi/**`、`docs/native-api/{aoi.md,README.md 索引行}`（索引行**手工同步**——Ω 更正 2026-12-05 晚：生成器在 upstream 基线即失败，`CMVS no-effect routes disagree with the recorded x64 dispatcher`，`--check` 不可作门禁，⊘ 改该工具）、`docs/validation/aoi.md`、`docs/NATIVE_ADAPTERS.md`（Aoi 段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/aoi.rs}`（注册行）、根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 两行及 `Cargo.lock` | 无 | 05-integration | `crysirror_aoi::adapter::{register, Config}`；`detect::aoi::detect` | 同上；⊘ 重建既有 `aoi/{vfs,agf,iph,aog}`（第二真相） |
| 06-srpgstudio-adapter | `crates/crysirror-srpgstudio/**`、`docs/native-api/{srpgstudio.md,README.md 索引行}`（索引行**手工同步**——Ω 更正 2026-12-05 晚：生成器在 upstream 基线即失败，`CMVS no-effect routes disagree with the recorded x64 dispatcher`，`--check` 不可作门禁，⊘ 改该工具）、`docs/validation/srpgstudio.md`、`docs/NATIVE_ADAPTERS.md`（SRPG Studio 段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/srpgstudio.rs}`（注册行）、根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 两行及 `Cargo.lock` | 无 | 05-integration | `crysirror_srpgstudio::adapter::{register, Config}`；`detect::srpgstudio::detect` | 同上 |
| 07-artemis-adapter | `crates/crysirror-artemis/**`、`docs/native-api/{artemis.md,README.md 索引行}`（索引行**手工同步**——Ω 更正 2026-12-05 晚：生成器在 upstream 基线即失败，`CMVS no-effect routes disagree with the recorded x64 dispatcher`，`--check` 不可作门禁，⊘ 改该工具）、`docs/validation/artemis.md`、`docs/NATIVE_ADAPTERS.md`（Artemis 段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/artemis.rs}`（注册行）、根 `Cargo.toml` 两行及 `Cargo.lock` | 无 | 05-integration | `crysirror_artemis::adapter::{register, Config}`；`detect::artemis::detect` | 同上 |
| 08-prison-adapter | `crates/crysirror-prison/**`、`docs/native-api/{prison.md,README.md 索引行}`（索引行**手工同步**——Ω 更正 2026-12-05 晚：生成器在 upstream 基线即失败，`CMVS no-effect routes disagree with the recorded x64 dispatcher`，`--check` 不可作门禁，⊘ 改该工具）、`docs/validation/prison.md`、`docs/NATIVE_ADAPTERS.md`（段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/prison.rs}`（注册行）、根 `Cargo.toml` 两行及 `Cargo.lock` | 无 | 05-integration | `crysirror_prison::adapter::{register, Config}`；`detect::prison::detect` | 同上；引擎/crate 名以探针确证为准，若确非 NekoPack 则改名并在域文档记录 |
| 05-integration | game-pc2and：`skills/pc2android/scripts/pc2android.py`、`skills/pc2android/{SKILL.md,CHANGELOG.md}`、`README.md`、`README.zh-CN.md`、`.github/workflows/ci.yml`、`tests/test_engine_onboarding.py`(新)；CrySirror fork `main` 集成分支（`merge --no-ff` 两份适配器分支、手工消解 PR 级共享面的相邻行冲突） | 无 | — | — | 越域改 02–03 内部实现；提交用户在途 WIP |

**D2 依赖格附注（2026-12-07 规范化收尾：语法外原文移此）**：

- 06-srpgstudio-adapter：JS 运行时复用工作区钉死的 Boa `=0.20.0`（适配器自建 Context，Ω 裁决 B，先例 tyrano/cocos2d；共享 `crysirror-script-js` 公面不足且保持零改动）；宿主 API 语义参考 SRPG Studio 官方脚本文档（`root.*`/`eventcommand`，待域文档核对）；`SDTS` 分记录 CryptoAPI 加密的密钥派生须静态分析 `game.exe`（未加壳，252 导入）
- 07-artemis-adapter：前人：GARbro `ArcFormats/Artemis/ArcPFS.cs`、VNTranslationTools `Scripts/Artemis`；每卷 20 B 循环 XOR 密钥已恢复；Lua 5.1 源码走共享 `crysirror-lua`
- 05-integration：02–03 的接口面

**D2 依赖格附注（2026-12-07 规范化：依赖列只保留 `无`／`NN-域` 语法，原文移此处）**：

- 02-bishop-adapter：归档/图片格式有 GARbro 参考，MIT，钉 commit
- 03-aoi-adapter：。格式层**复用** `crysirror-formats-arc` 既有 `aoi/{vfs,agf,iph,aog}`（2026-12-05 实测 ⊢：`legacy/e.rs` id `aoi/vfs`、`images_c.rs` `aoi/agf`+`aoi/iph`、`files.rs` `aoi/aog`，均无适配器消费）；仅 `aoi/box` 为本域新增
- 08-prison-adapter：`.tad` 契约已确证留档于 `changes/04-nekopack-adapter/`

□ 工作区零互踩：各域各在**独立 git worktree**（分支各自 off `upstream/main`）实施；`launch/{Cargo.toml,core.rs,detect.rs}` 与 `NATIVE_ADAPTERS.md` 是 PR 级共享面（R22 形态：接线契约由上游既有行形态冻结——`crysirror_<engine>::adapter::register(&mut registry)?` 与 `detect.rs` 的 `mod <engine>;` + `if let Some(plan) = <engine>::detect(dir,&names,&name)? {return Ok(plan);}`），各域在自己的 worktree 追加自己的行；根 `Cargo.toml` 的 members / `[workspace.dependencies]` 两行、`docs/native-api/README.md` 索引行、`Cargo.lock` 同理（构建闭包）；`docs/validation/<engine>.md` 为各域新文件无冲突；两份 PR 之间的相邻行冲突由 Ω 在上游合并时序上顺序 rebase 消解 ✗R21 ✗R28

## D3 波次表（波次 ≡ 汇报分组；解锁 ≡ 依赖入 main ⊻ 整波等待）

| 波 | 内容 | 启动门 |
|---|---|---|
| W0 | 各域**探针叶**并行：02.1 清点 Bishop `bsxx.dat` 容器与原生绑定面 ∥ 03.1 清点 Aoi `AOIEV8` 指令与 syscall 分母 ∥ 06.1 SRPG Studio 容器与宿主 API 分母 ∥ 07.1 Artemis `pf8` 归档与 Lua 绑定面 ∥ 08.1 cabi 原生逻辑与数据表清点（S8）；同日落直译锚红测试。（原 04.1 已在规划期完成并证伪，见 D1） | 无（首日） |
| W1 | **麻雀**（✗R34）：两探针中择最可行的一域（规划期证据倾向 Aoi：格式层现成、脚本已解密），打通「归档→脚本→无头回放出标题」最短链 | W0 两探针回报后 Ω 裁定麻雀域 |
| W2 | 各域**格式层**叶全并发（Bishop 归档/图片；Aoi 仅 `aoi/box` 新增；06/07/08 待域文档定叶） | W1 麻雀机制证实（或证伪 → D6） |
| W3 | 各域 **VM/syscall 契约层（08 为逻辑移植层）**叶 | W2 对应域格式层入 main |
| W4 | 05 接线（Ω 单写 `pc2android.py`）+ 两份上游 PR + fork main 集成分支 | W3 全部回收 |
| W5 | 症状锚（APK 真机到标题 ×2）+ 文档 + CHANGELOG | W4 入 main |
| W6 | 收尾 F1–F4 | W5 全绿 |

关键路径 = 麻雀域全程；探针证伪有回退（D6）。

## D4 合并规则（契约三层守护：spec 条款 + 本规则硬拦 + F1 diff 断言）

- 每个适配器 PR 自含：crate + `docs/native-api/<engine>.md` + `docs/validation/<engine>.md` + `NATIVE_ADAPTERS.md` 自己的段 + launch 注册行 + 根 `Cargo.toml` 两行；base `upstream/main`；互不引用。
- `pc2android.py` 只在 W4 由 Ω 单写；各域代理 MUST NOT 改 game-pc2and。
- 共享 crate（`crysirror-core/runtime/text/…`）API 不变；确需扩展 → 先记 ADR 0105，由 Ω 裁决后另派。
- GARbro 参考移植须保留 MIT 许可声明并记录来源 commit（CrySirror agents.md「Preserve source provenance and applicable licence notices」）。
- 分析方式：**仅静态检查**（CrySirror `ENGINE_ONBOARDING.md`：分析授权不含执行原始 EXE/DLL/调试器/着色器编译器）。
- F1 断言：每份 PR `git diff upstream/main..HEAD -- crates/crysirror-{core,runtime,text}/` 为空。

## D5 三级验收（症状锚优先 ✗R33）

| 级 | 锚 | 判定 |
|---|---|---|
| 直译（用户视角） | 每个游戏（黑教室、巢作龙）：`pc2android.py --source ~/Downloads/<游戏> --name <n> --application-id <id> --out <dir> --sdk … --java-home …` 产出 APK → `adb install` → `am start` → 截图含标题画面特征 | APK 存在 ∧ 安装成功 ∧ 启动无崩溃 ∧ 截图人工确认 ∧ `runtime-evidence.tsv` 绑定 SHA-256（✗R40） |
| 域级 | 各域 spec 场景 → 点名测试（Rust 精确测试名 / Python `-k` 正则） | exit 0 ∧ 非空转（用例数 > 0） |
| 工程级 | F1 契约 diff=∅、F2 全量门禁、F3 DoD、F4 归档 | 见 acceptance/DOD.md |

直译锚第一天红 ⊢：`detect_engine` 对两目录返回 `unknown`（2026-12-05 实测，见 proposal；首日红日志 `acceptance/red/day1-engine-onboarding.log` 为两引擎版，3 红 / 2 Skip，与当前失败集逐字一致）。

## D5a 交付验收修订（2026-12-10，owner 裁决生效）

owner 口径：「只有按照验收标准过完流程才算可交付」「只有游戏完成交付验收，才能视为引擎接入成功」。据此修订 D5 直译级与域判定的执行规则：

1. **接入成功定义**：某引擎接入成功的唯一判据 = 该游戏完成交付验收（四平面、零红、同件证据）；「面通过/能力记录」不构成接入成功。
2. **缺口分类（校正）**：具名缺口仅限三类并须附引擎源码证据——①引擎本身无该输入/功能面；②手机硬件无该键且当路径无替身入口（须枚举替身面）；③当场景路径不可达（须给场景/数据证据）。**端口未接、重写壳、脚本代打、验收序列漏洞一律判红**，不得记缺口。
3. **四平面细化**：控制面每键须真实消费（可见变化或探针边沿）；菜单面必须是游戏真菜单并完成一项（优先存/读；端口拒实现=红）；翻译面三键须落在游戏实际提交的文本上（matched 计数）；游玩面必须是真实剧本场景跨段。
4. **产物同一性**：验收构建 = 交付构建（同一 sha）。正式 pc2and 机翻构建经 `PC2A_DELIVERY_APK_<ENGINE>` 直接进四平面；`runtime-evidence` 同 sha 绑定；验收轮内的临时构建不得作为交付件。
5. **既有状态复核**（本条修订的追溯效力）：Aoi（左右/ESC 映射端口 bug、page 验收序列洞）、Artemis（存读为端口拒实现、设置屏可点未验、F 键族替身面未枚举）、SRPG（标题真实 10 项菜单被误记「无入口」、存档端口拒写）、Bishop（重写壳判一项不过）——全部按新规则重判/重修，重验后方可称接入成功。
6. **DoD 重定义**：五台各自以「同件四平面零红（仅限第 2 条三类缺口且具证）」为接入成功；Bishop 以真 BSXX VM、SRPG 以战斗系统为可玩性前提；未达者不交付、不归档为完成。

## D6 回退与降级

- W1 麻雀若证伪（如脚本加密且合理成本内不可解）→ Ω 停在重大取向裁定（◉），列「仅归档/图片能力入库、VM 延后 / 终止该域」等待裁；⊘ 代理自行缩小 adopt 契约范围或扩大到破解（✗R29）。
- 探针若发现操作码/syscall 总量超出单次变更可承受规模 → 该域拆为「格式层 PR」+「VM 层后续变更」，由 Ω 回报用户裁定。
- 任一域 blocked 不阻塞其余域（各域 T 行级零相交（文件级仅共享 PR 级相邻行，各域只追加自己的行））。
- 【已触发并解阻】Bishop W0 探针（2026-12-05）：`kkmp.exe`/`kkmp.exe.org` 为 **Enigma Protector** 加壳（`.data` 节头 `TAGG` 魔数、7 处 `Enigma` 字串、节名清零全 RWX、入口 `0x940d00` 藏于 `.data` 尾；`.org` 为原始壳，`kkmp.exe` 为破解组 8 字节补丁版），原生 Lua 绑定表静态不可得 → 触发本条拆分。owner 逐字授权「通过rust逆向」「模拟，逆向脱壳」→ 新增 02.1b（Rust + Unicorn x86-32 仿真脱壳）与 02.1c（转储静态分析回填分母）；仿真未达 OEP 则回退「格式层 PR + VM 层后续变更」。边界：软件仿真 ⊘ 原生执行游戏代码；脱壳产物与工具留仓外私密目录，⊘ 入仓、⊘ 分发；上游 PR 如实写明证据获取方式。
- 【已触发·后撤回】cabi 探针证伪曾移出范围 → S8 裁决以逻辑移植形态重新纳入（域 08）；Unity 依用户裁决移出（维持）。

## D7 术语可判定定义（✗R37）

| 术语 | 定义 | 反例 |
|---|---|---|
| 「支持某引擎」 | `detect_engine` 返回 `crysirror` 且该引擎标识被识别 ∧ 该游戏的直译锚绿 | 只加检测签名但 APK 跑不到标题 |
| 「到达标题画面」 | 启动后 30 秒内截图中存在可辨认的游戏标题字符串或标题图 | 停留在启动黑屏 / 崩溃对话框 |
| 「完整 adopt 契约」 | CrySirror `ENGINE_ONBOARDING.md` Adopt 节全部要求：操作码/syscall 全量清单、每个完整原生契约、能力进共享 API、crate README 记录模式与 ABI profile | 只实现样本游戏触达的子集 |
| 「静态检查」 | 只读取游戏文件的字节做解析与推断；不执行原始 EXE/DLL | 用 Wine/虚拟机跑游戏 exe 取证 |
