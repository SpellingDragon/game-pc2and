# Proposal: 02-bishop-adapter（CrySirror 新增 `crysirror-bishop` 工作区 crate，以 adopt 模式承接 Bishop 引擎，供 pc2and 打包黑教室）

## 边界与依赖

- 依赖：无外部接口依赖（一级 D2）。格式参考 GARbro `ArcFormats/Bishop/{ArcBSA.cs, ArcBSC.cs, ArcPK.cs, ImageBSG.cs, ImageGSA.cs}`（morkt/GARbro，MIT；仅作格式参考移植为 Rust，保留 MIT 声明，⊘ 链接其代码）。共享能力只消费既有公面：`crysirror_core::service::AssetReader`（`len`/`read_at`）；`crysirror_resource::{ArchiveFormat, Archive, ArchiveEntry, FormatRegistry, DecodeContext}`；`crysirror_image::{ImageDecoder, ImageSurface, DecoderRegistry}`；`crysirror_lua::{Lua, Host, Dialect, loader}`；`crysirror_audio`（Ogg Vorbis）；`crysirror_video`（MPEG-1/2）；`crysirror_text`；`crysirror_runtime::{VmFactory, AdapterRegistry}`；`crysirror_core::vm::{VmAdapter, VmYield}`。
- 被依赖方：05-integration（消费 crate 名、engine id 与 `crysirror_bishop::adapter::register`、`bootstrap::probe_archive`；fork `main` 集成与两份上游 PR 时序由 05.2/05.3 承担）。`crysirror_bishop::{archive::BsaArchive, image::{decode_bsg, decode_gsa}, vm::Machine}`（一级 D2 冻结）；另供接线消费的 `crysirror_bishop::adapter::register(&mut AdapterRegistry) -> Result<()>`（engine id `bishop`）与 `crysirror_bishop::bootstrap::probe_archive(ClientId, Arc<dyn AssetReader>, &Cancellation) -> Result<Option<Probe>>`（形制同 `crysirror_willplus::bootstrap::probe_archive`）。检测签名常数 `BISHOP_SIGNATURES`（供本域的 `launch/src/detect/bishop.rs` 与 pc2and 引擎检测共同引用）：`bsxx.ini` ∧ `data/embed.bsa` ∧ `data/bsxx.dat` 头 `BSXScript 3.3`。
- 接口面：CrySirror 仓 T = `crates/crysirror-bishop/**`（`src/{lib,archive,image,script,vm,system,layout,save,bootstrap,adapter}.rs`、`tests/*.rs`、`Cargo.toml`、`LICENSE`、`README.md`、`SOURCE.json`）+ `docs/native-api/bishop.md`。模块职责：`archive` BSA/复合容器与 `.link` 别名；`image` BSG/GSA 解码与合成层拆分；`script` BSXScript 容器；`vm` 共享 Lua 之上的原生执行策略；`system` 原生 Lua 绑定名录与派发；`layout` `.layout`/`*anim_sc.txt` 到共享图层/动画服务的映射；`save` 原生存档；`bootstrap` 启动序与归档探针；`adapter` 工厂与三项注册（引擎、归档格式、图片解码器）。PR 级共享面同属本域 T（只追加自己的行）：`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/bishop.rs}`、根 `Cargo.toml` 两行与 `Cargo.lock`、`docs/native-api/README.md` 索引行、`docs/NATIVE_ADAPTERS.md` Bishop 段、`docs/validation/bishop.md`。
- 禁止事项：改另一域（`crysirror-aoi`）的 crate 与注册行；改共享 crate 公面（`crysirror-{core,runtime,text,lua,resource,image,audio}` 等；确需扩展 → 先提 ADR 0105 记录，由 Ω 裁决另派，⊘ 域内私改）；带入第二套 Lua 解释器、渲染器、窗口/事件循环或音频设备（adopt 契约）；私有实现可复用的图像/文字/合成/UI/特效/音频机制；把样本游戏触达的子集当作全量契约；执行原始 `kkmp.exe`/`Canvas.dll`/任何原厂 DLL、加载调试器或模拟器（分析授权不含执行，动态分析须另有显式授权）；改写原游戏目录；分发用户游戏数据、`bsxx.ttf`、密钥（测试一律用测试内构造的合成 fixture）；改一级文档与他域文件；自造密钥或暴力穷举保护。

**owner 授权（2026-12-05，逐字）「通过rust逆向」「模拟，逆向脱壳」**——W0 探针确认 `kkmp.exe`/`kkmp.exe.org` 为 Enigma Protector 加壳（`.data` 节头 `TAGG` 魔数、7 处 `Enigma` 字串、节名清零全 RWX、入口 `0x940d00` 藏于 `.data` 尾），原生 Lua 绑定表静态不可得（D6 触发）。owner 显式授权以**软件仿真**方式运行保护器 stub 以脱壳（CrySirror `ENGINE_ONBOARDING.md`：Existing explicit authorization for a specific action remains valid）。边界：仿真核心不原生执行任何游戏代码；脱壳产物与工具留在仓外私密目录 `~/.pc2android/analysis/bishop-unpack/`（onboarding：keep derived outputs private and ignored），⊘ 入任何仓、⊘ 分发；上游 PR 正文须如实写明证据获取方式。

边界注记（初记为「T 之外的必要触碰与缺口，待 Ω 裁决」；Ω 于 2026-12-05 裁决如下，一级 D2 已同步）：

1. 【已裁·入 T】根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 各一行、以及随之变更的 `Cargo.lock`：属本域 PR（构建闭包），与另一域（`crysirror-aoi`）为相邻行共享面，冲突由 Ω 顺序 rebase 消解。
2. 【Ω 更正·2026-12-05 晚（实测）】`docs/native-api/README.md` 索引行**手工同步**：`tools/native_api_inventory.py` 在 upstream 基线即失败（`ValueError: CMVS no-effect routes disagree with the recorded x64 dispatcher`），`--check` 不可作门禁，故各域 PR ⊘ 改该工具、⊘ 依赖再生；单一真相 = README 索引行本身，`bishop.md` 的 ABI/服务契约与显式派发表均在生成标记上方手工维护、由本域测试互核。
3. 【已裁·入 T】`docs/validation/bishop.md`（新文件，无冲突）为行为证据的规范位置（agents.md：dated behavior evidence in focused docs/validation notes）；crate README 只留契约与模式声明，⊘ 把日期化证据堆进 README。
4. 【维持】共享能力缺口（例：BSXScript 为自定义预编译字节码而 `crysirror-lua` 四种前端均不覆盖）→ 该叶 blocked，ADR 0105 登记，Ω 停在 ◉ 裁决；⊘ 域内私改共享 crate。

## 目标

1. 探针清点可行性与分母（S2、S4）：静态清点 `data/bsxx.dat`（`BSXScript 3.3`）容器结构、原生 Lua 绑定面（全局函数/类/常量）总量与 Lua 方言，产出 `docs/native-api/bishop.md` 骨架；证伪或规模超限即停回报 ◉（一级 D6：拆为「归档层 PR」+「VM 层后续变更」，⊘ 单方缩减 adopt 契约范围）。
2. BSA 归档读取（S1、S4）：`BsaArchive` 实现共享 `ArchiveFormat`/`Archive`，经 `FormatRegistry::register` 入共享资源管线；只读随机访问，索引在文件尾亦不整读 1.6 GB 文件；`.link` 别名作为原生查找策略显式保留。
3. BSG/GSA 图片解码（S1、S4）：`decode_bsg`/`decode_gsa` 产出共享 `ImageSurface`，经 `DecoderRegistry::register` 入共享解码派发；脱离 VM 可独立调用（adopt 验收：引擎资源/操作可独立于 VM 使用）。
4. Lua 脚本 VM（S4）：脚本运行于共享 `crysirror-lua`，适配器只留原生策略（启动序、挂载顺序、等待、存档、编码）。
5. syscall 全量契约（S4）：每个原生 API 进入正常派发前须实现其完整原生契约（参数形态、返回、等待、失败分支）；未覆盖者具名可见失败并在清单中标 `Open`，⊘ 静默成功、⊘ `Partial` 上线。
6. 能力映射与 README（S4、S6）：图像、文字、合成、UI、特效、音频、影像全部走共享服务；README 记录 adopt 模式、ABI profile、挂载、可写命名空间、编码策略、平台矩阵与剩余缺口；改动形态为可独立上上游的 PR（base `upstream/main`）。

## 现状事实（⊢ 2026-12-05 只读实测；样本 `~/Downloads/黑教室/解压/黒の教室/`）

- 游戏根：`Startup.exe`、`boot.exe`、`kkmp.exe`（+`kkmp.exe.org`）、`setup.exe`、`bsxx.ini`、`EnvMonitor.dll`、`Mai@KF.dll`、`data/`；另有 `Startup.ini`、`setup.ini`、`setup.xml`、`startup.bmp`、`manual/`。
- `data/`：15 个 `.bsa`（Graphics、GraphicsBU、GraphicsEV1–3、Voice01–05、VoiceETC、bgm、define、embed、sesys），最大 `GraphicsEV1.bsa` 1,611,372,367 B；`Canvas.dll`、`COPYING_lua`、`COPYING_oggvorbis`；另有 `bsxx.cfg`、`bsxx.dat`（4,573,162 B）、`bsxx.ttf`、`jpeg.dll`、`ogg.dll`、`vorbis.dll`、`movie/{op.mpg,staffroll.mpg}`、`save/common.dat`。
- `.bsa` 头明文 `BSArc`；15 个全为 version 3，索引为 V2 形制（12 字节项：名偏移 i32、位移 u32、长度 u32），索引置于文件尾（`GraphicsEV1.bsa` 索引位移 1,611,324,307，文件长 1,611,372,367）；条目名首字符 `>` 进目录、`<` 退目录，索引 `count` 含目录标记项（`Graphics.bsa` count 869、文件 785）。
- 内容普查（按扩展名）：`.bsg` 5,320（Graphics*.bsa）、`.ogg` 13,714（Voice*/bgm/sesys）、`.link` 572（纯文本别名，如 `system/strip/co/01/link/co010012.link` 内容 `co010011`）、`define.bsa` 内 `.txt` 34 + 无扩展名布局 2 + `.layout` 1、`embed.bsa` 仅 `boot.lua` 一件（1,237 B）；未见 `.gsa`；`define.bsa` 内多条目名共指同一位移（如 `ev01_008/009/011_3anim_sc.txt` 同为位移 26,204）。
- BSG 普查（5,320 件）：`BSS-Graphics` 独立 2,122、`BSS-Composition` 复合 3,198；色彩×压缩 (1,2)=103、(0,2)=910、(0,1)=1,098、(1,1)=2,382、(2,1)=810、(0,0)=1、(2,0)=15、(2,2)=1，唯 (1,0) 未现；主流尺寸 1024×768（3,647 件）。
- `boot.lua` 为 UTF-8 明文 Lua 源码（首行 `math.randomseed( os.time() );`；调用 `LoadExScript`、`OutputData`、`InputData`）。`bsxx.dat` 头 `BSXScript 3.3\0`；全文件无 Lua 5.1/5.3/LuaJIT 字节码签名（`\x1bLua\x51`/`\x53`、`\x1bLJ` 均为 0）、无 `function`/`local` 明文、CP932「の」20 次、UTF-8「の」0 次 → 内容非明文脚本，容器编码未知。
- 编码因资源而异（字节级验证）：`bsxx.ini` UTF-16LE（含 `INGK2DL@BISHOP`、`淫獄の放課後2　DL版`）；`bsxx.cfg` 与 `map/date/対応表.txt` 为 CP932；`boot.lua` 与 `*.layout` 为 UTF-8。
- 二进制（静态 PE 头）：`data/Canvas.dll` PE32 x86、397,312 B、2014-01-08、节名正常、匯入 `d3d9.dll`、无 `lua` 字串；`kkmp.exe` PE32 x86、9,737,216 B、时间戳 2026-01-22、节名全空且节属性 `0xE0000040`（可写可执行）——疑加壳（❓ 未证实）。`kkmp.exe` SHA-256 `03abd735f4d2e844…` 与 `kkmp.exe.org` `107bfb99454cdcdc…` 自第 7,431,870 字节起不同；`data/bsxx.dat` SHA-256 `2693ce5050e619f9…`；`data/Canvas.dll` `78617a55b79c426d…`；`data/embed.bsa` `e1c81fb825d51ccf…`。
- GARbro 格式事实（源码原文）：BSA 头 `BSAr` + `c`（偏移 4）、version i16 @8（1–3）、count i16 @0xA、索引位移 u32 @0xC，V1 索引项 0x28（名 0x20 定长）；BSG 头 `BSS-Graphics\0`，色模字节 @+0x30（0 BGRA32、1 BGR32、2 Indexed8 带调色板）、压缩字节 @+0x31（0 raw、1 RLE、2 LZ），压缩按通道平面交织、行序自底向上；`BSS-Composition\0` 第 0x11 字节为层数、层自 0x20 起；GSA 头 `8C 8E 50 4D`、元数据 @0xC0、像素 @0xD8 起 LSB 位流、分部扩展名 `g01`–`g12`、`gs1`–`gs9`；PK 头 `8C 8E 50 4B`。
- 前人成果：GARbro 五文件覆盖归档与图片（MIT）；VNTranslationTools `Scripts/` 无 Bishop → 脚本层（BSXScript 容器、Lua 绑定、操作码）无前人。操作码/syscall 总量未知（02.1 清点对象）。
- CrySirror 共享面在场：`FormatRegistry::register`、`DecoderRegistry::register`（拒重复扩展名）、`ImageDecoder::decode -> ImageSurface`；`crysirror-lua` 前端 `compile`/`chunk`/`lua51`/`luajit` 与 `Dialect{Lua51, LuaJit, Lua53}`；`crysirror-audio` symphonia `ogg`+`vorbis`；`crysirror-video` MPEG-1/2。先例：`crysirror-willplus`（AdvHD.exe 亦加壳 → 以脚本调用点推得绑定名录，未实现者具名失败）。

## 非目标

- 黑教室文本的翻译（文本位置与可翻译性取决于 02.1 对 BSXScript 容器的解码结论；不在本域 T 内）。
- Integrated 模式；既有适配器语义改动；`.mpg` 影片的新解码器（走共享 `crysirror-video`）。
- Windows 真机验证；`Mai@KF.dll`/`EnvMonitor.dll` 的行为复刻（启动器外围，非引擎运行时）。
