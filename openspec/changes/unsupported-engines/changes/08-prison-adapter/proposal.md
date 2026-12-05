# Proposal: 08-prison-adapter（CrySirror 新增 `crysirror-prison` 逻辑移植适配器：Prison 原生经营 SLG 的 `.tad` 图片、数据表、存档与游戏逻辑复刻）

## 边界与依赖

- 依赖：D2 冻结的接口常数（crate 名 `crysirror-prison`、engine id `prison`——Ω 裁定 2026-12-05，用户称 NekoPack 记为别名）；唯一 ABI profile `prison-i386-2026-06`（绑定 `game.exe` SHA-256 `9c5f86d6…4bd5da67`）。CrySirror 仓既有共享能力，只消费、零改动：`crysirror_core::vm::{VmAdapter, VmYield}`、`crysirror_core::service::HostServices`（`submit`/`Command`、`layout`/`TextRun`、`font_library`、音频族、`storage`/`write_atomic`、`open_asset`）、`crysirror_runtime::{AdapterRegistry, VmFactory}`、`crysirror_image::{decode_standard, ImageSurface}`、`crysirror_audio::decoder`、`crysirror_launch::detect::{Plan, SourcePath}` 形态。实现依赖：无前人（GARbro 无 `.tad` 解码器、无 Prison 逻辑参考）；RVA/规模分母来自 08.1 探针 `docs/native-api/prison.md`。
- 被依赖方：05-integration（消费 crate 名、`crysirror_prison::adapter::register` 与布局判据；pc2and 侧签名 `('Prison/cabi', has('system/system.dat') ∧ has_any('pic/*.tad'))` 由 05.1 接线，夹具 `('prison', …, ('system/system.dat', 'pic/black.tad'))` 已在 `tests/test_engine_onboarding.py`）。
- 接口面：`crysirror_prison::{image::decode_tad, text::{scan_pool, verify_pool_identity, TextTable}, data::SystemTable, save::{SaveBlob, Snapshot}, audio::open_wav, render, input, rules, story, vm::Machine, adapter::{register, Config}}`；launch 侧 `crysirror-launch/src/detect/prison.rs::detect(dir, &names, &name)`。**与一级 D2 08 行的两处偏差，以本域为准（提请 Ω 级联）**：(a) D2 接口面列仍书 `detect::nekopack::detect`，系 Ω 裁定名 `prison` 之前的旧文，本域落地名为 `detect::prison::detect`；(b) 08.1 探针文把可写命名空间记作 `HostServices::storage`/`write_atomic`（`crysirror-core::service`），仓内无此 crate（2026-12-05 核对 ⊢：`ls crates | grep castorage` 为空），真载体为 `crysirror-core::service::HostServices::storage(ClientId) -> Arc<dyn ClientStorage>` 与 `write_atomic`，本域文档与实现一律用真名，探针文该格待 Ω 回收时勘误。
- 禁止事项：不改他域（02/03/06/07）crate 与注册行；不改共享 crate（`crysirror-{core,runtime,text,resource,image,audio,scene,wgpu,shaders,io,host}`）的 API 与实现，确需扩展先提 ADR 0105 交 Ω 裁决；不执行原始 `game.exe`（静态检查为默认）；⊘ 把原生二进制、反汇编大段拷入仓——证据一律以 RVA + 短摘录表达；⊘ 游戏文本（exe 内嵌字符串池、`.trstr` 汉化段）以任何派生形态入仓——fixture 一律合成文本；不分发任何游戏数据、字体；不缩小契约到样本游戏触达的子集（✗R29）；不回退 Integrated 模式；不做翻译；不改 game-pc2and 仓。

## 现状事实（2026-12-05 实测 ⊢，只读静态检查；✅ 实测确认 / ⚠️ 提及未确认 / ❓ 推断）

- ✅ **身份 = Prison，非 NekoPack**（08.1 探针，Ω 复验 ⊢）：`game.exe` 926,720 B，SHA-256 `9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67`；PDB `C:\Users\86187\Desktop\Prison\Release\Prison.pdb`（GUID `b4e8672d…cbe1b8`，age 721）；UTF-16 `Prison` 字面量；GARbro NekoPack 的 `NEKO` 签名、`script/*.nut`、`image/` 根、Squirrel 字串全部缺席。无归档容器，895 个散装文件（210 `.tad`、674 `.wav`、2 `.hlsl`、4 `.ini`、3 `.txt`）。「NekoPack」之名来自 `.tad` + `Shaders/*.hlsl` 布局的误推定，仅作别名保留。
- ✅ **形态 = 逻辑移植**：无脚本、无字节码载体，`.text` 303,763 B / 907 个启发式入口，全部游戏行为是原生 i386 代码加 exe 内嵌字面量；**没有操作码、syscall 号或分派表可枚举**。模块表（实测字节，入口为启发式）：CRT 81 函数/26,456 B；窗口与消息泵 11/3,087 B（WndProc `0x448a0`、`PeekMessageW` `0x44fd0`、自投 `WM_TIMER` `0x4508b`）；D3D11 设备 5/1,364 B（`0x58c0`）；HLSL 编译 3/718 B（`0x5b40`，`vs_5_0`/`ps_5_0`，`Shaders\{Vertex,Pixel}Shader.hlsl`）；D2D/DWrite 4/2,345 B（`SimHei` 字体创建 `0x45f4`/`0x1ed90`/`0x3d1a0`）；`.tad` 容器 8/1,025 B（`0x6240`–`0x64c0`，209 条 `pic\*.tad` 路径字面量）；音频 3/564 B（`xaudio2_9.dll` 运行期加载 `0x6db0`，RIFF/`WAVE` 解析 `0x6e60`）；文件 IO 与存档 20/14,299 B（`system\system.dat` `0x50954`、`system\save.dat` `0x50944`）；输入 4/2,082 B（`GetAsyncKeyState` 16 处，`0x448a0`/`0x25b20`）；**游戏逻辑余量 876 函数 / 294,086 B（96.8%）**——平台闭包仅 31 函数 / 9,101 B，没有可抽取的小引擎核。
- ✅ 原生栈：D3D11 + `D3DCompileFromFile`（2 个 `.hlsl`：顶点着色器为 2D 直通，`matFinal` 未用、热度着色结果被 `output.color = input.color` 覆盖；像素着色器为 `color * Texture.Sample`）、D2D/DWrite（`SimHei`、`Regular`）、XAudio2（动态加载，**不在导入表**，仅看导入表会漏掉整个音频子系统）。
- ✅ 文本：`.rdata` + `.trstr` 共 3,642 段 NUL 结尾 UTF-16LE、51,997 字（假名 226 段 / 1,621 字；零控制码、零内嵌换行；`%s` 21 段、`%d` 11 段；`「` 82）；3,422 段经 `.data`/`.rdata` 指针槽寻址。`.trstr` 为汉化组注入的 97 段（1,396 字）。UI 格式串 `DAY   %d`、`Pt  x%d    ->   %d`、` %d%%`、`%d/3`、`%d.%dK`、`DATA  %d  -AUTOSAVE-`。
- ✅ `system/system.dat` = 1,044 B = 261 × 小端 u32，值域 {0,1}，槽 0–4 为 0、5–260 为 1；exe 内 18 槽被静态按名引用（`[0xc4ceaa0 + 4k]`），另以偏移 `0xB0` 起、20 槽步长的结构视图访问。`save.dat` = 65,016 B（`0xFDF8`）无头、无版本、无记录标签的结构体整体转储（基址 `0xc4beca8`，`fread` `0x40f56`、`fwrite` `0x30ae6`/`0x310b1`）——**文件自身不携带任何字段语义**。日 60（`0x3C`）上限自动存档（Ω 更正 2026-12-05：计划期「60 秒」系误读——`0x3C` 驱动日计数/周标记/日 36 门，全文无秒级计时器；冻结测试名 `..._at_60s` 仅作锚名保留）（`cmp [0xc4bc320], 0x3C` @ `0x27cfb`）；160 字节步长的患者/角色记录（`0x27ce8`，冷却 `[esi-0x2C]`）。
- ✅ `.tad` 契约（规划期复核，210/210 同形）：ASCII 文本头 `<Num> q<size_1> q<size_2> … q<size_Num> q` + `Num` 个标准 PNG 串联；`头长 + Σsize == 文件长` 零违例；段总数 7,727，段魔数 100% PNG；每文件 1–233 段。引擎自述同一契约：`[LoadTex2S] Header parse failed (expect ' q' after Num).`、`[SetTex2S] PNG sig mismatch.`、`[SetTex2S] idx OOR`。
- ✅ 游戏规则行为清单（探针 §4.4，S/M/L）：日程推进与 60 s 自动存档（M）、160 B 记录（L）、信赖度界面（M）、检查流程（L）、网购/经济（M）、暗网/研究品（M）、发病计数（M）、`rand` 92 处/46 体（`srand` 以 `GetTickCount` 播种 @ `0x41017`，M）、行动选择与地图导航（M）、CG 解锁视图（S）、存档槽（M）。合计 6 S 宿主行为、8 S 资源/文本行为、≈20 M、3 L，**总体 L**。
- ✅ 逻辑移植先例（CrySirror 仓内）：`crysirror-cm3d2`（「The game logic of `Assembly-CSharp.dll` is ported to Rust here」）、`crysirror-amanatsu`（「Game logic is ported from the original program」）——接入形态同为 `impl VmAdapter` + `impl VmFactory` + `pub fn register(&mut AdapterRegistry)`。上游注册先例 `883f732e`（CMVS）：crate + `crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/cmvs.rs}` + 文档单提交自含。
- ✅ 共享能力现状 ⊢：`HostServices` 已有 `submit(client, &[Command])`（`Command::{PutVisual, RemoveVisual, PlayAudio, StopAudio, SetAudioGain}`）、`layout(&TextRun) -> Vec<Glyph>`、`font_library`、`begin_audio_resource`/`begin_encoded_audio_resource`/`audio_playing`/`audio_info`、`storage(ClientId)`/`write_atomic`/`remove`、`open_asset`/`open_read`、`request_canvas_size`；`crysirror_image::decode_standard(bytes) -> ImageSurface`；`crysirror_audio::decoder`。`crysirror-launch` 已依赖 `sha2`（非 wasm32 目标）。`tools/native_api_inventory.py` 硬编码引擎清单、无 Prison 分支，`docs/native-api/README.md` 索引行须手写。
- ⚠️ 帧内「更新」与「呈现」在 `WM_TIMER` 处理器内的交错次序为读被调函数所得（探针 §2.3 标 inferred），未观察运行；swap-chain 呈现参数无 `dxgi.dll` 导入可读，不作声明。
- ⚠️ 样本为汉化整合包（字符串池原位重写 + 注入 `.trstr`）；零售（未打补丁）布局未检查。`ffmpezg.ini`/`Gam.e.ini` 为广告文本，游戏自身 ini 处理未确认。
- ❓ 行为验证：**零**——`game.exe` 未执行、无调试器/模拟器、无屏幕或音频输出被观察；一切数字皆静态。

## 目标

1. 引擎识别落在可观测布局与 exe 身份上（S1/S3）：launch 侧 `detect::prison::detect` 以 `system/system.dat` ∧ `pic/*.tad` ∧ `Shaders/*.hlsl` ∧ 无归档 ∧ `game.exe` SHA-256 判定，摘要不符的 Prison 构建立可见失败。
2. 格式层可独立交付（S2）：`.tad` 解码经共享 PNG 解码得到 `ImageSurface`；`system.dat` 261 槽读写保真；WAV 经共享音频解码；文本表运行期从用户安装的 exe 重建，不入仓。
3. 逻辑移植契约（S8：「NekoPack都需要独立完成接入」）：每条原生行为（分母 = 探针模块×行为清单）有 RVA 锚、映射到共享 API、或为具名 `Open` 失败；未知行为 ⊘ 静默跳过。
4. 能力提取（S4）：D3D11 精灵合成 → `HostServices::submit`/`Command::PutVisual`；D2D/DWrite 文本 → `layout`/`font_library`；XAudio2 → 共享音频通道；窗口/输入/计时 → 宿主；适配器只留 261 槽布局、160 B 记录布局、阈值常量、场景路由与存档序列化。
5. 文档与出处（S4/S6）：crate README 记录逻辑移植模式与 profile；`docs/native-api/prison.md` 把实现、编译、行为三类证据分列；`docs/validation/prison.md`；变更可作独立 PR 上游。

## 非目标

- 原版存档导入：`save.dat` 为无字段名的 65,016 B 结构体转储，逐字段重建记录布局前不承诺读取（探针 §4.5 留开项）；本域只对布局已完全确证的 `system.dat`（261 × u32）提供原生导入/导出。
- Windows 真机验证：本机为 macOS，构建产物以 Android 模拟器验收（一级 Non-Goals）；`game.exe` 永不执行。
- 破解组补丁 `Mai@KF.dll` 的行为复刻：非原版程序行为，不复刻、不分发、不引用。
- 翻译与文本回写；Integrated 模式；既有适配器语义；他域文件；零售（未打补丁）布局的第二个 profile。
