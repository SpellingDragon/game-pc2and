# Proposal: 06-srpgstudio-adapter（CrySirror 新增 `crysirror-srpgstudio` adopt 适配器：SRPG Studio 1.316 的 `SDTS/SRTS/SDAT` 容器、分记录 CryptoAPI 解密与 JScript 宿主 API）

## 边界与依赖

- 依赖：D2 冻结的接口常数（crate 名 `crysirror-srpgstudio`、engine id `srpgstudio`、分支 `srpgstudio-adapter`、worktree `/tmp/crysirror-dts`，off `upstream/main` `9455013e`）；CrySirror 仓既有共享能力，只消费、零改动——JS 运行时复用工作区钉死的 `boa_engine = "=0.20.0"`（适配器自建 Context，Ω 裁决 B 2026-12-05，先例 `crysirror-tyrano`/`crysirror-cocos2d`；共享宿主 `crysirror-script-js` 公面不足、保持零改动），⊘ 引入第二套解释器；`crysirror-core::vm::{VmAdapter, VmYield}`（`step(host, input, budget)`；`VmYield::{BudgetExhausted, WaitUntil, WaitForInput, Halted}`）、`crysirror-core::service::HostServices`、`crysirror-runtime::{AdapterRegistry, VmFactory}`；`crysirror_image::{ImageDecoder, DecoderRegistry}`（PNG/JPEG）、`crysirror-audio`（Ogg Vorbis）、`crysirror_text`（字形排版）、`crysirror_resource`（只读挂载）。宿主 API 语义参考 SRPG Studio 官方脚本文档（`root.*`/`eventcommand`）——仅作「文档承诺」一类证据，⊘ 把文档承诺当逆向证据（agents.md：无匹配官方材料处原生行为以原程序逆向证据为准）。`SDTS` 分记录 CryptoAPI 加密的密钥派生须静态分析 `game.exe`（未加壳；导入 `CryptAcquireContextW`/`CryptCreateHash`/`CryptHashData`/`CryptGetHashParam`/`CryptDeriveKey`/`CryptEncrypt`/`CryptDecrypt`）。实现依赖：无前人（GARbro/VNTranslationTools 均无 SRPG Studio 实现，06.1 探针 ⊢）。
- 被依赖方：05-integration（消费 crate 名、`crysirror_srpgstudio::adapter::register` 与 `detect::srpgstudio::detect`；直译锚 `test_srpgstudio_apk_reaches_title`；fork `main` 集成与上游 PR 时序由 05.2/05.3 承担）。
- 接口面：`crysirror_srpgstudio::{archive::{sdts::{Sdts, Store, Record, RecordState}, srts::Srts, sdat::Sdat}, crypto::{KeySchedule, derive, decrypt}, script_js::Js, host_api::{call_root, call_hook, ROOT_MEMBERS, HOOKS}, adapter::{register, Config}}`；宿主注册自含于本域 PR（对齐上游先例 `883f732e`）：`crates/crysirror-launch/src/core.rs` 的 `crysirror_srpgstudio::adapter::register(&mut registry)?`、`src/detect.rs` 的 `mod srpgstudio;` + `if let Some(plan) = srpgstudio::detect(dir,&names,&name)? {return Ok(plan);}`、`src/detect/srpgstudio.rs`、`crysirror-launch/Cargo.toml` 依赖行；根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 各一行与 `Cargo.lock`（PR 级共享面，相邻行冲突由 Ω 顺序 rebase 消解）；`docs/native-api/{srpgstudio.md,README.md 索引行}`、`docs/validation/srpgstudio.md`（行为证据的规范位置）、`docs/NATIVE_ADAPTERS.md`（SRPG Studio 段）、crate `README.md`/`SATD.md` 同属本域。
- 禁止事项：不改共享 crate（`crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc}` **与 `crysirror-script-js`**）的 API 与实现——`crysirror-script-js` 现有公面不足以注册适配器自有原生函数（见现状事实），确需扩展先记 ADR 0105 交 Ω 裁，⊘ 本域自改；⊘ 引入第二套 JS 解释器；不改他域（02/03/07/08）的 crate 与注册行；不执行原始 `game.exe`/DLL（⊘ Wine/虚拟机、⊘ 调试器、⊘ 仿真——Bishop 的仿真授权不外延到本域）；不分发任何游戏数据、字体或 typelib 提取物（fixture 一律手工合成字节，真实数据只经环境变量门控只读）；不把 adopt 契约缩小到样本游戏触达的 98 个 `root.*` 子集（✗R29）；不回退 Integrated 模式；不做翻译；不改 game-pc2and 仓。

## 现状事实（2026-12-05 实测 ⊢，只读静态检查；✅ 实测确认 / ⚠️ 提及未确认 / ❓ 推断）

- ✅ 引擎身份（06.1 探针，Ω 字节级复验）：`game.exe` VERSIONINFO `SRPG Studio Game Engine` / `SapphireSoft` / `1.316`；PE32 i386，5 节，入口 RVA `0x9B31E` 在 `.text`，252 导入 / 14 DLL，无导出，**未加壳**（整文件熵 6.4257）；SHA-256 `af4038e9…40d23e`。原标 DTS 作废，Ω 裁定名 = `srpgstudio`。
- ✅ `data.dts`（`SDTS` v1，610,358,052 B）：头 `0x00..0x11F` 明文；`0x1C..=0xA4` 为 35 × u32 严格递增 `0x16ED6E…0x22B9BD20`（⚠️ 候选组偏移）；明文存储区 `0x22B9BDC8..0x2312DA2E` = 记录库 `store := u32 count, count × {u32 name_len, UTF-16LE 名+NUL, u32 data_len, data}`：脚本库 255 条 UTF-16LE JavaScript 源（CRLF，5,503,002 B）+ 图像库 19 条 PNG，逐条走到下一库首精确对齐。其余 ≈583 MB（前）与 ≈20 MB（后）熵 7.960、无 PNG/Ogg/JPEG/zlib 魔数、raw-inflate 17 字节内失败——**分记录加密而非压缩**：同一 16 B 密文块 `0e970ab8c4a3422fae8ea3d585a240de` 在 ≥71 条记录的同偏移复现（定密钥/定 IV 分组密码特征 ❓）；`game.exe` 导入 7 个 CryptoAPI 函数；`system.dat` 24 B（`SDAT`、u32 0、16 B 摘要体 `b70ad216…38425`，角色未证 ⚠️）。密码、模式、密钥来源**未定**。
- ✅ `runtime.rts`（`SRTS` v10，58,236,960 B）：`0x08` 逻辑大小 `0x378A01C`（比文件短 66,556 B ⚠️）、`0x0C` 表指针 `0x98`、`0x10..=0x94` 33 × u32、首资源 `0xD2` 起 PNG 320×1408；**无名池**（无 UTF-16 资源名）；全文件清点 1,308 PNG / 122 JPEG / 1,424 `OggS` / 3 `ID3`，熵 6.577–7.996（已压缩媒体，非密文）。索引语义 ⚠️ 未证。
- ✅ 脚本宿主：Windows JScript（`.rdata` 字面 `jScript` + 两个 CLSID；`{F414C260-6AC0-11CF-B6D1-00AA00BBBB58}` ⚠️ 为已发布 `CLSID_JScript`，未在本机注册表核对）+ 嵌入 typelib `MyScriptLib`（MSFT，162,616 B，接口 `IRootItem`）以 `root` 发布 + 预置全局 `sys_getObjectFromString`/`sys_isCondition`/`sys_executeCode`/`sys_inputArray`；参数与返回经 `IDispatch`/VARIANT。调用面实测：`root.*` 98 成员、`ScriptCall_*` 27 钩子、`BaseEventCommand` 派生事件命令类 32 个；255 脚本自身无 `eval`/`new Function`/`ActiveXObject`/`WScript`；`OT_*` 插件重赋全局钩子（`var alias12 = ScriptCall_AppearEventUnit; ScriptCall_AppearEventUnit = function(unit){…}`）→ 钩子晚绑定、须保定义序。无原生操作码分派器（`no command %d` 为数据侧查表）。
- ⚠️ 宿主 API 分母**未知**：typelib 名称记录为 MIDL 压缩形，仅解出 125 个可打名（81 动词前缀），全文件 1,847 个可印串含未剥净的后缀压缩伪影；`FUNCDESC` 总数未断言。98 为本游戏触达数（Ω 更正 2026-12-05：探针原计 101，其中 3 个匹配仅在注释文本，实际触达 98），非声明总数。
- ✅ 共享 JS 宿主现状（`crates/crysirror-script-js/src/lib.rs` @ `9455013e`）：`JsHost` 公面仅 `new`/`with_source`/`shutdown_timeout_ms`/`loop_limit` 与 `ScriptHost::{language, add_source}`、`Lifecycle` 八钩子；Boa `Context` 为私有字段（`lib.rs:233`）；`NativeFunction::from_fn_ptr` 注册仅在 `on_init` 内部固定注册 6 个 `__cs_*`（`lib.rs:400-415`）；可调钩子固定为 `onInit…onShutdown` 8 名（`lib.rs:221-230`），实参仅 `Option<u64>`（`lib.rs:344`）；`add_source` 单元上限 `< 256`（`lib.rs:476`）、单元 ≤ 1 MiB（`lib.rs:481`）；绑定层由引擎类注册表生成（`bindings`）。→ **适配器无法经现有公面注册 `root.*`/`ScriptCall_*`/`sys_*` 原生函数**；255 单元占满 255/256，无预置单元余量。
- ✅ 上游先例：`crysirror-tyrano`（`Cargo.toml:13`、`src/js.rs:118-195` `pub struct Js` / `NativeFunction::from_fn_ptr`）与 `crysirror-cocos2d`（`Cargo.toml:14`、`src/js/mod.rs`）适配器各自直接依赖 `boa_engine = "=0.20.0"`（`annex-b`）自建 `Context` 并注册原生函数，不经 `crysirror-script-js`。
- ⚠️ JScript（ES3）兼容性未评估：`base\base-top.js` 以 `if (!Array.indexOf) {` 开头（ES3 时代垫片）；Boa 现行方言对 255 脚本的可求值性未测。
- ⚠️ 官方脚本文档（`root.*`/`eventcommand`）未核对；版本对应关系（文档版本 vs 1.316）未核对。
- ✅ 其余文件：`environment.evs` 344 B、`localization.dat` 4,998,880 B、`language.dat` 47,400 B 均无魔数高熵（不透明）；`game.ini` UTF-8 无 BOM；`.rdata` 语言列表 `english japanese schinese …`；`option.dat`/`gamemenu.dat`、`save%02d.sav`、`interruption.sav` 仅字面引用、本副本不存在。原引擎窗口栈为 GDI/USER32 + DInput8/DSound（无 d3d/ddraw 导入）。
- ✅ 共享音频能力对 MP3 的覆盖未确认（`runtime.rts` 含 3 条 MP3）；原生存档格式未观察。
- ✅ 适配器注册链：`crates/crysirror-launch/src/core.rs` 逐适配器 `register(&mut registry)?`（`cmvs` 在第 41 行、`tyrano` 在第 59 行）+ `src/detect.rs` `mod <engine>;` 与 `if let Some(plan) = <engine>::detect(dir, &names, &name)? { return Ok(plan); }`（`detect` 签名 `pub(super) fn detect(dir: &SourcePath, names: &[String], name: &str) -> Result<Option<Plan>>`）；`Plan { engine, project, profiles, mounts, evidence }`。worktree `/tmp/crysirror-dts` 现仅两未跟踪文件（`crates/crysirror-srpgstudio/README.md`、`docs/native-api/srpgstudio.md`），crate 尚无 `Cargo.toml`。

## 目标

1. 记录库可达（S1/S8）：`SDTS` 头与明文存储区可读（274 条记录逐条命名定位）；分记录加密的密钥派生经 `game.exe` 静态分析恢复并实现，解密结果经结构化明文自证；证伪即停在 ◉（一级 D6）。
2. 媒体池可达（S4/S8）：`SRTS` 索引语义经静态分析确证，PNG/JPEG 经共享 `ImageDecoder`、Ogg 经共享 `crysirror-audio` 解码，适配器内无私有解码算法；`SDAT` 读取；MP3 覆盖缺口显式登记。
3. JS 宿主接入（S8）：255 个脚本单元在共享 Boa 运行时上按定义序可求值；`root.*` 以 Rust 原生函数注册；⊘ 第二套解释器；JScript/ES3 方言差异逐项记录。
4. 宿主 API 全量契约（S4）：`root.*` 声明分母（typelib `FUNCDESC`）与 `ScriptCall_*` 27 钩子、32 事件命令类各有完整原生契约（参数形态、返回、等待、失败分支、依赖）并映射 `HostServices`；未覆盖者标 Open、调用可见失败；SATD 按 ADR 0105 登记。
5. 能力提取（S4）：图像、文本、合成、音频机制只经共享 API；适配器仅留原生语义、资源、等待与存档策略。
6. 宿主注册与文档（S4/S6）：launch 注册行与探测；crate README 记录 adopt 模式与 ABI profile；`docs/native-api/srpgstudio.md` 把实现、编译、行为三类证据分列；`docs/validation/srpgstudio.md` 记带命令与日期的行为证据；变更可作独立 PR 上游。

## 非目标

- 翻译与文本回写（一级 Non-Goals；`localization.dat`/`language.dat` 读取仅作容器能力，不做语言切换 UI）。
- 原生存档导入导出（`save%02d.sav` 信封未观察，留客户端 Save 挂载，不声明导入导出）。
- Integrated 模式；既有适配器语义；他域文件。
- 以仿真/动态分析替代静态分析（须 owner 另行授权）。
