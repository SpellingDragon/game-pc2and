# Design: 07-artemis-adapter

## 技术要点

- 文件簇：`crates/crysirror-artemis/{Cargo.toml, README.md, SOURCE_NOTES.md, SATD.md, src/{lib.rs, pfs.rs, pfs.LICENSE, script.rs, script.LICENSE, bindings.rs, vm.rs, host_map.rs, adapter.rs}, examples/artemis_census.rs, tests/{pfs.rs, script.rs, bindings.rs, vm.rs, adapter.rs, readme.rs}}`；`docs/native-api/artemis.md`、`docs/validation/artemis.md`。Cargo.toml 沿 `crysirror-aoi` 形态（`version/edition/rust-version` 取 workspace，`license = "MPL-2.0"`，`publish = false`）；依赖 `crysirror-core`/`crysirror-runtime`/`crysirror-lua`/`crysirror-resource`/`crysirror-image`/`crysirror-audio`/`crysirror-text`/`crysirror-tasks`/`anyhow`/`serde`/`serde_json`/`encoding_rs`/`sha1 = "0.11"`（沿 `crysirror-renpy` 先例）/`log`；dev 依赖 `tempfile`。骨架、根 `Cargo.toml` 两行与 `Cargo.lock` 随 07.2 建立。MIT 声明按仓内惯例留在源文件头部注释与同目录的 `src/pfs.LICENSE`/`src/script.LICENSE`（沿 `crysirror-image/src/{crxd.rs,crxd.LICENSE}` 形态），出处汇总入 `SOURCE_NOTES.md`。
- **archive pf8（`src/pfs.rs`；4 卷、XOR 自恢复）**：`pub fn mount(dir: &Path) -> Result<Pack>` 枚举根下 `root.pfs` 与 `root.pfs.NNN`，按 NNN 升序挂载，后卷覆盖前卷（`.002` 的 292 名全部覆盖 `root.pfs` 同名条目）。`Volume` 解析头（`pf8`、u32 @3、u32 @7）与记录（u32 name_len / name / u32 reserved / u32 offset / u32 size，自 0x0B 连续无填充），校验「记录末端 = 7 + u32@3 − 辅助块」与「条目 offset+size 不越卷末」，任一不符即整体失败并指出卷名与条目名；条目体按存储偏移 seek 读取，⊘ 累积游走（`.000` 有空洞）。`pub fn derive_pad(index: &[u8]) -> [u8; 20]` = SHA-1(文件 `[7, 7+u32@3)`)，条目体与 pad 循环 XOR。辅助块 `(count+1)*8+8` 字节不解析，但参与哈希。条目名以 `/` 分隔、大小写保留、原样作键（更正探针「反斜杠」）。`.mp4` 明文例外：07.2 先静态检索 exe 的加密例外依据；无依据时该条目读取具名失败并列「明文/解密」两种解读，⊘ 猜。
- **script（Lua 5.1 经共享 `crysirror-lua`；`.ast`/`.lua`/`.ipt`/`.iet`/`.asb` 加载策略；`src/script.rs`）**：`pub fn parse(name: &str, bytes: &[u8]) -> Result<Script>` 按扩展名分派。(a) `.ast`/`.lua`/`.ipt` 为 Lua 5.1 源码，本层**不编译不改写**，原样字节连同 chunkname 交 `vm`/`bindings` 经共享 `crysirror-lua`（`Lua::with_dialect(Dialect::Lua51)` + `compile`）——`.ast` 是被执行以构造 `ast` 表的普通 Lua 源码，`.ipt` 是构造 `ipt` 表的普通 Lua 源码，二者都不是独立脚本格式；行尾 LF/CRLF 混存不归一；若遇 `\x1bLua`/`\x1bLJ` 字节码头则交共享 `Lua::load_any`，适配器不私译。(b) `.iet` 解析为标签流：`*label` 行、`[tag]`/`[tag key="value"]`/`[tag 裸词…]` 行、`[lua] … [/lua]` 块（块内源码原样保留为 Lua 块项）、`//` 注释（行首；`[lua]` 块内为 Lua 自身 `--`）。(c) `.asb` 解析：头 `ASB\0\0` + i32 条目数；条目 i32 type 0 = 命令（字符串名、i32 行号、i32 属性数、属性名/值字符串对）、1 = 标签；字符串 = i32 长度 + UTF-8 + NUL；未知 type、尾部剩余字节、字符串长度不符皆具名失败。`.iet` 与 `.asb` 产出同一 `Script { items: Vec<Item> }`（`Item::{Label, Tag{name, attrs, source}}` + Lua 块），行号与来源文件名随项携带供可见失败定位。
- **tags/CLua 绑定（Rust 原生函数注册进共享 Lua；`src/bindings.rs`）**：`pub struct Bindings`，`Bindings::install(lua, …)` 把 **使用面**的 `CLua` 方法注册进共享 Lua：每个方法名 → `Lua::host_function(id)`，`e` 对象为 userdata，`impl crysirror_lua::Host`：`index` 按方法名返回对应 host function；`call` 以 id 分派到 Rust 实现；`require` 按 `Host` 契约处理未加载模块（能在 pack 内定位同名 `.lua` 则编译返回，否则 `Ok(None)` 交共享 stdlib 报错）；`print` 进日志。方法实现只做原生语义与资源/等待策略，各方法语义以 07.4/07.5 的静态证据为准，⊘ 预设；已见的调用形态：`e:include("system/init.lua")`（带扩展名）与 `e:include("adv/var")`（框架列表无扩展名）从 `Pack` 读取后交共享 `compile`，`e:tag{…}`/`e:enqueueTag{…}` 入 tag 队列，`e:var("game.os")` 访问原生变量。**`tags.*` 不在此重写**：112 个 `tags.<名>` 是游戏框架 `system/extend/*.lua` 定义的 Lua 函数，原样运行；适配器提供的是 tag 分派点——tag 出队时按原生优先级查 `tags[name]`（Lua 调用）或原生目录（Rust 实现）。注册表 = 「使用面 ∪ 44 名静态表」的已知集；已知集内未实现者调用可见失败，已知集外的 `e:<名>` 索引返回 nil（忠实 luabind 的未注册语义）并计数入 `diagnostics`。
- **vm（`src/vm.rs`）**：`pub struct Machine`，`Machine::boot(client, pack, config)` 读 pack 内 `system.ini`（`WIDTH/HEIGHT/BOOT/SAVEPATH`），`parse` 启动 `.iet`；`pub fn step(&mut self, host: &mut dyn HostServices, input: InputFrame, budget: u32) -> Result<VmYield>` 驱动两层：原生标签流（`[calllua]` 调 Lua 全局函数并传入 `e`；`[lua]` 块编译进共享 Lua；`[call]`/`[jump]`/`[return]`/`[stop]` 控制流按 label 寻址，`.asb` 经 `e:tag{"jump", file=…, label=…}` 进入同一标签流）与 tag 队列（`e:tag`/`e:enqueueTag` 入队，`[wt]` 出队执行到队列排空或遇资源等待）。`VmYield` 映射：`[wt]` 队列排空前让出 → `WaitUntil`；需要输入的 tag（`wait`/`dialog`/选择）→ `WaitForInput`；`[stop]` → `Halted`；预算耗尽 → `BudgetExhausted`。`[wt]` 与队列的等待模型在 07.1 标 ❓，07.4 先静态读取原生分派点再定稿，⊘ 凭直觉固化。未知 tag（不在原生 146 名目录 ∪ `tags` 定义 ∪ 宏表）与 Open 契约一律可见失败，错误含来源文件、label 与项序号。6 个重名 tag 的优先级先在 exe 分派点静态读取（07.4 子项），静态不可定则 6 名标 Open 并报 Ω。
- **render/audio 经 HostServices（`src/host_map.rs`）**：tag/方法 → `HostServices` 映射表。图像（`bg`/`fg`/`lyc`/`lyprop`/`anime`/`trans`/`flip`）→ `begin_canvas_image`/`begin_layer_prefix_image` 族与共享图层属性；音频（`splay`/`seplay`/`sfade*`/`span`）→ `begin_audio_resource`/`begin_encoded_audio_resource` + `audio_playing`/`audio_info`；文本（`text`/`name`/`ruby`/`chgmsg`）→ 共享 `crysirror_text`；输入（`isDown`/`getMousePoint`…）→ `InputFrame`；视频（`video`/`movie`）→ 控制流契约 + 帧 unsupported（共享缺口登记）；存档（`save`/`load`/`autosave`）→ `export_original_save`/`import_original_save` 保持默认 Unsupported 并登记 SATD；`httpget`/`httppost`/`purchase`/`trophy`/`openbrowser`/`callShellExecute` → 原生为平台/网络副作用，本域显式 unsupported（⊘ 打开网络或外部进程）。`lyshader` → unsupported（登记）。
- **census（`examples/artemis_census.rs`）**：环境变量 `ARTEMIS_CENSUS_GAME` 取真实游戏根（未设即具名报错，不静默跳过），只读挂载四卷，输出 `key=value` 行：`volumes`、`unique_names`、`overridden`、`pads_sha1_verified`（SHA-1 派生 pad 解密后签名成立的卷数）、`scripts`、`asb_parsed`、`clua_used`（`e:<方法>(` 去重数）、`clua_used_off_static_table`、`tags_defined`、`tags_called`、`ast_commands`、`native_tags_used`，以及逐名清单；并对真实 `first.iet` 执行 `Machine::boot` 到首个 `[wt]`，输出 `boot_first_wait=…`（label 与已执行项数）。清点规则（正则/语法）与 `tests/bindings.rs` 的合成语料测试共用同一实现，⊘ 两套。
- **adapter（`src/adapter.rs`）**：`Config { profile, boot, canvas, save_path }` + `validate`；`ArtemisVm`（`impl VmAdapter`：`engine_id()` = `"artemis"`、`snapshot_schema`、`step`、`snapshot`/`restore` 在原生快照策略落地前返回 Unsupported 并登记 SATD、`diagnostics`）；`Factory`（`impl VmFactory`，`create` 时 `mount` + `Machine::boot`）；`pub fn register(registry: &mut AdapterRegistry) -> Result<()>`，与 `crysirror-willplus/src/adapter.rs` 同构。launch：`src/detect/artemis.rs::detect(dir, &names, &name)` 以 `root.pfs` 魔数 `pf8` + pack 内 `system.ini` 识别，读 `WIDTH/HEIGHT/BOOT`，产出 `Plan { engine: "Artemis", … }`；`core.rs` 的 `register` 调用与 `Config::validate` 分支、`detect.rs` 的 `mod artemis;` + `detect` 分支、launch `Cargo.toml` 依赖行、根 `Cargo.toml` 两行、`docs/NATIVE_ADAPTERS.md` Artemis 段、`docs/native-api/README.md` 索引行（手工同步，Ω 更正 2026-12-05 晚）、`docs/validation/artemis.md`。
- 共享能力原则：Lua 执行、图像解码、字形与文本排版、图层合成、音频解码混音、视频解码一律经共享 crate；适配器内不留第二套解释器、渲染器、混音器或解码器。游戏自带 Lua 框架是数据，不是适配器代码。

## 宿主窗口观察（07.14：`var system="fullscreen"` 的发布路径）

**结论**：引擎侧查询契约已随 07.11 落地且头侧有值；交付验收在 item 4 停住的原因是**宿主未发布 `window_fullscreen`**（`/tmp/p2a-delivery-artemis/menu.md` 原文：``tag `var`: `system="fullscreen"` is Open: the host publishes no fullscreen observation (handler 0x178380)``）。缺口在平台 host 面，不在适配器。

链路与现状（集成树 `fork-main-integration@691147fe`，2026-12-06 静态核对）：

| 环节 | 位置 | 现状 |
|---|---|---|
| 引擎查询 | `crates/crysirror-artemis/src/vm.rs:1137-1151` | `system="fullscreen"` → `host.window_fullscreen(self.client)`；`Some(true/false)` → `"1"/"0"`，`None` → 具名失败「host publishes no fullscreen observation」 |
| 查询语义 | `crates/crysirror-artemis/src/host_map.rs:503-509`（表项 `:515`） | 原生读窗口对象 fullscreen 标志（vtable `+0x54`，`0x126b90` = `mov al, [ecx+0x5c]`），由 `exec command="fullscreen"` 的 `SetWindowPos` 路径切换 |
| 服务实现 | `crates/crysirror-runtime/src/runtime.rs:162,1506-1509` | `impl HostServices for SharedHost::window_fullscreen` 返回字段；缺省 `None`（`:2618`） |
| 桌面宿主 | `crates/crysirror-desktop/src/app.rs:532,758,1267` | winit 路径发布 `Some(window.fullscreen().is_some())`，挂起清 `None` |
| 嵌入宿主（Android/iOS 共用） | `crates/crysirror-desktop/src/app/embedded.rs:44-58,472-473` | `Mailbox` 有 `paused`/`stop`/指针等，只发布 `window_focused`/`window_minimized`；**无 fullscreen 字段与发布行（缺口）** |
| JNI 面 | `crates/crysirror-mobile/src/lib.rs:45-54,128-149`、`src/android.rs:83-106` | `insert_session` 不接收窗口观察；`command` ops = status/resize/input/pause/close；`Native.start(request, surface, width, height)` 无全屏实参（缺口） |
| Java 宿主 | `skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java:139-154,244-266,361-371` | 以 `hideSystemBars()` 进沉浸；启动/回调均未向原生发布任何窗口状态（缺口）；`Native.java:6-12` 无全屏形参 |
| 头侧 | `crates/crysirror-artemis/tests/vm.rs:191,332`、`tests/bindings.rs:357,398-425` | 替身覆盖 `Some(false)`/`Some(true)`/`None`（`None` 即具名失败），07.11 头侧门已绿——引擎契约不缺，缺的是宿主真值 |

**发布路径设计**（宿主发布 → 服务实现 → 引擎查询）：

1. **观察语义**：`fullscreen := !isInMultiWindowMode()`。证据：原生分支读窗口 fullscreen 标志，语义是「窗口是否占满显示」；Android 宿主没有桌面式带装饰窗口态，唯一使窗口不占满显示的宿主事实是多窗口（分屏）模式（模板 `minSdk = 28`，`isInMultiWindowMode` API 24+）。PiP 未启用（模板 manifest 无 `supportsPictureInPicture`），不入本期观察面。⊘ 恒 `true`（把宿主策略伪装成观察）、⊘ 以系统栏隐藏代替窗口态（瞬时 inset，可被下滑唤出）。
2. **初值（无竞态）**：`Session::start(options, size, fullscreen: Option<bool>, factory)` 在 worker 线程 spawn **前**写入 `Mailbox.fullscreen`；Android 侧 `Native.start` 增 `boolean fullscreen` 实参，`Java_..._Native_start` 转 `Some(fullscreen != 0)`。首 tick 即可发布，`var` 查询不依赖 `command` 到达时序。
3. **变更路径**：`onMultiWindowModeChanged(boolean, Configuration)` 重算并 `command(object("op","fullscreen","fullscreen", !isInMultiWindowMode()))`；`crysirror_command` 增 `"fullscreen"` 分支 → `Session::set_fullscreen(bool)` → `Mailbox.fullscreen`；非布尔负载具名失败，不回落到 `false`。模板 `configChanges` 未列 `screenLayout`/`smallestScreenSize`，进入分屏可能重建 Activity——重建后走 `Native.start` 初值路径（读到 `false`），不依赖回调必达。
4. **发布点**：`embedded::run` 每轮把 `Mailbox` 投影为 `WindowObservation { focused, minimized, fullscreen }`（`fn window_observation(&self, surface_attached: bool)`），写 `SharedHost::{window_focused,window_minimized,window_fullscreen}`。C API（`crysirror_start`）/Apple 宿主不传初值即保持 `None`——引擎继续具名失败，⊘ 伪造 windowed 值。
5. **测试形态（CI 无设备）**：`crates/crysirror-desktop` 的 `#[cfg(test)] mod window_observation_tests` 三例——值投影与发布赋值同测（发布赋值以 `include_str!("embedded.rs")` 静态断言，CI 无 GPU 可跑）、未发布不读成 windowed、重复投影稳定；pc2and `tests/test_crysirror_host_fullscreen.py` 静态契约（Java 调用点/回调/`Native.java` 签名/无硬编码 `true`）。JNI 符号的真实绑定只能在真机交付重测成立（CI 不能加载 `libcrysirror_mobile.so`）——该限制显式登记，不以编译通过冒充行为。
6. **受影响面与合入线**：平台 host 面——`crates/crysirror-desktop/src/app/embedded.rs`、`crates/crysirror-mobile/{src/lib.rs,src/android.rs}`、pc2and 模板与 `tests/`。**07 的引擎 PR（#34）面零改动**：适配器侧无缺口，混入即把平台面塞进上游适配器面。平台线为集成树（`/tmp/wt-integration`，分支 `fork-main-integration`，Ω 单写）；交付构建按 `CRYSIRROR_SOURCE`=集成树 + 模板（`tests/test_delivery_path.py` 头注），构建前模板与 `Options` 的字段面须先对齐（当前 main 检出 WIP 的 `asset_apk`/`cache_dir` 未入集成树）。
7. **执行前提（2026-12-06 实测）**：workspace `rust-version = "1.95"`（`Cargo.toml:118`）；本机若 `PATH` 先命中 Homebrew `rustc 1.94.0`，`cargo test` 以「rustc 1.94.0 is not supported」整体失败——执行叶前须让 rustup（`~/.cargo/bin`，stable 1.100.1 / 1.95.0）先于 `/opt/homebrew/bin`。设计门实跑叶命令为红（exit 1）：环境判据与「测试尚未实现」双重原因，符合 `- [ ]` 状态。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 每卷 XOR pad 来源 | **SHA-1(索引) 派生**；已知明文恢复降为交叉验证（合成 fixture 与真实卷各一组） | GARbro `ArcPFS.cs` 第 96–104 行给出规则；真实四卷 4/4 与探针已知明文恢复值逐字节相等（✅ 2026-12-05）；对无 PNG/Ogg 条目的卷同样成立 | 仅已知明文恢复——依赖卷内恰有自识别条目，无则失败；硬编码四卷 pad 常量——把一份样本的密钥固化为伪不变量，换卷即坏（⊘） |
| `.asb` 二进制 token 的处置 | 按 VNTranslationTools `ArtemisAsbScript.cs` 读取规则解析为标签流，进入与 `.iet` 同一 tag 分派；exe 静态逆向作旁证 | 真实 3/3 文件完整解析至末字节（✅）；`system/script.asb` 承载 `e:tag{"jump", file="system/script.asb", label="main"}` 的主流程，跳过即断链 | 当不透明资源跳过（⊘ 启动链断）；先逆向 exe 再实现（次序颠倒：前人规则 + 字节实证已足以落地，逆向留作 07.5 旁证） |
| 绑定面「使用面 vs 全集」 | 使用面逐条 Handled/Open；全集在 `artemis.md` 显式标「未知分母」 | luabind 运行期注册 + `macroadd`/`macrodel` 使全集不可静态闭合；使用面是可静态闭合的最大集合；已知集 = 使用面 ∪ 44 名静态表，其外返回 nil 并计数 | 只做样本触达子集且不标注（✗R29）；等待全集闭合（永不收敛，域永久 blocked） |
| `tags.*` 112 名的归属 | 游戏框架 Lua 原样运行于共享 Lua，适配器只提供 tag 分派点 | `tags.*` 由 `system/extend/script.lua` 等游戏脚本定义，属游戏数据；adopt 边界下 VM 语义留适配器，脚本执行归共享 Lua | Rust 重写 112 个处理器（第二套引擎实现，违背 agents.md「must not bring a second general-purpose engine implementation」） |
| 未知 `CLua` 方法的处置 | 两分：已知集内未实现 → 调用可见失败（含方法名）；已知集外 → 索引返回 nil 并计数入 `diagnostics` | 前者是 Open 契约，必须可见；后者是 luabind 对未注册方法的原生语义，框架可能做存在性探测 | 一律 Err（误杀 `if e.x then` 探测，把原生不存在的方法伪装成缺陷）；一律 nil（掩盖 Open） |
| GARbro 参考移植范围 | 仅 pf 版本 8 的目录布局 + `key = SHA1(index)` + 循环 XOR；保留 MIT 声明并记录 commit `b09ee4570ccb1daf6ac56710ee8934dc0b8baeb0` | 本样本为 pf8；其余版本无样本证据 | 全量移植 `ArcPFS.cs`（版本 2/6/4/5/9 分支与 `.ipt` 图片解码无样本，属想象场景）；完全不参考（重复推导已有规则） |
| VNTranslationTools 参考移植范围 | 仅 `.asb` 读取规则（`ReadFile`/`ReadItem`/`ReadString`）；MIT 声明 + commit `36fbe909d02f2e9bb187443e03e2df595f56bfec` | 其余为翻译工具的文本提取与补丁写回，非运行时；其 `.ast`/`.art` 解析器仅作 `.iet` 行语法的旁证 | 移植 `LuaParser`（私有 Lua 解析器，违背「不私译」） |
| pf8 解析位置 | 本 crate `pfs.rs` | T 禁改共享 crate；pf8 仅 Artemis 使用，第二使用方不存在 | 加入 `crysirror-resource`/`formats-arc` 共享注册表（越 T，须 ADR 0105；单使用方不抽象） |
| `.mp4` 明文例外 | 07.2 先静态检索 exe 的加密例外表；无依据则具名失败并列两种解读，报 Ω | 探针仅观察到一例明文；GARbro 一律解密；无证据不猜 | 按扩展名 `.mp4` 猜白名单（⊘）；一律解密（对该条目产出乱码） |
| 真实数据验证形态 | `examples/artemis_census.rs` 环境变量门控（未设即报错）+ 只读证明两段式，证据记 `docs/validation/artemis.md` | 游戏数据不可入仓；沿 `aoi_census.rs`/`ws2_census.rs` 先例 | 入仓 fixture（违反不分发游戏数据） |
| `docs/native-api/README.md` 索引行 | **Ω 裁决 2026-12-05 晚（实测）**：`tools/native_api_inventory.py` 在 upstream 基线即失败（`ValueError: CMVS no-effect routes disagree with the recorded x64 dispatcher`），生成器不可运行 → 无可再生出物，**手工同步索引行**不构成第二真相；工具在仓内但不在本域 T，任何修复归上游另行处置 | 手写行被再生抹除的风险随「生成器已坏」消失；若上游修复生成器，届时按新裁决回归生成 | 手写索引行（采用）；TITLES 追加（不可验证，弃）；放弃索引行（偏离 T，弃） |
| 绑定面超规模 / 优先级静态不可定 | 停在 ◉ 回报 Ω，拆「归档+脚本层 PR + VM 层后续变更」 | D6 | Ω 单方缩小契约（✗R29） |
| `var system="fullscreen"` 的宿主观察（07.14） | Android 宿主以 `!isInMultiWindowMode()` 为观察；初值随 `Native.start` 的 `boolean fullscreen` 实参写入 `Mailbox`，`onMultiWindowModeChanged` 经 `command(op=fullscreen)` 更新；C API/Apple 宿主不传即保持 `None` | 原生分支读窗口 fullscreen 标志（`host_map.rs:503-509`，`[ecx+0x5c]`），语义是「窗口占满显示」；Android 无桌面窗口态，唯一改变该事实的是多窗口（模板 `minSdk = 28`）；初值随 start 到达，`var` 查询不依赖 command 时序 | 恒 `true`（把宿主策略伪装成观察）；用系统栏隐藏代替窗口态（瞬时 inset，可下滑唤出）；先 start 后 command（首 tick 竞态）；写进 `Options`（启动请求契约，且 main 检出 WIP 的 `asset_apk` 字段已与集成树分叉） |
| 07.14 的写入面与验证 | 平台 host 线（`crates/crysirror-desktop`+`crates/crysirror-mobile`+pc2and 模板/tests），集成树 Ω 单写；Rust 验证走 `--lib -- window_observation_tests` + pc2and unittest | 引擎侧 07.11 已实现查询、头侧替身已有值，缺的只是宿主发布；改引擎即造第二真相；平台面混入引擎 PR 会污染上游适配器面 | 改 `crysirror-artemis`（无缺口可补）；只做真机重测不做 CI 锚（无设备即不可复跑，✗R31） |

## 07.15 setMagicPath 指令语义（2026-12-07）

**结论**：`e:setMagicPath{name, prefix}` 是脚本层的虚拟前缀表写入指令：把 `name→prefix` 存入进程级字符串映射，不打开文件、不改资源根；随后形如 `":name/rest"` 的路径在存在性检查与资源读取处解析为 `prefix + "/rest"`。adopt 落 `Bindings` 的 VM 作用域表（生产形态一进程一 VM，与原生单进程全局表等价），解析结果直接交给共享 `Pack`/`HostServices`，⊘ 适配器私有 I/O。

**静态取证（只读，2026-12-07）**：exe `启动程序.exe`（PE32、image base 0x400000、未加壳可读，只读映射，未执行）；一次性脚本 `/tmp/artemis_magicpath.py`（PE 映射 + capstone 5.0.7 反汇编）与 `/tmp/artemis_pfs_extract.py`（pf8 只读挂载，布局沿 `src/pfs.rs`），均不入仓。复跑：`python3 /tmp/artemis_magicpath.py > /tmp/p2a-art-magicpath-static.log`；`python3 /tmp/artemis_pfs_extract.py grep setMagicPath > /tmp/p2a-art-magicpath-calls.log`；`python3 /tmp/artemis_pfs_extract.py cat 'system\init.lua' > /tmp/artemis_init.lua`。body 反汇编清单 `/tmp/magicpath_body.txt`。

| 证据点 | 位置（RVA，除注明外） | 观察 |
|---|---|---|
| 注册对 | `push 0x5bfef0` @0x1bc0e8、`push 0x7e1774`("setMagicPath") @0x1bc0ed | body = 0x1bfef0；`exe 0x3e0374`（host_map/docs 现值）是名字串**文件偏移** → RVA 0x3e1774；名字表首 0x3e0308（文件偏移）→ RVA 0x3e1708，与 `docs/native-api/artemis.md:655` 的 `include` 行同一写法 |
| 参数形态 | body 0x1bff2c `call 0x1c5db0`、0x1bff31 `cmp eax,5`；失败 `push 0x7e1b4c; call 0x1bdff0` | 第一参数必须是 table（5=`LUA_TTABLE`；同型：`isFileExists` cmp 4=string、`setEventFilter` cmp 6=function）；错误串 Shift-JIS「setMagicPathの引数が不正です」 |
| 表读取 | body 0x1bffb2–0x1c04c0 迭代表项；0x1c6660/0x1c63d0 转 `std::string`（检查 4=string） | 取表内两个字符串：元素 1=名字、元素 2=前缀；多于/少于两元素或非字符串的确切分支 ❓（错误串兜底可证） |
| 写入对象 | 0x1c050f `mov ecx,0x8a6d80`；0x1c0519 `find` 0x12d440；0x1c056b 赋值 0x12bee0 + 0xa7f70；值空 → erase 0x12c720（0x1c054e） | 进程级 `std::map<std::string,std::string>`（VA 0x8a6d80；键串在树节点 +0x10、值串 +0x28）。键=元素 1、值=元素 2；空值删除映射（静态分支，真机未验 ❓）。函数体无文件/资源根操作 |
| 解析规则 | 0x1aac10：0x1aac43 `cmp byte ptr [ebx],0x3a`；键自 `path+1` 至 `/`(0x2f)、`\`(0x5c) 或 NUL；空键（`edi==1`）即失败；同表 `find`；0x1aad34–0x1aad3e 以映射值拼自分隔符起的 `rest`；0x2032c0 疑似条目探测（❓） | `":key/rest"` → 映射值 + 自 `/` 或 `\` 起的余部；无冒号路径原样探测；本作前缀无尾斜杠（`csv_windows.tbl`：`image/`+`bg` → `image/bg`，拼接后 `image/bg/bg18a.png`）；0x2032c0 与 0x1aac10 的完整返回极性 ❓（`isFileExists` 处以 `sete` 取反，见下） |
| 消费点 | `isFileExists` body 0x1bfe20 → 0x1bfea0 调 0x1aac10、0x1bfeb0 `sete` 取反；加载器调用点 0x147f29、0x127c64、0x1cdff0 同调（图像/音频归属未逐函数证 ❓） | 未知键在 0x1aad2c 未命中返回 1 → 取反后 `isFileExists`=false（键未知按「不存在」处理，无 Lua 错误）；本作 18 处 `e:isFileExists` 调用行含 `":bg/"..file..".ipt"`（`system/adv/image.lua:48`） |
| 游戏侧调用 | `system/init.lua:530–554` 共 17 条（注释行不计）；前缀来自 `system/csv_windows.tbl`；消费 `path=":bg/"`（`script/00_pro.ast`）与 `readImage` 默认 `":bg/"`（`system/adv/image.lua:29`）；音频 `":se/"`/`":sysse/"`/`":vo/"`（`system/media/*.lua`） | 统一形态 `{"key", prefix}`；键=资源族（bg/ev/fg/cg/sd/face/mask/cutin/thumb/sys/etc/bgm/se/sysse/vo/lvo/ogv），前缀=目录；movie 不用 magic（`init.lua:552` 注释），走 `game.path.movie` |

### ① 原生语义（行为模型）

- `setMagicPath` 只写映射：无文件打开、无资源根变更、无 I/O（body 调用面无 pack/file 函数）。
- 键、值均为任意字符串，后写覆盖先写；键比较大小写敏感（`std::map` 默认序）。
- 消费语法：`":" + name`，name 终止于 `/`、`\` 或串尾；`":/..."`（空名）不解析。解析值 = 映射值 + 自分隔符起的余部（本作映射值不带尾斜杠，故 `:bg/bg18a` → `image/bg/bg18a`）。
- 未知键：解析失败；`e:isFileExists` 对未知键返回 false（0x1aad2c 未命中 → 取反，证据在调用链内）。
- 映射是进程级可变全局（VA 0x8a6d80），非 CLua 实例字段；脚本可在任意时刻重设。
- ❓ 未证：表元素数量/类型的全部失败分支；空值删除映射的真机行为；0x2032c0 的返回极性及「存在」定义（目录条目 vs 可读条目）；原生资源打开层取原始串还是解析串（解析调用只见于存在性/加载器分支，最终解引用层未单证）。

### ② adopt 实现方案

- 状态落 `crates/crysirror-artemis/src/bindings.rs` 的 `Bindings`：新增 VM 作用域 `BTreeMap<String, String>`（生产一进程一 VM，等价原生进程全局；多 Machine 不共享，边界止于 `Bindings`）。`Host::call` 的 `"setMagicPath"` 分支：参数必须是共享 Lua 的 table 且恰含两个字符串元素（元素 1=名字、元素 2=前缀，UTF-8），全部校验通过后一次性写入，失败不留半写。
- 解析器 `Bindings::resolve_magic_path(&self, path: &str) -> Result<MagicPath>`：`Plain`（无冒号，原样）、`Resolved(String)`（映射值 + 自 `/` 或 `\` 起的余部，分隔符统一按包内 `/`）、`Unknown{key}`。`\` 同样作名字终止符；空名返回具名错误。
- 消费缝：`e:isFileExists`（`Bindings::call`，现 `bindings.rs:527`）先解析再按共享 `ScriptSource::has_script` 查包，magic 路径只按解析后的唯一候选、不再拼 `.lua` 候选；`Machine::create_layer`（`lyc` 的 `file`，`vm.rs:954`）与 `Machine::play_audio`（`splay`/`seplay`，`vm.rs:1020`）先解析，再把解析名交给 `Pack::open`。解析结果只进入共享 `Pack`（`crysirror-resource` 的 Archive/AssetReader）与 `HostServices` 的 `begin_*_resource`，⊘ `std::fs`/私有读取。
- 不改 `lyc` 的 `path=` 属性语义（本作脚本把前缀拼进 `file`；`path=` 仍具名拒绝，错误文案改为「path 属性未证；把 magic 前缀放进 file」）。`anime`（`host_map.rs:281`）与 `e:file`（`host_map.rs:615`）同样会收到 `:key/...`，只登记为后续 Open，不在本叶扩界。

### ③ 失败可见策略

- `e:setMagicPath`：非 table、元素不足/多出、元素非字符串、非 UTF-8 → `e:setMagicPath: ...` 具名错误（含元素序号/类型），不写入任何键。
- 空名字（`""`）→ 具名错误（原生解析器对 `":/..."` 直接失败）；空前缀按 0x1c054e 的 erase 分支实现为删除该键（⚠️ 静态依据，真机未验）。
- 资源 tag（`lyc`/`splay`/`seplay`）遇未知键 → 具名错误，含键名、原路径、tag 来源；⊘ 回落为裸 `":"` 文件名或当前目录。
- `e:isFileExists` 未知键/空名 → false（原生语义），不抛 Lua 错误；其余候选探测仅在无冒号路径保留。
- 解析后的包名不存在 → 沿用现有「the pack holds no ...」错误，并带解析前/后两个名字。

### ④ 与既有 Open 表的关系

- `host_map.rs:573`：`setMagicPath` 由 `Route::Open("asset-prefix directive semantics not established")` 改 `Route::Handled`；`:753` 的 `UsedName` evidence 补 `def 0x1bc0ed, body 0x1bfef0`（`exe 0x3e0374` 的文件偏移约定保留）。
- `docs/native-api/artemis.md:476/602`：状态 `Fails visibly (Open)` → `Dispatched`，证据列补 `def RVA 0x1bc0ed, body RVA 0x1bfef0`（仿 `:655` 的 `include` 行）；不新增行。
- `crates/crysirror-artemis/tests/vm.rs:1322` 的 frozen inventory：`setMagicPath` 自 `open_methods` 移入 `handled_methods`；冻结表只允许经此显式改动。
- 本域其余 Open 不动：`anime`、`lyc path=`、`e:file`，以及 boot 越过 `system/init.lua:530` 后出现的下一停点如实记录，不在本门修。

## 07.16 setEventHandler 语义（2026-12-07）

**结论**：`e:setEventHandler{...}` 是脚本层的**事件名→Lua 全局函数名**注册表写入指令：把表中已知事件键的字符串值存进脚本引擎对象的 7 个字符串槽（引擎级单实例），不检查函数是否存在、无 I/O、不立即回调；引擎在各自事件点按名字查找 Lua 全局函数并调用 `(e, 参数表)`，调用成功后清空该槽（一次性）。原生语义是**引擎生命周期回调**（帧/点击等待/存读档/debugSkip），不是窗口消息回调（帧 tick 内先处理一个队列再触发 onEnterFrame，窗口事件不在注册面内）。adopt 落 `Bindings` 的 VM 作用域槽表；本叶只接一个已存在的真实触发缝——`Machine::step` 的帧 tick → `onEnterFrame`；其余触发面（点击等待/存读档/debugSkip）的注册被接受、触发按各自叶子接线，`onInputEvent` 无原生触发点 ❓。

**静态取证（只读，2026-12-07）**：exe `启动程序.exe`（PE32、image base 0x400000、未加壳可读，只读映射，未执行）；一次性脚本 `/tmp/artemis_seteventhandler.py`（PE 映射 + capstone 5.0.7 反汇编），不入仓；真实卷只读挂载辅助 `/tmp/artemis_pfs_extract.py`（07.15 沿用的 pf8 布局）。复跑：`python3 /tmp/artemis_seteventhandler.py > /tmp/p2a-art-seteventhandler-static.log`（PE 事实、名字串、注册对、body 全清单、槽偏移访问扫描）。body 反汇编清单 `/tmp/seteventhandler_body_full.txt`；触发点/槽读取清单 `/tmp/seteventhandler_reads.txt` 与 `/tmp/seteventhandler_sites{,2,3,4,5}.txt`（`/tmp` 一次性产物，不入仓）。

| 证据点 | 位置（RVA，除注明外） | 观察 |
|---|---|---|
| 注册对 | `push 0x5c2f20` @0x1bc05c、`push 0x7e1838`("setEventHandler") @0x1bc061 | body = 0x1c2f20；`exe 0x3e0438`（host_map/docs 现值）是名字串**文件偏移** → RVA 0x3e1838（VA 0x7e1838）；同段注册链邻项 setTagFilter def 0x1bc0c5/body 0x1c1640 与 07.5b 行逐字一致，setEventFilter 0x1bc0bb/body 0x1c1680、setMagicPath 0x1bc0ed/body 0x1bfef0 亦在链中 |
| 参数形态 | body 0x1c2f5f `call 0x1c5db0`、0x1c2f64 `cmp eax,5`；失败 0x1c2f69 `push 0x7e1cfc; push 1; call 0x1bdff0` | 第一参数必须是 table（5=`LUA_TTABLE`；同型 setMagicPath/setTagFilter/setEventFilter）；错误串 Shift-JIS「setEventHandlerの引数が不正です」（VA 0x7e1cfc → RVA 0x3e1cfc）；body `ret 4` 只取第一实参 |
| 表迭代与键匹配 | 0x1c2f7c 起构造 `next` 迭代器（0x1c60e0/0x1c6280）；键转 `std::string` 0x1c63d0 检查 4=string（非字符串键跳过 0x1c30ab→0x1c37b4）；值 0x1c6660 转 `std::string`（非 string 走 0x1c6738/0x1c8650 的 luabind 转换失败路径） | 键逐个与 8 个字面量 strcmp：onEnterFrame@0x1c3177、onClickWait@0x1c3259、onClickWaitIn@0x1c3339、onClickWaitOut@0x1c3419、onSave@0x1c34d1、onLoad@0x1c3589、onInputEvent@0x1c3641、onDebugSkipOut@0x1c36f9；未匹配键 0x1c3727 静默跳过（无错误） |
| 写入对象 | 首槽 0x1c31cf `mov edi,[eax+0x20]; add edi,0x3970`；其余 0x1c32b2/0x1c3392/0x1c3471/0x1c3529/0x1c35e1/0x1c3699/0x1c3751 | 值存于 `[CLua+0x20]` 指向的脚本引擎对象（std::string，size 在 +0x10）：+0x3970 onEnterFrame、+0x3988 onClickWait **与** onClickWaitIn（同名同槽）、+0x39a0 onClickWaitOut、+0x39b8 onSave、+0x39d0 onLoad、+0x39e8 onInputEvent、+0x3a00 onDebugSkipOut；`CLua+0x20` 为引擎指针的同型证据：getScriptStatus body 0x1c1727 读 `[+0x20]+0xb60`；构造路径 0x14924c–0x149294 七槽初始化（0xa7a80）、销毁路径 0x14d4e9 逆序释放 |
| 触发：帧回调 | 0x14f68c–0x14f6ea（帧 tick 函数内，先处理一个队列 0x14f650） | 槽非空 → 0x146940 按名调用全局函数（空参数表）→ 记 `[Lua] onEnterFrame %s: %s`（0x7d8b0c）→ 清空槽（`[esi+0x10]=0`，0x14f6d8）；调用失败（0x14f6ac `je`）跳过记录与清空 |
| 触发：点击等待 | onClickWaitIn：0x15c3eb（点击等待进入例程 0x15c320 内）与 0x1559b9（帧状态机进入）；onClickWaitOut：0x155927/0x15593a（帧状态机离开旧状态 1） | 状态字段 `[engine+0xb60]`（1=点击等待，写于 0x15c3ba）；日志 `[Lua] onClickWaitIn %s: %s`（0x7de1c8）/`[Lua] onClickWaitOut %s: %s`（0x7de1ac）；成功后清槽；`onClickWait` 注册的槽与 `onClickWaitIn` 同（触发时记 In 名） |
| 触发：存档/读档 | onSave 0x1cd42a（存档例程）；onLoad 0x1ce3d9（读档例程） | 参数表带 `file` 键（"file" 串 0x7d8a68，0x182730 插入 map，0x1cd4e7/0x1ce496 调 0x1bc7a0；0x1bcf37–0x1bd0d4 把 map 逐项转 Lua table）；日志 `[Lua] onSave %s: %s`（0x7e21dc）/`[Lua] onLoad %s: %s`（0x7e21f0）；成功后清槽 |
| 触发：debugSkip / 输入 | onDebugSkipOut 0x150f96–0x150fe2（debugSkip 停止路径）；onInputEvent 无触发点 | onDebugSkipOut：0x146940（空参数表）→ 日志 `[Lua] luaOnDebugSkipOut %s: %s`（0x7d8b40）→ 成功后清槽；`onInputEvent` 全 .text 仅见注册、属性 id 0x54 序列化登记（0x1cf099）与析构读，无 size 读/调用点 → 本作未证触发 ❓ |
| 调用与一次性 | 0x146940（建空 map → 0x1bc7a0）；0x1bc7a0 缺失函数错误串 0x1bc9a6「指定されたfunctionが見つかりません」（VA 0x7e19a4） | 触发按名字查全局函数并调用（e + 参数表）；函数缺失记错误并返回假 → 调用点跳过记录与清槽（注册保留、下次重试）；调用成功才清槽 = 一次性语义 |
| 槽的分组序列化（❓） | 0x1cf02b–0x1cf0b7 七槽逐项登记（push 0x22/0x26/0x32/0x45/0x46/0x54/0x50 后 add 槽偏移） | 七槽被当作带属性 id 的可序列化字段遍历；其为存档/快照/反射三者中的哪一种未证 ❓ |
| 游戏侧调用 | `system/init.lua:219` 全脚本唯一注册点 | 一张 6 键表：onSave/onLoad/onClickWaitIn/onClickWaitOut/onDebugSkipOut/onEnterFrame，值均为 Lua 全局函数名；目标函数在 `system/adv/vsync.lua`（vsync/keyClickStart/keyClickEnd）与 `system/adv/fileio.lua`（store/restore，读参数表 `p.file`）、`system/adv/system.lua`（exskip_end）定义；仅注册一次，不重注册（与一次性清槽并存 ⇒ 各事件至多回调一次，框架侧以 `e:enqueueTag` 等继续驱动） |

### ① 原生语义（行为模型）

- 注册面：唯一参数必须是 table；8 个键字面量大小写敏感、逐字 strcmp；未知键与非字符串键静默忽略；值必须是字符串（Lua 全局函数名），非字符串值经 luabind 转换失败报 Lua 错误；空串等于清槽（槽 size=0）。
- 槽布局：7 个槽（引擎对象 `+0x3970`…`+0x3a00`），`onClickWait` 与 `onClickWaitIn` 同槽；注册是引擎级单实例，跨脚本可见；同表两键并存时的覆盖序取决于 Lua table 迭代序（原生未定域）。
- 注册不校验函数存在；触发时才按名查找（0x146940/0x1bc7a0），缺失函数为原生可见错误且**不清槽**（下次重试）。
- 一次性：成功调用后槽被清空，事件至多回调一次；脚本要持续接收必须重注册（本作不重注册，框架以其它路径继续驱动）。
- 触发语义：onEnterFrame 每帧一次（帧 tick 内、先处理一个队列后）；onClickWaitIn 在点击等待开始时（状态字段 `+0xb60` 进入 1）；onClickWaitOut 在离开旧状态 1 时；onSave/onLoad 在存读档例程，参数表 `{file=…}`；onDebugSkipOut 在 debugSkip 停止后；onInputEvent 未见触发点。
- ❓ 未证：`onInputEvent` 的触发者；空参数表是否以「第二实参」传入 Lua（0x146940 构造空 map，Lua 侧两种形态无差）；触发调用中 Lua 函数自身报错时的槽处置；槽值非 UTF-8/二进制串时的按名查找行为；`onClickWait` 与 `onClickWaitIn` 同表并存的覆盖序（原生 table 迭代序）；0x1cf02b 的属性 id 序列化归属。

### ② adopt 实现方案

- 状态落 `crates/crysirror-artemis/src/bindings.rs` 的 `Bindings`：新增 VM 作用域 `event_handlers: BTreeMap<EventSlot, String>`，`pub enum EventSlot { EnterFrame, ClickWaitIn, ClickWaitOut, Save, Load, InputEvent, DebugSkipOut }`（7 槽；`onClickWait` 注册归一到 `ClickWaitIn`）。API：`set_event_handler(slot, name)`（空串删除）、`event_handler(slot) -> Option<&str>`、`take_event_handler(slot) -> Option<String>`（一次性取走）。生产一进程一 VM，与原生引擎级单实例等价；多 Machine 不共享，边界止于 `Bindings`。
- `Host::call` 的 `"setEventHandler"` 分支：第一参数必须是共享 Lua 的 table；按原生 8 个字面量固定顺序用 `Table::get_str` 读已知键（未知键天然不读 = 原生 next 迭代的静默跳过；`__index` 元表不参与，原生 next 同样不查）；`Nil` 跳过、`Str` 收集、其它类型具名错误；**先全部收集再一次性写入**（失败不留半写；⚠️ 原生在转换失败时保留迭代序中已写键，属错误路径差异，原生顺序本就不定）。UTF-8 之外的槽值具名错误（按名查找需要 `&str`）。
- 触发缝（本叶只接真实输入面）：`Machine::step` 在 `bindings.advance(...)` 之后、驱动标签流之前调 `fire_event(EventSlot::EnterFrame)`——槽非空则 `lua.global(name)` 必须为函数（否则具名错误，含槽名/函数名），调 `lua.call(fn, [e, 空参数表])`，成功后 `take_event_handler` 清槽。这是本架构唯一已存在的「帧 tick」缝（step = 引擎 tick），⊘ 伪造事件、⊘ 空回调。
- 其余触发面只登记不接线（各自叶接线时复用同一 `fire_event`）：onClickWait*/ClickWait 的等价物是本架构 `wait` tag → `VmYield::WaitForInput`，但原生「点击等待状态 1」与 `wait`（含时间等待）的等价性未证，本叶不猜；onSave/onLoad 等 `save`/`load` tag 的 Unsupported 收口（SATD）后接线，参数表 `{file}` 语义已由上表固化；onDebugSkipOut 等 `e:debugSkip` 的 Open 收口；onInputEvent 无原生触发点，只存不发。
- 事件调用走共享 `crysirror-lua` 的 `global`/`call`（与 `[calllua]` 同一条路），不新增 `HostServices` 或共享 crate API；⊘ 适配器私有 I/O。

### ③ 失败可见策略

- `e:setEventHandler`：缺参/非 table → `e:setEventHandler: ...` 具名错误（原生错误串意译 + 实际类型）；已知键非字符串值 → 具名错误含键名与类型，不写入任何槽；未知键/非字符串键按原生静默忽略（不是 Open 契约面）。
- 触发时函数缺失或非函数 → 具名错误含槽名与函数名；⚠️ 与原生差异：原生记错误继续、保留注册，适配器无引擎日志汇，按 fail-visible 契约停（偏离记录在案，恢复手段 = 修正脚本或重注册）。
- 未接线的触发面（ClickWait/Save/Load/DebugSkip/InputEvent）不会被伪触发；注册照样成功（原生注册本就不校验函数），各面以具名单登记在 SATD 与 design 表内，⊘ 静默假装已回调。
- 一次性清槽只在调用成功后发生；失败停步时槽保持原值（与原生「缺失不清槽」同向）。

### ④ 与既有 Open 表 / 文档 / inventory 的同步点

- `host_map.rs:585`：`setEventHandler` 由 `Route::Open("event handler model not established")` 改 `Route::Control`；`:751` 的 `UsedName` evidence 补 `def 0x1bc061, body 0x1c2f20`（`exe 0x3e0438` 的文件偏移约定保留，RVA 0x3e1838）。
- `docs/native-api/artemis.md:488`（CLua 表）：`Fails visibly (Open)` → `Dispatched`，证据列补 `def 0x1bc061, body 0x1c2f20`；`:609`（used 表）：`Open: event handler model` → `Dispatched: 8 键→7 槽注册，onEnterFrame 帧缝`；`Recovered CLua method semantics` 节（:645 起）新增一行：8 键字面量/7 槽偏移/同名同槽/一次性/触发点表。
- `crates/crysirror-artemis/tests/vm.rs:1405` 的 frozen inventory：`setEventHandler` 自 `open_methods` 移入 `handled_methods`；冻结表只允许经此显式改动。
- `crates/crysirror-artemis/SATD.md` 的 `SATD-artemis-event-callbacks`：范围改写为 40 个 `seton*`/`delon*` 对与五个未接线触发面（ClickWait/Save/Load/DebugSkip/InputEvent）；setEventHandler 注册面收口。
- 本域其余 Open 不动：`setEventFilter`/`setLogFilter`/`setScriptStatus` 族、`e:isDown` 族、`e:debugSkip`、`save`/`load` 等；boot 越过 `system/init.lua:219` 后出现的下一停点如实记录（预期为 vsync 内 `e:isDown` 的 Open，⚠️ 未断言，以实测为准）。行为节回填 `docs/validation/artemis.md`。

## 三锚（冻结）

- Ω 口径（2026-12-05，r2 处置）：本域 Rust 验证一律 `cargo test -p crysirror-artemis --release --test <集成测试文件>`（集成测试 target 名；target 不存在时 cargo 直接报错，区别于过滤名空转绿），并核对 `test result: ok. N passed`（N≥1）与逐名 `^test <NAME> \.\.\. ok`；流程性 MUST 为显式不可测裁决，执行靠派发白名单与 Ω 复验。**07.14 口径扩展（2026-12-06 设计门）**：该叶改平台宿主而非适配器，Rust 验证为 `cargo test -p crysirror-desktop --release --lib -- window_observation_tests`（`--lib` 点名单元测试 target，同名过滤不空转）+ `python3 -m unittest tests.test_crysirror_host_fullscreen`；JNI 符号的真实绑定由真机交付重测单独证明，不以 CI 绿冒充。
- α⁺（正锚）：`test_pfs_synthetic_volume_derives_pad_from_sha1_index`、`test_pfs_later_volume_overrides_earlier_name`、`test_script_lua_sources_compile_on_shared_lua51`、`test_script_parses_iet_labels_tags_and_lua_blocks`、`test_script_parses_asb_commands_and_labels`、`test_bindings_registers_clua_used_surface_on_shared_lua`、`test_bindings_census_reports_used_surface`、`test_machine_reaches_first_wait_from_synthetic_boot`、`test_vm_inventory_covers_used_surface_with_open_rows`、`test_vm_handled_tags_dispatch_to_host_services`、`test_register_adds_artemis_factory_to_registry`、`test_readme_records_adopt_mode_and_profile`、`test_validation_doc_separates_evidence_classes`、`fullscreen_observation_reaches_host_services`（07.14 宿主面） —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`test_pfs_corrupt_directory_fails_with_entry_name`、`test_pfs_header_mismatch_fails_visibly`、`test_script_rejects_lua51_foreign_syntax`、`test_script_unknown_container_fails_with_name`、`test_bindings_unimplemented_known_clua_method_fails_visibly`、`test_bindings_unlisted_tag_fails_visibly`、`test_vm_unhandled_clua_call_fails_visibly`、`test_vm_unknown_tag_fails_with_source_location`、`test_vm_open_contract_fails_visibly`、`test_invalid_config_is_rejected`、`fullscreen_observation_absent_never_reads_as_windowed`（07.14 宿主面：未发布不得读成 windowed） —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- 恢复锚（⚙closure `recovery_anchor` 同名；重开/重建/重复调用的一致性）：`test_pfs_reopen_yields_identical_directory`、`test_script_reload_is_deterministic`、`test_bindings_rebuild_registers_identical_surface`、`test_vm_reboot_reaches_same_first_wait`、`test_vm_inventory_rebuild_is_repeatable`、`test_factory_create_is_repeatable`、`window_observation_repeat_is_stable`（07.14 宿主面） —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：真实游戏目录经 `examples/artemis_census.rs` 只读挂载四卷并执行 `Machine::boot` 到首个 `[wt]`（目录取自环境变量 `ARTEMIS_CENSUS_GAME`，未设即具名报错；`key=value` 行输出汇总；下列命令为本机取值，他机自设）；本域 PR 自含宿主注册；适配器内无第二套 Lua 解释器；共享 crate 零改动（含 `crysirror-lua`）—— 验证：cd /tmp/crysirror-pfs && touch /tmp/p2a-art-ro.stamp && find "$HOME/Downloads/七人/解压/夜這いする七人の孕女 The Motion" | LC_ALL=C sort > /tmp/p2a-art-ro.before && ARTEMIS_CENSUS_GAME="$HOME/Downloads/七人/解压/夜這いする七人の孕女 The Motion" cargo run --release -p crysirror-artemis --example artemis_census 2>&1 | tee /tmp/p2a-art-census.log | tail -1; grep -q 'volumes=4' /tmp/p2a-art-census.log && grep -q 'unique_names=13003' /tmp/p2a-art-census.log && grep -q 'overridden=292' /tmp/p2a-art-census.log && grep -q 'pads_sha1_verified=4' /tmp/p2a-art-census.log && grep -q 'asb_parsed=3' /tmp/p2a-art-census.log && grep -q '^boot_first_wait=' /tmp/p2a-art-census.log && find "$HOME/Downloads/七人/解压/夜這いする七人の孕女 The Motion" | LC_ALL=C sort > /tmp/p2a-art-ro.after && cmp -s /tmp/p2a-art-ro.before /tmp/p2a-art-ro.after && test -z "$(find "$HOME/Downloads/七人/解压/夜這いする七人の孕女 The Motion" -type f -newer /tmp/p2a-art-ro.stamp)" && grep -n "crysirror_artemis::adapter::register" crates/crysirror-launch/src/core.rs && grep -q '^crysirror-lua' crates/crysirror-artemis/Cargo.toml && ! grep -nE '^(mlua|rlua|hlua|piccolo|lua|lua53|lua51|tealr)\s*=' crates/crysirror-artemis/Cargo.toml && git -C /tmp/crysirror-pfs rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-pfs diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)" && test "$(git -C /tmp/crysirror-pfs log --oneline upstream/main..HEAD -- crates/crysirror-lua | wc -l | tr -d ' ')" = 1 && git -C /tmp/crysirror-pfs log --oneline upstream/main..HEAD -- crates/crysirror-lua | grep -q 'keep unknown string escapes'
- αᶜ（07.14 宿主发布面）：发布点 → 服务实现 → 引擎查询三处真实生产入口均为锚——`crates/crysirror-desktop/src/app/embedded.rs#window_focused`（嵌入宿主既有发布点，新发布行与之同处）、`crates/crysirror-runtime/src/runtime.rs#window_fullscreen`（`HostServices` 服务实现返回字段）、`crates/crysirror-artemis/src/vm.rs#window_fullscreen`（引擎 `var system="fullscreen"` 查询点）；路径依 `CLOSURE_EXTRA_ROOTS=/tmp/wt-integration`（或 `/tmp/crysirror-pfs`）解析，仓根无 `crates/`。交付面证据为 `/tmp/p2a-delivery-artemis/menu.md` 重测原文（item 4 由 Open 停点转为越过）—— 验证：07.14 叶行命令 + 真机重测回填 `docs/validation/artemis.md` 行为节
