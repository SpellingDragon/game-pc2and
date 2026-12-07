# Design: 06-srpgstudio-adapter

## 技术要点

- 文件簇：`crates/crysirror-srpgstudio/{Cargo.toml, README.md, SATD.md, src/{lib.rs, census.rs, crypto.rs, media.rs, script_js.rs, host_api.rs, event.rs, adapter.rs, archive/{mod.rs, sdts.rs, srts.rs, sdat.rs}}, examples/srpg_census.rs, tests/{sdts.rs, srts.rs, script_js.rs, host_api.rs, adapter.rs}}`；`docs/native-api/srpgstudio.md`（06.1 骨架，本域回填）、`docs/validation/srpgstudio.md`。Cargo.toml 沿 `crysirror-tyrano` 形态（`version/edition/rust-version` 取 workspace，`license = "MPL-2.0"`，`publish = false`；依赖 `crysirror-core/runtime/resource/image/audio/text/tasks` + JS 运行时依赖见决策「宿主注册面」+ `anyhow`/`log`）。
- **archive/sdts（`SDTS` v1）**：`pub struct Sdts { version: u32, groups: Vec<u32>, stores: Vec<Store> }`；`pub struct Store { offset: u64, records: Vec<Record> }`；`pub struct Record { name: String, offset: u64, len: u32, state: RecordState }`；`pub enum RecordState { Plain, Encrypted, Opaque }`；`pub fn read_header(r: &mut dyn RandomAccessReader) -> Result<Sdts>`；`pub fn read_store(r: &mut dyn RandomAccessReader, offset: u64) -> Result<Store>`（`store := u32 count, count × {u32 name_len, UTF-16LE 名+NUL, u32 data_len, data}`，逐条走到下一库首须精确对齐，偏差即具名失败）；`pub fn read_record(r, record: &Record, schedule: Option<&KeySchedule>) -> Result<Vec<u8>>`（`Plain` 直读；`Encrypted` 经 `crypto::decrypt`；`Opaque` 或 `Encrypted` 而无可用派生 → 具名失败 `sdts: bulk transform falsified|open`，⊘ 把密文当明文返回）。魔数非 `SDTS` 或版本非 1 → 具名失败。头字段 `0x00..0x11F`（含 `0x1C..=0xA4`/`0xB0..=0xEF` 两组 u32 与 `0x10A..=0x11F` 尾）中 ⚠️ 项按 06.2 静态分析回填语义，未证者保持 unassigned。
- **crypto**：`pub struct KeySchedule { /* 由静态分析所得参数；字段待定 */ }`；`pub fn derive(material: &[u8]) -> Result<KeySchedule>`；`pub fn decrypt(s: &KeySchedule, ciphertext: &[u8]) -> Result<Vec<u8>>`。输入材料与算法由 `game.exe` 静态分析确定（`CryptAcquireContextW` 的 prov/type、`CryptCreateHash` 的 alg id、`CryptHashData` 的输入字节、`CryptDeriveKey` 的 alg 与 flags、`CryptDecrypt` 的调用形态与逐记录 IV/填充）；每项在 `docs/native-api/srpgstudio.md` 记 RVA 证据。原语用第三方 crate（按所得算法选型），⊘ 手写密码原语。
- **archive/srts（`SRTS` v10）与 sdat（`SDAT` v0）**：`pub struct Srts { logical_size: u32, table: Vec<u32>, resources: Vec<ResourceRef> }`；`pub struct ResourceRef { offset: u32, len: u32, kind: MediaKind }`；`pub enum MediaKind { Png, Jpeg, Ogg, Mp3, Unknown }`；`pub fn parse(r) -> Result<Srts>`；`pub fn open_resource(r, &ResourceRef) -> Result<Vec<u8>>`。索引语义（`0x10..=0x94` 33 指针、`0x98` 表）经 `game.exe` 的 `SRTS` 比较点（`0x4919AA` 读 `[0x4E25BC]` 同址第二加载路径 ⚠️）静态分析确证；未证前以魔数清点寻址并标注 `index semantics open`。`pub fn read_sdat(bytes: &[u8]) -> Result<Sdat>`（`SDAT` + u32 版本 + 16 B 体；魔数不符具名失败；体角色未证前只透传）。
- **script_js（Boa 宿主 + `root.*` 绑定）**：`pub struct Js { /* 运行时句柄 */ }`；`pub fn new(profile: &JsProfile) -> Result<Js>`；`pub fn load_store(&mut self, store: &Store, r: &mut dyn RandomAccessReader) -> Result<LoadReport>`（UTF-16LE 原样解码为 JS 字符串，⊘ 经有损代码页；按库内定义序求值）；`pub struct LoadReport { units: usize, evaluated: usize, failed: Vec<(String, String)> }`；`pub fn eval_code(&mut self, text: &str) -> Result<JsValue>`（对应 `sys_executeCode`/`sys_isCondition`）；`pub fn call_hook(&mut self, name: &str, args: &[JsValue]) -> Result<JsValue>`（`ScriptCall_*`，晚绑定：每次按名取当前全局）。预置单元 `sys_*` 四函数、`defineObject`、`root` 在游戏单元之前求值。`JsProfile` 常量表记录 JScript/ES3 方言差异逐项（待核对清单）。
- **host_api（`root.*` + `ScriptCall_*`）**：`pub struct RootMember { name, args, result, evidence: EvidenceClass, status: Status, op: HostOp }`；`pub enum EvidenceClass { Documented, Static, Inferred }`；`pub enum Status { Handled, Open, OriginalNoop }`；`pub const ROOT_MEMBERS: &[RootMember]`（声明分母每成员一行；分母未知时显式 `denominator: unknown`）；`pub const HOOKS: [&str; 27]`；`pub fn call_root(&mut self, dispatch: &mut dyn FnMut(&RootMember, &[Value]) -> Result<Value>, member: &str, args: &[Value]) -> Result<Value>`（Ω 更正 2026-12-05：`HostServices` 无 `root.*` 词汇，成员→服务映射归 06.6；回调缝避免第二真相与宿主依赖）；`pub fn call_hook(...)`。未列入或 `Open` → 具名失败；`OriginalNoop` 须有原生证据。
- **adapter（render/input/audio 经 HostServices）**：`pub struct Config { game_dir, language: Option<String> }`；`impl VmAdapter for SrpgVm`（`engine_id()` = `"srpgstudio"`；`step(host, input, instruction_budget)` 返回 `VmYield`，预算 = JS 指令/循环配额；`snapshot`/`restore`/`restore_resources`；`export_original_save` 保持 `Unsupported`）；`impl VmFactory for Factory`；`pub fn register(registry: &mut AdapterRegistry) -> Result<()>`。`root.*` 的绘制/文本/音频成员映射 `HostServices`（图像经共享 `ImageDecoder`、音频经 `begin_audio_resource` 族 + `audio_playing`/`audio_info`、文本经共享 text、输入等待 → `VmYield::WaitForInput`、计时 → `WaitUntil`）；通道/提示策略留适配器。
- **census**：`pub fn census(dir: &Path) -> Result<Census>`；`pub fn require_game_dir(value: Option<OsString>) -> Result<PathBuf>`；`Census` 以 `key=value` 行输出（`sdts_store_records`、`sdts_js_units`、`sdts_png_records`、`sdts_bulk`、`rts_png`、`rts_jpeg`、`rts_ogg`、`rts_mp3`、`js_root_members`、`js_hooks`、`js_evaluated`）。`examples/srpg_census.rs` 以 `SRPG_CENSUS_GAME` 取目录，未设即报错。
- **待核对**（实现前逐项落 `docs/native-api/srpgstudio.md`，三类证据分列）：(1) 官方脚本文档版本与 1.316 的对应；(2) 98 个 `root.*` 成员逐个的（Ω 更正 2026-12-05：探针原计 101，其中 3 个匹配仅在注释文本，实际触达 98）参数形态/返回/等待——文档承诺 vs 静态证据（typelib `FUNCDESC`、调用点）；(3) typelib MIDL 名记录全解与 `FUNCDESC` 总数；(4) `SDTS` 头 `0x08..0xEF` 未分配字段语义；(5) `system.dat` 16 B 体角色；(6) `SRTS` 33 指针索引语义与逻辑大小差 66,556 B；(7) JScript/ES3 方言差异（块级 `function`、`arguments`、`with`、`typeof` 边界、保留字作属性名、UTF-16 码元语义）对 255 单元的影响；(8) 单单元最大字节数 vs 共享宿主 1 MiB 上限；(9) 第二 CLSID `{16D51579-…}` 角色；(10) 共享音频对 MP3 的覆盖。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| JS 运行时 | 复用工作区钉死的 Boa（`boa_engine = "=0.20.0"`，`Cargo.lock` 仅一版），⊘ 第二套解释器 | adopt 规则「不带第二套通用引擎」；与 tyrano/cocos2d 适配器同一解释器 | 另引 quickjs/v8——第二套通用引擎，违背 adopt；复用 Windows JScript——原平台组件，非跨平台且属执行原始组件 |
| 宿主注册面（`root.*`/`ScriptCall_*`/`sys_*` 如何进 Boa） | **Ω 裁决 B（2026-12-05）**：适配器直接依赖工作区钉死的 `boa_engine = "=0.20.0"`（`annex-b`）自建 `Context`——沿上游先例 `crysirror-tyrano/src/js.rs:145`、`crysirror-cocos2d/src/js/mod.rs:1190`（二者 `Cargo.toml` 均直接依赖同版 Boa 并 `Context::default()`），零改共享面。共享宿主 `crysirror-script-js` 公面不足为实证（`lib.rs:233` Context 私有、`:400-415` 仅内部注册 6 个 `__cs_*`、`:221-230` 钩子固定 8 名、`:344` 实参仅 `u64`、`:476` 单元上限 256） | 同一解释器同一版本（`Cargo.lock` 仅一版），不违反「⊘ 第二套解释器」；保持 F1「共享 crate 零改动」不变量；先例在场 | 候选 A：最小扩展共享宿主注册面（需改 `crysirror-script-js`，破坏本变更的零改动断言，且上游已两次选择直连） |
| 宿主 API 语义来源 | 静态证据为准（typelib `FUNCDESC`、脚本调用点、`.text` 调用形态）；官方脚本文档只作「文档承诺」一类证据，逐成员标注 | agents.md：无匹配官方材料处原生行为以原程序逆向证据为准；文档版本与 1.316 对应未证 | 仅凭官方文档实现——文档承诺非逆向证据，版本漂移不可见 |
| 解密失败处置 | 证伪（密钥派生依赖运行期独有材料、或须仿真/动态分析）→ 停 ◉ 等 Ω 裁，`docs/native-api/srpgstudio.md` 写 `falsified` 与证据 | 一级 D6；⊘ 代理自行缩小 adopt 范围或扩大到动态分析 | 静默跳过加密记录——注入编造值；以密文当明文——静默且不可归因 |
| `root.*` 分母 | 静态解 typelib MIDL 名记录取 `FUNCDESC` 总数；未闭合前清单写 `denominator: unknown`，98 触达成员为下界（Ω 更正 2026-12-05：探针原计 101，其中 3 个匹配仅在注释文本，实际触达 98） | adopt 契约要求全量清单（含样本未触达项） | 以 98 为全集——样本子集冒充全量（✗R29） |
| 未知调用 | 未列入或 `Open` 成员调用即具名失败，不入正常分派 | 「an allowlist is not an implementation」 | 返回 `undefined`/空对象——静默 |
| 密码原语 | 第三方 crate（按所得算法），⊘ 手写 | 原语非引擎私有语义 | 手写——重复造轮且易错 |
| MP3（3 条） | 登记共享能力缺口（ADR 0105），适配器不私自解码 | 共享 `crysirror-audio` 覆盖未证 | 私有 MP3 解码器——违背能力提取 |
| 真实数据验证形态 | `examples/srpg_census.rs` 环境变量门控（未设即报错），证据记 `docs/validation/srpgstudio.md` | 游戏数据不可入仓；沿 `ws2_census.rs`/`aoi_census.rs` 先例 | 入仓 fixture——违反不分发游戏数据 |
| 静态分析脚本位置 | 仓外 `~/.pc2android/analysis/srpgstudio-crypto/`（只读样本、只读 `game.exe`），结论与 RVA 回填 `docs/native-api/srpgstudio.md` | 沿 Bishop 02.1b 先例；分析工具与样本 ⊘ 入仓 | 入仓分析脚本与样本衍生物——分发风险 |

## 06.10 标题/菜单呈现与 present 帧提交（设计门 2026-12-06）

交付验收首红是标题帧纯黑：`/tmp/p2a-delivery-srpgstudio/title.png`（2400x1080，mean=0.0，colours=1，lit=0.00000），APK sha256 `3390e75b…`（`delivery-evidence.tsv`）。本节冻结 06.10 的场景路径、所需宿主面、帧提交策略与未知项；实现与证据另派，三锚随叶行冻结。

### 现状缺口（/tmp/wt-integration）

| 缺口 | 证据（文件:行） |
| --- | --- |
| `present` 不绘制 | `src/adapter.rs:539` 只做 16 ms 边界与 `event_frame`；crate 内无一次 `host.submit`（唯一 `submit` 是测试桩 `:1031`），`Command::PutVisual` 从未发出，宿主场景为空即黑帧 |
| 会话没有标题场景 | `Session.scenes` 只在事件帧压入 `0x0A`（`adapter.rs:581-593`），`Session::new` 为空（`:261`）；`changeScene` 行仍 `Open`，`getCurrentScene` 的 0 是空栈缺省而非标题记录 |
| 帧源是事件页而非标题 | `present` 驱动 `locate_page_list` 扫到的首个事件页（`src/event.rs:943`；零售为 `0xb10c` 的 `MessageShow` 页）；`finish_event`（`adapter.rs:613`）置 `event_idle` 后 `present` 永久 `WaitForInput`（`:540-542`） |
| 钩子无生产调用 | `Js::call_hook`（`src/script_js.rs:457`）、`HostScope::call_hook`（`:516`）、`host_api::call_hook`（`src/host_api.rs:1612`）只有定义；`docs/native-api/srpgstudio.md:259` 自述 "the port calls none of them" |
| 对象结果过不了宿主边界 | `value_of`（`adapter.rs:990`）对 `Variant::Handle` 具名失败（`:996-1000`）；`queryUI`/`queryTextUI`/`getSceneController`/`getGraphicsManager` 都返回对象，故全停在 `Open` |

### 原生派发点（game.exe 1.316，VA = 映像基址 0x400000）

| 环节 | RVA 证据 |
| --- | --- |
| 启动进入标题 | `0x402640` 读启动模式 `[esi+0x57150]`；为 0 时 `push 0; call 0x403660`（`0x402660..0x402661`） |
| `changeScene` | `0x403660`：场景栈复位 —— `[edi+0x56FB4]=0`、记录 `[edi+0x56FB8].type = sceneType`、计数 `[edi+0x57120]=1`（`0x403758..0x403773`）；若在装载态 `call 0x46F240`（`ScriptCall_Load`，`0x403788`），随后 `call 0x46EF50`（`0x403809`）= `ScriptCall_Enter` 派发 |
| `root.changeScene` | handler `0x427680` → `call 0x403660`（`0x42770D`） |
| 逐帧 move | 帧方法 `0x44EAB0` → `call 0x402770`（`0x44EBEE`）；`0x402770` 按 `[ebx+0x57120]` 计数、以 0x24 步长读 `[ebx+esi+0x56FB8]` 的 sceneType 与 `[ebx+esi+0x56FC4]+0xC` 的 commandType，`call 0x46F060`（`0x4027EE`）= `ScriptCall_Move` 派发 |
| 逐帧 draw | 帧方法 `0x44EC40` → `call 0x404C60`（`0x44EC7C`）；`0x404C60` 先 `Draw(sceneType, 0, -1)`（`0x404CD7`），再逐条 `Draw(sceneType, 1, -1)`（`0x404E24`）与事件层 `Draw(0x0A, layer, commandType)`（`0x404E4A`）→ 派发 `0x46F140` = `ScriptCall_Draw` |
| 字符串锚 | `ScriptCall_Enter/Move/Draw` 于 .rdata `0x4DCC44/0x4DCC68/0x4DCC88`；`ScriptCall_Load` `0x4DCD40`（派发 `0x46F240`）；`ScriptCall_Setup` `0x4DCCD4`（`0x44B472..0x44B486`）；`ScriptCall_Initialize` `0x4DCCA8`（`0x45EE58..0x45EE61`） |

### 脚本标题路径（data.dts 库内）

- Enter：`executive\executive-scriptcall.js:51` → `SceneManager.enterSceneManagerCycle`（`executive\executive-scenemanager.js:13`）→ `_createSceneObject(0)`（`:191`；`SceneType.TITLE = 0`，`:194` 取 `TitleScene`）→ `TitleScene.setSceneData`（`scene\scene-title.js:17`）：`SceneManager.setEffectAllRange` 取 `root.getScreenEffect()`；`_setBackgroundData` 取 `root.getSceneController().getSceneBackgroundImage(SceneType.TITLE)`（`:107`）。
- Move：`executive-scriptcall.js:74` → `moveSceneManagerCycle`（`scenemanager.js:29`）→ `TitleScene.moveSceneCycle`（`scene-title.js:33`）：FLOW→BLACKIN→SELECT；`root.querySoundHandle('titlemusic')`（`:146`）；SELECT 读 `_scrollbar.moveInput()`（`:165`）→ `InputControl.isSelectAction`（`singleton\singleton-inputcontrol.js:43`）→ `root.isInputAction/isMouseAction`。
- Draw：`executive-scriptcall.js:108` 层 1 → `drawSceneManagerCycle`（`scenemanager.js:52`）→ `TitleScene.drawSceneCycle`（`scene-title.js:59`）→ `_drawBackground`（`ScrollBackground`：`pic.getName/getWidth/getHeight` 与 `_picCache.drawStretchParts`，`utility\utility-scroll.js:209/225/270`）、`_drawLogo`（`root.queryUI('gamelogo_frame')` 后 `pic.draw`，`scene-title.js:213`）、`_drawScrollbar`（`root.queryTextUI('openingcommand_title')`，`:292`；`TextRenderer.drawFixedTitleText` → `TitleRenderer.drawTitle`：`createCacheGraphics`/`setRenderCache`/`drawParts`，`singleton\singleton-rendercontrol.js:666/672/754`；文字经 `:30` `drawRangeText` → `root.getGraphicsManager().drawTextRange`）。
- 菜单条目：`CommandMixer.mixCommand` 取 `root.getBaseData().getCommandLayoutList(CommandLayoutType.TITLE)`（`utility\utility-commandlayout.js:18/21`），文字为 layout 的 `getName()`。

### 所需 host_api 面（状态见 `src/host_api.rs`）

| 成员 | handler | 标题用途 |
| --- | --- | --- |
| `getSceneController` | `0x426540`，vt 0x0154 | 背景图 `getSceneBackgroundImage(0)`；`newGame` |
| `getScreenEffect` | `0x426580`，vt 0x015C | `setAlpha/setRange`（转场黑幕） |
| `queryUI` | `0x4272D0`（经 `0x427140` 查项目 UI 表） | `gamelogo_frame` 等图片对象 |
| `queryTextUI` | `0x427320`（经 `0x427140`） | 菜单文字色/字体/标题图 |
| `getGraphicsManager` | `0x4265C0`，vt 0x0128 | `drawText/drawTextRange/drawCharText/fill/fillRange/createCacheGraphics/setRenderCache/resetRenderCache` |
| `drawAsyncEventData` | `0x426810` | `ScriptCall_Draw` 层 1 的第二步 |
| `getLoadSaveManager` | `0x4267C0`，vt 0x0124 | `getSaveFileCount`（Continue 可选） |
| `getBaseData` | `0x426740`，vt 0x010C | 命令 layout 列表 |
| `querySoundHandle` | `0x427240` | `titlemusic` |
| `getMediaManager` | `0x4265E0`，vt 0x012C | 音量/音乐 |
| `isInputAction`/`isInputState`/`isMouseAction`/`isMouseState` | `0x425CE0/0x425CB0/0x425600/0x4255D0` | 菜单选择 |
| `changeScene` | `0x427680` | 标题→游戏 |
| `endGame` | `0x426F90` | EndGame 命令 |

已 `Handled` 的 `getGameAreaWidth/Height`、`getMouseX/Y` 直接复用；`getMetaSession/getExternalData/getConfigInfo` 属主菜单之后，非首帧阻断。

### present 帧提交策略（冻结）

1. 启动一次：`ScriptCall_Setup`（派发点 `0x44B486`）→ 等价 `changeScene(0)`：场景栈置 `[{type:0, command:None}]` 后调 `ScriptCall_Enter(0,-1)`；钩子失败具名上报，不吞。
2. 每帧（16 ms 边界）：按原生顺序 `ScriptCall_Move(sceneType, commandType)` → `ScriptCall_Draw(sceneType, 0, -1)`（无条件，`MapLayer` 自行在无地图时不绘制）→ `ScriptCall_Draw(sceneType, 1, commandType)`，事件层在其后（次序同 `0x404CD7/0x404E24/0x404E4A`）。
3. 绘制对象图：`GraphicsManager`/`TextUI`/`Picture`/缓存图由 Boa 对象图承接（`Variant::Handle` + 句柄表，句柄只在本帧有效），绘制调用写入 per-frame `DrawList`，不逐调用 `submit`。
4. 提交：帧末按 (kind, name, index) 派生稳定 `ObjectId`，`PutVisual` 差量 + 未被重绘对象的 `RemoveVisual`，一次 `host.submit`；空帧不提交（保留上一帧）。文字 → `Visual::Text`（bounds = 目标 range，font/layout_profile 来自 TextUI），图片/缓存 → `Visual::Sprite`（runtime.rts 资源名，`drawStretchParts` 的目标矩形）。
5. 让帧：标题处于 FLOW/BLACKIN/滚动/菜单动画时 `WaitUntil(now+16)`；仅当场景静态且等输入时 `WaitForInput`；`event_idle` 只表示事件命令结束，不再是 `present` 的停泊条件。
6. `fill/fillRange`/屏幕特效纯色无 `Visual` 变体：按具名未实现登记（ADR 0105），⊘ 以空文本或透明图伪造。

### 未知项（证据边界）

- 数据段 loader 序列（`0x45CE5A` 起）未解：`[0x503270]` 项目记录（首 16 B 为键副本，UI 度量在 `+0x6B0` 起）、UI/文本 UI 表（`0x427140` 查询）与命令 layout 列表都在其中 —— 沿用 `SATD-srpgstudio-event-loader-sequence`。
- `queryUI` 键 → `runtime.rts` 记录名的映射未证（引擎经项目表解析，非文件名直连）；`rts_png=1308` 只是分母。
- `getSceneBackgroundImage(sceneType)` 的原生解析（项目表 vs 运行时图名）未读。
- `drawParts` 的图集切分与缓存图（`createCacheGraphics`）的像素语义未读。
- 游戏区仍取 Config 占位 640×480（`SATD-srpgstudio-game-area`）；项目真实区未解前帧可出而布局非原生。
- 输入码位：`InputType`（BTN1..BTN8）与 `MouseType` 到 `InputFrame.buttons_*` 的映射未证。
- 启动模式 `[0x57150]` 仅读到「==0 进标题」的比较点，0 的业务语义（新启动）未证。

### 三锚（06.10，随叶行冻结）

- α⁺ `srpg_title_real_copy_commits_title_frame`（gated 真实目录：boot→Enter(0)→Move/Draw→提交非空，打印 `title_scene=0`、`title_draws=<n>`）；合成侧 `srpg_title_scene_draws_after_enter_and_move`。
- α⁻ `srpg_title_unanswered_member_fails_with_name`（标题路径命中 `Open` 成员时具名失败，不出黑帧）。
- 恢复 `srpg_title_reboot_reaches_same_frame`（同一库重开提交相同视觉集）。
- αᶜ `crates/crysirror-srpgstudio/src/adapter.rs#present`（帧驱动入口；生产调用方为 `step`）。

## 06.11 getConfigInfo / getUserExtension 接口语义（2026-12-07）

本节冻结两个宿主接口的原生语义取证与 adopt 方案。取证只读 `game.exe` 1.316（PE32，image base `0x400000`；capstone 5.0.7 一次性探针，脚本按「静态分析脚本位置」决策留在仓外、不入库），数据文件未执行、未写入。全部地址为 VA。

### 接口与派发

| 项 | `root.getConfigInfo` | `root.getUserExtension` |
| --- | --- | --- |
| handler | `0x426700`：`mov esi,[0x5032D8]`，非空时 `call [vt+4]`（AddRef）后写回 out 参数 | `0x426720`：同一形态，接口全局 `[0x5032DC]` |
| 构造点 | 初始化函数 `0x409BC0` 内 `0x40A03D..0x40A077`：`operator new 0x238`、`[edi]=0x4DEF94`、`[edi+0x230]=1`（引用计数）、`[edi+0x234]=0`（类型库派发槽） | 同函数 `0x40A091..0x40A0CB`：`new 0x238`、`[edi]=0x4DF144` |
| vtable | `0x4DEF94`，15 项 = IUnknown/IDispatch 7 项（AddRef=`0x45F0E0`，`lock xadd [this+0x230]`）+ 方法 8 项（槽 7..14） | `0x4DF144`，40 项 = 前导 7 项 + 方法 33 项（槽 7..39） |
| 类型库名 | `IScriptConfigInfo`（`.rsrc` typelib 相对 `0xCA90`；IID 16 B 于 `0x4E303C`，与 typelib GUID 表相对 `0x4EC4` 条目逐字节相等，该条目首字段 `0x206C` 即接口标识、次字段 `0x840` 用途未证） | `IScriptUserExtension`（相对 `0xCB74`；IID 于 `0x4E31EC`，GUID 表相对 `0x4EDC`，首字段 `0x20D0`、次字段 `0x750` 用途未证） |
| 成员表 | 8 项（名字表 run 7 项 + `getMaxParameter` 名字记录与单位类接口共享，见 ⚠️） | 33 项（名字表 run 33 项，与 vtable 槽 7..39 严格同序） |

名字表记录格式（实证）：`{DWORD 接口标识, DWORD 第二字段（用途未证）, WORD 名长, WORD 压缩位, ASCII 名}`；`IScriptConfigInfo` 成员 run 依次为 `getWindowTitle`/`getGameTitle`/`getStaffRollString`/`getMaxValue`/`getBattleValue`/`isGameOptionOn`/`getResolutionIndex`，`IScriptUserExtension` 的 33 项 run 与下表同序。类型库详情页（block `0x206C`/`0x20D0` 的 `+0x18` 与 FUNCDESC 页）分别只列 7/10 项，是该页的函数数、不是成员全集（与 vtable 8/33 项及调用面矛盾，已按名字 run + vtable + 调用点判全）。

### 方法表（槽 7 起，RVA 为函数体；参数界与读取字段为体证据）

`IScriptConfigInfo`（8 项）：

| 槽 | JS 名 | RVA | 参数界 | 读取（project=[0x503270]） | 返回 |
| ---: | --- | --- | --- | --- | --- |
| 7 | `getWindowTitle` | `0x428EA0` | 0 | `+0x2D8` 宽串（BSTR，`OLEAUT32!#2`） | text |
| 8 | `getGameTitle` | `0x428F50` | 0 | `+0x2DC` 宽串 | text |
| 9 | `getStaffRollString` | `0x4290B0` | 0 | `+0x2E0` 宽串（HeapAlloc+lstrcpyW 后 SysAllocString） | text |
| 10 | `getMaxValue` | `0x4291A0` | idx≤6，越界 out=0 | `+0x310+idx*4` | number |
| 11 | `getMaxParameter` | `0x4291E0` | idx≤0xA，越界 out=0 | `[0x503080+idx*4]` 非零优先，否则 `+0x32C+idx*4` | number |
| 12 | `getBattleValue` | `0x429240` | idx≤3，越界 out=0 | `+0x358+idx*4` | number |
| 13 | `isGameOptionOn` | `0x429280` | 无界（见 ❓4） | `+0x2F0+idx*4` 非零 | bool |
| 14 | `getResolutionIndex` | `0x4292B0` | 0 | `+0x368` | number |

`IScriptUserExtension`（33 项，槽序 = 名字 run 序）：

| 槽 | JS 名 | RVA | 读取（project 偏移） |
| ---: | --- | --- | --- |
| 7 | `getVoiceCategoryName` | `0x429000` | `+0x388` 宽串 |
| 8 | `getVoiceExtIndex` | `0x4292D0` | `+0x38C` |
| 9 | `getCriticalFactor` | `0x4292F0` | `+0x3A0` |
| 10 | `getEffectiveFactor` | `0x429310` | `+0x3A4` |
| 11 | `getSupportRange` | `0x429330` | `+0x3AC` |
| 12 | `getExperienceRate` | `0x429350` | `+0x42C` |
| 13 | `isDemoMapSoundEnabled` | `0x429370` | `+0x3B0`（bool） |
| 14 | `getDemoMapId` | `0x429390` | `+0x3D0` |
| 15 | `getLowExperienceFactor` | `0x4293B0` | `+0x3FC` |
| 16 | `getHighExperienceFactor` | `0x4293D0` | `+0x400` |
| 17 | `isUserOptionOn(idx)` | `0x4293F0` | idx≤0x1A；27 指针表（按序 `+0x390,394,39C,3A8,3B4,3B8,3BC,3C0,3C4,3C8,3CC,3DC,3E0,3E4,3E8,3F0,3F4,3F8,404,408,40C,410,414,41C,420,3EC,428`），越界 FALSE |
| 18 | `isMotionGraphicsEnabled` | `0x429540` | `+0x390` |
| 19 | `isWeaponInfinity` | `0x429560` | `+0x394` |
| 20 | `isGuestTradeEnabled` | `0x429580` | `+0x39C` |
| 21 | `isFullItemTransportable` | `0x4295A0` | `+0x3A8` |
| 22 | `isFixedExperience` | `0x4295C0` | `+0x3B4` |
| 23 | `isClassLimitEnabled` | `0x4295E0` | `+0x3B8` |
| 24 | `isSkillInvocationBonusEnabled` | `0x429600` | `+0x3BC` |
| 25 | `isUnitCommandMovable(id)` | `0x429620` | 遍历 `+0x298` 链表（节点 `{next+4, key+0xC}`），命中 TRUE |
| 26 | `isCounterattackAllowed()` | `0x429680` | 常数 TRUE（`or ecx,-1`，不读字段） |
| 27 | `isLeaderGameOver` | `0x4296A0` | `+0x3C4` |
| 28 | `isWeaponLostDisplayable` | `0x4296C0` | `+0x3C8` |
| 29 | `isDropTrophyLinked` | `0x4296E0` | `+0x3CC` |
| 30 | `isAggregationVisible` | `0x429700` | `+0x3DC` |
| 31 | `isSkillAnimeEnabled` | `0x429720` | `+0x3E0` |
| 32 | `isMessageUnitNameDisplayable` | `0x429740` | `+0x3E4` |
| 33 | `isAllyBattleFixed` | `0x429760` | `+0x3E8` |
| 34 | `isFullDopingEnabled` | `0x429780` | `+0x3F0` |
| 35 | `isWeaponLevelDisplayable` | `0x4297A0` | `+0x3F4` |
| 36 | `isBuildDisplayable` | `0x4297C0` | `+0x3F8` |
| 37 | `isAIDamageZeroAllowed` | `0x4297E0` | `+0x404` |
| 38 | `isAIHitZeroAllowed` | `0x429800` | `+0x408` |
| 39 | `isTurnDamageFinishAllowed` | `0x429820` | `+0x40C` |

布尔读取一律 `neg/sbb` 后写 2 字节 VARIANT_BOOL；数值写 4 字节。槽 17 的 27 指针表含 10 个无具名成员的字段（`+0x398/+0x3C0/+0x3EC/+0x410/+0x414/+0x418/+0x41C/+0x420/+0x424/+0x428`，见 ❓7），它们只经 `isUserOptionOn` 下标触达。

### 取值来源链

| 环节 | 证据 | 结论 |
| --- | --- | --- |
| 项目对象 | `0x45E140` 函数 `0x45E149` 分配 0xBC8、`0x491B70` 构造，`mov [0x503270],eax` 于 `0x45E160`；构造器把 `+0x2D8..+0x2EC` 与 `+0x2C0..+0x2D4` 等清零 | `[0x503270]` = 项目记录基址，本两接口读取的都是它的字段 |
| 数据段移交 | `0x45CE23..0x45CE31` 把段首 16 B（key 副本）`movups` 到 `[0x503270]`；`0x45CE38..0x45CE57` 读前导字（`0xFF` 多跳一字） | 项目记录来自 data.dts 尾段（06.7 已证） |
| 版本门 | `[0x503268]` 由 `0x45C86B` 从 SDTS 头 `0x08` 写入（本 copy `0x524`）；段内 loader 以它为门 | 字段出现与否按项目数据版本门控（⚠️ 门值的语义归类） |
| 三字符串 | `0x494160`（ecx=project+0x1F8）在 `0x49437E..0x4943B0` 连续 6 次 `0x48EFD0`（`u32` 字节长 + UTF-16LE）写 `+0xE0..+0xF4`（即 project `+0x2D8..+0x2EC`）；前三个正是 `getWindowTitle/getGameTitle/getStaffRollString` | 字符串写点实证 |
| 扩展块（UserExtension 全部具名成员） | `0x483540`（ecx=project+0x388）：先 `0x48EFD0` 读 voice category 名到 `+0x388`，再按 `[0x503268]` 门读 `u32` 跑步 `+0x38C..+0x42C`，门不满足写原生默认（如 `+0x3E0/+0x3E4←0`（门 0x409/0x40F）、`+0x3E8←1`（0x413）、`+0x3F0←1`（0x418）、`+0x3FC/+0x400←100`（0x42B）、`+0x404..0x40C←1`（0x431）、`+0x42C←1`（0x4A6）等） | 每一具名布尔/数值字段的写点与门默认实证 |
| 数值块（ConfigInfo `+0x2F0..+0x368`） | 读取侧见方法表；写入侧在 `.text` 全域无固定位移/`lea`/`rep movsd` 形态的写点（字节级扫描 `89/c7 <modrm> disp32`、`8D <modrm> disp32`、`F3 A5`） | ❓1：写入路径未定位，不得猜值 |

字符串 getter 在 `[0x5102D0]==0` 时改从 `[0x503380]` 链表按键 0/1/3/4 取值、缺省空串（`0x428EB8..0x428F10`、`0x429018..0x429070`、`0x4290C8..0x429127`）；零售路径 `[0x5102D0]` 非零、直接读项目字段（⚠️ 回退面语义见 ❓3）。

### adopt 方案

1. **项目段解码先行**（06.11a）：新增 `crates/crysirror-srpgstudio/src/project.rs`，`pub fn decode_project_config(section: &event::DataSection) -> Result<ProjectConfig>`，按 `0x45CE5A` loader 链的 cursor 顺序精确走段（六文本块 `0x49437E..`、`0x483540` 的 voice 名 + 门控 u32 块，门默认值照原生分支写），越界/对不齐即具名失败；`ProjectConfig` 每字段注来源（读取点 RVA + project 偏移 + 门值/默认）。ConfigInfo 数值块写入点定位后才解码该块；定位失败则该块字段在 06.11b 保持具名 `Open`，不猜值（❓1）。
2. **接口发布**（06.11b）：`host_api.rs` 两行由 `Open` 升 `Handled`（证据列改写为上两表）；`RootSurface::call_root_object`（`adapter.rs`）新增 `getConfigInfo`/`getUserExtension` 两臂，`script_js.rs` 按上表逐成员构建两个 Boa 对象：文本成员回答 `JsString`（UTF-16LE 原样解码），数值/布尔成员回答项目段数值；`isUserOptionOn` 的 27 下标按原生指针表映射。对象不缓存为全局单例（每次调用重取当前会话的 `ProjectConfig`，与 `getMetaSession` 的稳定单例形态不同）。
3. **失败可见**：未声明成员名 → 具名失败并报接口名（`IScriptConfigInfo`/`IScriptUserExtension`）；`ProjectConfig` 缺失或段截断 → 具名失败并报字段与偏移，⊘ 空串/0 伪造。有界 getter 的越界回答镜像原生（0/FALSE，属原生分支而非默认值）；`isGameOptionOn` 原生无界读邻近 project 字段，端口只回答 0..7，其余索引具名失败并写明该差异（❓4）。
4. **资源边界**：只复用已有 data.dts 读取面（`archive::sdts::read_data_section` → `event::DataSection`，adapter 启动阶段已解密），⊘ 私有 I/O、⊘ 猜值、⊘ 改共享 crate 公面。

### 失败可见策略（摘要）

| 情形 | 行为 |
| --- | --- |
| 未声明的成员名 | 具名失败：`IScriptConfigInfo`/`IScriptUserExtension` 不声明 `<name>` |
| 段截断/文本长越界 | 具名失败：报字段、偏移与段长 |
| ConfigInfo 数值块未解码（若 ❓1 未清） | 对应成员保持 `Open`，调用具名失败，不返回猜值 |
| 有界索引越界 | 镜像原生：数值 0 / FALSE |
| `isGameOptionOn` 越界 0..7 | 具名失败（原生无界行为不可安全镜像，文档化差异） |

### ❓ 清单（补证）

1. **ConfigInfo 数值块 `+0x2F0..+0x368` 写入点**：已证读取侧与项目对象；未证谁写这 31 个 dword（8 游戏选项 + 7 上限值 + 11 上限参数 + 4 战斗值 + 分辨索引）。补证：段内块拷贝（`rep movsd` 家族、预置基址的 `[reg+ecx*4]` 循环）、密文 bulk 组记录、或运行期默认/编辑器写入；落 `docs/native-api/srpgstudio.md` 06.11 勘误。
2. **`getMaxParameter` 名字记录缺失**：`IScriptConfigInfo` 的 FUNCDESC 页只列 7 项，且名字 run 无该项；名字串 `getMaxParameter` 由单位类接口（typelib 相对 `0x9658` 的名字记录）持有。槽 11 的 11 项读取 + 游戏调用点 `DataConfig.initSingleton`（`getMaxParameter(i)`, i<11）+ 槽序推定其为该成员（⚠️）。补证：读 FUNCDESC 名字索引表（记录区尾部 `{memid,0x6002}` 对）或跟踪该对象派发槽 `[obj+0x234]` 的 `GetIDsOfNames`。
3. **`[0x5102D0]` 与 `[0x503380]` 回退链表**：键 0/1/3/4 对应的语言/标题字符串来源未读；零售路径不经此面，adopt 不实现回退、缺失即具名失败。
4. **`isGameOptionOn` 无界索引**：原生 `mov ecx,[project+idx*4+0x2F0]` 无门，越界读相邻字段；端口策略如上，需在 SATD 登记。
5. **`isUnitCommandMovable` 的 `+0x298` 链表**：节点键 `+0xC` 的业务含义（单位 id/类 id？）与填充函数（`0x4834B0` 写 `+0x294/+0x298`）未读全。
6. **门值 `[0x503268]` 归类**：来源（SDTS 头 `0x08`）实证；其值域与「项目数据版本」的对应（0x3EA..0x4D2 共 30 余门）未逐条命名，仅作为「字段存在性」门使用。
7. **UserExtension 10 个无名 dword**（`+0x398/+0x3C0/+0x3EC/+0x410/+0x414/+0x418/+0x41C/+0x420/+0x424/+0x428`）：无具名 getter，只经 `isUserOptionOn` 下标暴露；其业务名未证，端口按索引原样回答数值/布尔即可。
8. **`getMaxParameter` 覆盖表 `[0x503080+idx*4]`**：写入者仅见 vtable 外函数 `0x429220`（无直接调用点），引擎是否在运行期填充未证；端口以项目字段为准，覆盖表未填充时不改变回答。

### 复跑

一次性探针（不入仓）：`python3 /tmp/srpg_cfg_probe.py handlers`（两 handler 体）、`python3 /tmp/srpg_cfg_probe.py dump 0x409bc0 0x40a200`（构造序列）、`python3 /tmp/srpg_cfg_probe.py dump 0x428ea0 0x4298a0`（两 vtable 方法体）、`python3 /tmp/srpg_cfg_probe.py dump 0x45ce23 0x45d1f8`（段移交与 loader 链）、`python3 /tmp/srpg_cfg_probe.py dump 0x483540 0x4839c0`（扩展块门与默认）、`python3 /tmp/srpg_cfg_probe.py dump 0x494160 0x494460`（文本块）。typelib 证据为 `.rsrc` 文件偏移 `0x1457C0` 起（`MSFT`，version 2，LCID 0x0409）；名字记录/GUID 表相对偏移见上表。capstone 要求 `==5.0.7`。

## 三锚（冻结）

- Ω 口径（2026-12-05）：过滤/文件目标运行一律核对 `test result: ok. N passed`（N≥1）；空转绿不算；文档型叶以具名断言命令为锚；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`srpg_sdts_walks_store_to_exact_end`、`srpg_sdts_reads_store_and_decrypts_record`、`srpg_rts_index_locates_synthetic_resource`、`srpg_rts_decodes_png_via_shared_decoder`、`srpg_sdat_reads_digest_field`、`srpg_js_loads_all_script_units_in_definition_order`、`srpg_js_root_minimal_set_answers_through_host_services`、`srpg_js_single_interpreter_only`、`srpg_root_call_dispatches_listed_member`、`srpg_hook_call_round_trips_variants`、`srpg_evidence_classes_are_listed_per_member`、`srpg_open_api_is_registered_in_satd`、`srpg_factory_registers_srpgstudio_engine`、`srpg_readme_records_adopt_mode_and_profile`、`srpg_validation_doc_separates_evidence_classes` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`srpg_sdts_falsified_key_reports_named_error`、`srpg_sdts_bad_magic_or_version_rejected`、`srpg_census_requires_game_dir_env`、`srpg_rts_truncated_index_rejected`、`srpg_js_unknown_root_member_fails_visibly`、`srpg_unlisted_root_member_fails_with_name`、`srpg_inventory_has_no_partial_rows`、`srpg_invalid_config_is_rejected` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：真实游戏目录经 `examples/srpg_census.rs` 调 `census::census`（目录取自环境变量 `SRPG_CENSUS_GAME`，未设即具名报错；`key=value` 行输出；下列命令为本机取值，他机自设；`rts_ogg` = Ogg 音频流数 157——文件内 `OggS` 页签名计数为 1,424，口径勿混（Ω 2026-12-05 晚实证））；本域 PR 自含宿主注册；共享 crate 零改动（含 `crysirror-script-js`）—— 验证：cd /tmp/crysirror-dts && touch /tmp/p2a-srpg-ro.stamp && find "$HOME/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" | LC_ALL=C sort > /tmp/p2a-srpg-ro.before && SRPG_CENSUS_GAME="$HOME/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" cargo run --release -p crysirror-srpgstudio --example srpg_census 2>&1 | tee /tmp/p2a-srpg-census.log | tail -1; grep -q 'sdts_store_records=274' /tmp/p2a-srpg-census.log && grep -q 'sdts_js_units=255' /tmp/p2a-srpg-census.log && grep -q 'rts_png=1308' /tmp/p2a-srpg-census.log && grep -q 'rts_ogg=157' /tmp/p2a-srpg-census.log && grep -q 'js_root_members_code=98' /tmp/p2a-srpg-census.log && grep -q 'js_hooks=27' /tmp/p2a-srpg-census.log && find "$HOME/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" | LC_ALL=C sort > /tmp/p2a-srpg-ro.after && cmp -s /tmp/p2a-srpg-ro.before /tmp/p2a-srpg-ro.after && test -z "$(find "$HOME/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" -type f -newer /tmp/p2a-srpg-ro.stamp)" && grep -n "crysirror_srpgstudio::adapter::register" crates/crysirror-launch/src/core.rs && git -C /tmp/crysirror-dts rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-dts diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc crates/crysirror-script-js)"
