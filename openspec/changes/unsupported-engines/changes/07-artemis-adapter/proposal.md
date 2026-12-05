# Proposal: 07-artemis-adapter（CrySirror 新增 `crysirror-artemis` adopt 适配器：Artemis Engine `pf8` 归档、Lua 5.1 框架与原生 tag/`CLua` 绑定面）

## 边界与依赖

- 依赖：D2 冻结的接口常数（crate 名 `crysirror-artemis`、engine id `artemis`，Ω 裁定 2026-12-05，原标 pfs 作废）；CrySirror 仓既有共享能力，只消费、零改动——`crysirror-lua`（`Lua::with_dialect(Dialect::Lua51)`、`compile`、`host_function`、`Host{call,index,require,print}`、`create_thread`/`resume`/`request_yield`）；`crysirror-core::vm::{VmAdapter, VmYield}`；`crysirror-runtime::{AdapterRegistry, VmFactory}`；`crysirror-core::service::HostServices` 能力面（`begin_canvas_image`、`begin_layer_prefix_image`、`begin_audio_resource`、`begin_encoded_audio_resource`、`audio_playing`、`audio_info`、`storage`、原生存档导入导出）。实现依赖（前人，均 MIT）：GARbro `ArcFormats/Artemis/ArcPFS.cs`（钉 `morkt/GARbro@b09ee4570ccb1daf6ac56710ee8934dc0b8baeb0`）与 VNTranslationTools `VNTextPatch.Shared/Scripts/Artemis/{ArtemisAsbScript,ArtemisAstScript,ArtemisTxtScript}.cs`（`arcusmaximus/VNTranslationTools@36fbe909d02f2e9bb187443e03e2df595f56bfec`，main 2023-02-20；实施时复核并钉定）。
- 被依赖方：05-integration（消费 crate 名与 `crysirror_artemis::adapter::register`；fork `main` 集成与上游 PR 时序由 05.2/05.3 承担）。
- 接口面：`crysirror_artemis::{pfs::{mount, Pack}, script::parse, bindings::Bindings, vm::Machine, adapter::{register, Config}}`；launch 探测 `detect::artemis::detect`。触碰集 T（一级 D2 07 行）：`crates/crysirror-artemis/**`、`docs/native-api/{artemis.md,README.md 索引行}`、`docs/validation/artemis.md`、`docs/NATIVE_ADAPTERS.md`（Artemis 段）、`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/artemis.rs}`（注册行）、根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 两行及 `Cargo.lock`。crate 骨架与根 `Cargo.toml` 两行随首个实现叶 07.2 建立（07.1 仅落文档，无 `Cargo.toml`）。**T 裁决（Ω 2026-12-05 晚，实测）**：`tools/native_api_inventory.py` 在 upstream 基线即失败（`ValueError: CMVS no-effect routes disagree with the recorded x64 dispatcher`），生成器不可运行 → `docs/native-api/README.md` 索引行改为**手工同步**（无可再生出物，不构成第二真相；该工具不在本域 T，⊘ 改）；07.6 的 ◉ 解除，其余产出照常。同形处置已同步至 02/03 域。
- 禁止事项：不改共享 crate（`crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc}`）的 API 与实现，确需扩展先提 ADR 0105 交 Ω 裁决；不为 Lua 引入第二套解释器（⊘ `mlua`/`rlua`/自研）；不重写游戏自带的 Lua 框架（`tags.*` 112 个处理器是游戏脚本的一部分，原样运行于共享 Lua）；不改他域 crate 与注册行；不执行原始 `启动程序.exe`（静态检查为默认）；不分发任何游戏数据、字体、存档（fixture 一律手工合成字节）；不把 adopt 契约缩小到样本游戏触达的子集（✗R29）；不硬编码任何一卷的 XOR pad 常量；不回退 Integrated 模式；不做翻译；不改 game-pc2and 仓。

## 现状事实（2026-12-05 实测 ⊢；✅ 实测确认 / ⚠️ 提及未确认 / ❓ 推断。标「规划期复算」者为域规划代理的只读复算，待 Ω 复验）

- ✅ 引擎身份（07.1 探针）：**Artemis Engine Rev.3083**（iMel；`**** Artemis Engine Rev.3083 ****` 字串、`artemis::CLua` luabind RTTI）。exe 未加壳（5 常规节，入口在 `.text`）。
- ✅ 归档（07.1 探针，规划期复算一致）：`root.pfs`+`.000`–`.002` 为 **4 个独立 `pf8` 归档**（658/2234/10111/292 条目，13,003 唯一名，`.002` 的 292 名全部覆盖 `root.pfs` 中的同名条目）。头 = `pf8` + u32 @3（首条目偏移 − 7）+ u32 @7（条目数）；记录自 0x0B = u32 name_len / name / u32 reserved（恒 0）/ u32 offset / u32 size；记录后有 `(count+1)*8+8` 字节辅助块（5280/17888/80904/2352，用途未明）；`.000` 有 5,260,991 B 空洞，须按存储偏移寻址。
- ✅ **每卷 20 B 循环 XOR 的 pad = SHA-1(索引字节)**（规划期复算，推翻「只能已知明文恢复或硬编码」的前提）：GARbro `ArcPFS.cs` 第 96–104 行对版本 4/5/8/9 计算 `key = SHA1(index)`，`index` = 文件 `[7, 7 + u32@3)`（含 count 字段、全部记录与辅助块）。对真实四卷计算，与 07.1 探针以已知明文恢复的四个 pad **逐字节相等（4/4）**。
- ⚠️ `.mp4`（`pa/movie/ed.mp4`，91,294,151 B）存为明文（07.1 探针）。GARbro 对版本 8 的全部条目一律解密，未处理此例外；明文例外的原生判定规则未知，须在 07.2 静态检索 exe 取依据。
- ✅ 脚本（07.1 探针，规划期复算一致）：746 个源码脚本（`.ast` 277、`.lua` 44、`.ipt` 424、`.iet` 1）全部为 **Lua 5.1 源码或 Artemis 文本脚本，零字节码**（`\x1bLua`/`\x1bLJ` 出现 0 次）；另有 3 个二进制 `.asb`（`system/{save,script,ui}.asb`）。`.ast` 277/277 以 `ast = {` 开头、0/277 含 `astver`；`.ipt` 424/424 以 `ipt = {` 开头、0/424 含 `//`——`.ipt` 是 **Lua 源码 UI 表**（注释为 `--`，两个文件注释为 CP932），不是独立的「Artemis 脚本文本」。
- ✅ `.asb` 容器语法（规划期复算）：按 VNTranslationTools `ArtemisAsbScript.cs` 的读取规则，真实 3/3 文件**完整解析至末字节**：头 `ASB\0\0`（5 B）+ i32 条目数；条目 i32 type：0 = 命令（字符串名 / i32 行号 / i32 属性数 / 属性对）、1 = 标签；字符串 = i32 长度 + UTF-8 字节 + NUL。条目数 12/185/304。行号字段非零（源行号；VNTranslationTools 写回时置 0，本域只读不涉）。
- ✅ 启动链（07.1 探针；`system/first.iet` 全文规划期复算）：`system.ini`（pack 根条目，UTF-8，`[WINDOWS]` 节）`BOOT = system/first.iet` → `[lua]` 块定义 `system_initlua(engine)`（`e = engine`、`e:now()`、`e:include("system/init.lua")`）→ `[calllua function="system_initlua"]` → `system_loadinglua` / `system_dataloading` / `system_initialize` / `system_starting` 各跟 `[wt]` → `[stop]`；`*game_start` 段含 `[if estimate="$t.load != 0"]…[/if]`；`*title` 段 `[calllua function="title_init"]`（标题画面由 Lua 框架建立）。
- ⚠️ 更正 07.1 探针一处（Ω 字节级复算 2026-12-05 晚）：pack 内条目名的目录分隔符为**反斜杠 `\`**（13,002/13,003 唯一名含 `\`，0 个含 `/`；`system.ini` 无目录）——本行原写「正斜杠」系 07.1 探针转述之误；07.2 读取端已在发布 id 时归一化为 `/`，07.3 实测同证。
- ✅ 绑定面（07.1 探针）：原生 tag 目录 146 名（exe `0x3D7058–0x3D76B3`）；`CLua` 44 方法名表（`0x3E0308–0x3E05D1`）；RTTI 102 类；Lua `tags.*` 112 名；`.ast` 实际命令 23 名。全集因 luabind 运行期注册与 `macroadd`/`macrodel` **不可静态闭合**（分母未知）。6 个名字同时存在于原生目录与 `tags.*`（`goto`/`stop`/`jump`/`call`/`wait`/`trans`），原生优先级未定。
- ✅ 使用面下界（规划期只读正则估计，正式数字以 07.4 清点器为准）：源码语料中 `e:<方法>(` 调用去重 **24** 名，其中 19 名 ∈ 44 名静态表，**5 名 ∉**（`var`、`tag`、`file`、`random`、`debug`）——静态表不是使用面上界的实证；`tags.<名>` 定义去重 112（与探针一致）。
- ✅ 前人成果：GARbro `ArcFormats/Artemis/ArcPFS.cs`（pf 版本 6/8 目录与 SHA-1 密钥；版本 2 为另一种目录布局）、VNTranslationTools `Scripts/Artemis`（`.asb`/`.ast`/`.art` 三解析器）——**初评「从零无前人」已被推翻**；且前人直接给出了 pad 派生规则与 `.asb` 容器语法两条决定性规则。
- ✅ 共享层现状（worktree `/tmp/crysirror-pfs` @ `9455013e`，off `upstream/main`）：`crates/` 下无任何 `pf8`/`artemis` 实现 → pf8 解析在本 crate 实现。`crysirror-lua` 为纯 Rust，原生函数经 `Lua::host_function(id)` + `Host::call` 分派，对象方法经 `Host::index` 查找——`crysirror-willplus` 的 `vm.rs`（`impl crysirror_lua::Host for Bridge`）与 `crysirror-cocos2d` 的 `lua/methods.rs` 是「Rust 原生函数注册进共享 Lua」的既有先例。`sha1 = "0.11"` 已被 `crysirror-renpy`/`crysirror-python` 使用（非 workspace 依赖）。
- ⚠️ 未解项（07.1 探针标 ❓，本域逐叶处置）：`[wt]` 与 `e:tag`/`e:enqueueTag` 队列的等待模型；6 个重名 tag 的原生/Lua 优先级；`[if estimate=…]` 的表达式语言；`BOWG`/`BOWX` 存档字段序（载荷为 Pluto 持久化，`pluto.unpersist`）；`lyshader` 自定义着色器语义；`.mp4` 明文例外规则。

## 目标

1. 归档可达（S3/S8）：4 个 `pf8` 卷挂载读取，pad 由索引 SHA-1 派生并以已知明文交叉验证，后卷覆盖前卷，按存储偏移寻址，零硬编码密钥。
2. 脚本可达（S3/S8）：`.ast`/`.lua`/`.ipt` 原样经共享 `crysirror-lua`（Lua 5.1 方言）编译执行；`.iet` 文本与 `.asb` 二进制按静态依据解析为标签流。
3. 绑定面按脚本语料清点（S1/S8）：从 746 个源码脚本与 3 个 `.asb` 统计实际调用的 `CLua` 方法与 tag 集合（使用面），逐条 Handled/Open；全集显式标「未知分母」；未知调用可见失败。
4. 无头到首个等待（S3/S4/S8）：`Machine` 以真实 `first.iet` 与框架启动到第一个 `[wt]`，证据记 `docs/validation/artemis.md`。
5. 能力提取（S4）：图像、文本、图层、音频、视频机制只经共享 API；适配器仅留原生 tag 语义、资源、等待与存档策略。
6. 文档与出处（S4/S6）：crate README 记录 adopt 模式与 ABI profile；`docs/native-api/artemis.md` 分列源码/编译/行为三类证据；MIT 出处与 commit 入 `SOURCE_NOTES.md`；独立 PR 上游。

## 非目标

- 翻译与文本回写（一级 Non-Goals）。
- 原生存档读写（`BOWG`/`BOWX` + Pluto 载荷）：仅实现控制流契约并使其显式 unsupported，字段序登记为 Open 与 SATD。
- 自定义着色器（`lyshader`，D3DX9 `ps_`/`vs_`）：登记为共享能力缺口，显式 unsupported。
- `.mp4`/`.ogv` 视频帧呈现到标题：视频路径契约实现到「可见失败/unsupported」，出标题不依赖视频。
- 其他 pf 版本（2/4/5/6/9）与非 Rev.3083 的 Artemis 作品：列入未支持 profile。
- Integrated 模式；既有适配器语义；他域文件；game-pc2and 仓。
