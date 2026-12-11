# Design: 08-prison-adapter

## 技术要点

符号：⊢ 实测；RVA 皆为 profile `prison-i386-2026-06`（`game.exe` SHA-256 `9c5f86d6…4bd5da67`）内的地址，换构建须重测。**分母 = 模块 × 行为清单**（`docs/native-api/prison.md` §4 四表），不是操作码——本程序无操作码、无 syscall 号、无分派表。

- 文件簇：`crates/crysirror-prison/{Cargo.toml, README.md, SOURCE_NOTES.md, src/{lib.rs, image.rs, text.rs, data.rs, save.rs, audio.rs, render.rs, input.rs, rules.rs, story.rs, vm.rs, adapter.rs}, examples/prison_extract.rs, tests/{image.rs, text.rs, save.rs, host.rs, render.rs, audio.rs, rules.rs, story.rs, adapter.rs, readme.rs}}`；`docs/native-api/{prison.md,README.md 索引行}`、`docs/validation/prison.md`、`docs/NATIVE_ADAPTERS.md`（Prison 段）；`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/prison.rs}`；根 `Cargo.toml` 两行 + `Cargo.lock`。Cargo.toml 沿 `crysirror-cmvs` 形态（`version/edition/rust-version/license` 取 workspace，`publish = false`，`runtime` feature，依赖 `crysirror-core`/`crysirror-runtime`/`crysirror-resource`/`crysirror-image`/`crysirror-audio`/`crysirror-text`/`crysirror-scene`/`crysirror-tasks`/`anyhow`/`sha2`/`serde`/`serde_json`/`log`）。
- **window/input → 宿主事件**（模块「Window, message pump, WinMain」11 函数 / 3,087 B，span `0x0448a0`–`0x045160`；「Input」4 函数 / 2,082 B，span `0x025b20`–`0x0448a0`；规模各 S）：
  - 原生：`0x44d50` 一体化宿主设置（839 B）——`WNDCLASSEXW`（`style=3`、`lpfnWndProc=0x448a0`、`cbWndExtra=0x12`）@ `0x44df4`，`CreateWindowExW`（`WS_OVERLAPPEDWINDOW|WS_VISIBLE`，客户区哨兵 `0xCB0000`）@ `0x44e61`，`ShowCursor(0)`，帧循环 `PeekMessageW` @ `0x44fd0` → 未取到消息则 `QueryPerformanceCounter` + `0x44a610`（QPC 差值转秒，调用两次）→ `SendMessageW(hwnd, WM_TIMER, 1, 0)` @ `0x4508b`。**游戏节拍是自投的 `WM_TIMER`，不是泵内回调**；无 `Sleep`/`WaitMessage`/阻塞呈现。键盘经 `GetAsyncKeyState` 轮询（16 处寄存器间接调用），非 `WM_KEYDOWN`；鼠标 `GetCursorPos`/`ScreenToClient`/`PtInRect`。
  - 移植：`src/vm.rs::Machine::step` 的一次被准入调用 ≡ 一次 `WM_TIMER` 节拍（「One admitted tick advances the simulation once」）；`0x44a610` 的差值钳制复刻为纯函数 `clock::frame_seconds(qpc_delta, freq)`；`src/input.rs::InputMap` 把宿主的按下/释放/焦点事件与画布坐标指针映射到原生轮询语义（边沿 = 本节拍按下 ∧ 上节拍未按下）；`ShowCursor(0)` → 画布内隐藏指针的宿主请求；窗口尺寸 `request_canvas_size` 以原生客户区为逻辑画布。窗口、事件环、设备全部归 `crysirror-host`。
- **render（`.tad` 解码 + D2D/DWrite 文本 + 2 个 HLSL 的用途与替代）**：
  - `.tad` 容器与纹理上传：8 函数 / 1,025 B，span `0x006240`–`0x0064c0`；头部分词 `0x6240`/`0x62d2`、边界与越界检查 `0x6370`、段选取 `0x64c0`；自述字串 `[LoadTex2S]`/`[SetTex2S]` @ `0x50410`–`0x506d4`；209 条 `pic\*.tad` 路径字面量（`0x5096c`–`0x0523f0`、`0x076348`–`0x0766c0`；210 件中唯 `pic\hframe\34.tad` 无字面量）。契约：`<Num> q<size_1> … q<size_Num> q` + PNG 串联。规模：头部分词 S、段选取 S、209 处加载点 M（机械）。`src/image.rs::decode_tad(bytes) -> Result<TadAtlas>`：按原文头校验（`' q'` 分隔、`头长 + Σsize == 文件长`、每段 PNG 签名、索引越界 → 具名失败，对齐原生三条自述错误），每段经共享 `crysirror_image::decode_standard` 得 `ImageSurface`；**整容器校验通过后才发布任一段**。⊘ 在本 crate 写 PNG 解码。
  - 精灵/背景合成：像素着色器 `color * Texture.Sample(...)` ≡ 顶点色 × 纹理的着色精灵；顶点着色器为 2D 直通（`matFinal` 未用、`RedLevel`/`BlueLevel` 热度着色结果被 `output.color = input.color` 覆盖——原生自身即无效代码）。移植：帧序列 → `HostServices::upload_rgba`/`upload_encoded_image` 发布为客户端作用域图像资源 → `Command::PutVisual{id, node}`（`VisualNode` 携带图像与乘色）、`RemoveVisual`，经 `HostServices::submit` 交共享合成（`crysirror-scene` + `crysirror-wgpu`）；**2D、无投影、无私有着色器、`crysirror-shaders` 零改动**。热度着色不复刻（原生未生效，证据 = 安装内 `Shaders/VertexShader.hlsl` 原文）。若乘色精灵或固定宽折行在现有 `Command`/`layout` 面不可表达 → ADR 0105 登记共享缺口并具名失败，⊘ 本地补写 WGSL。
  - 文本：D2D/DWrite 4 函数 / 2,345 B，span `0x0045f4`–`0x045097`（`D2D1CreateFactory` `0x44e89`、`DWriteCreateFactory` `0x44e9b`、`SimHei` 字体创建 `0x45f4`/`0x1ed90`/`0x3d1a0`、`Regular` 字重）；`wsprintfW` 151 处（`DAY   %d` `0x24e33`、`Pt  x%d    ->   %d` `0x1f910`、` %d%%` `0x1dfc5`、`%d/3`、`%d.%dK`、`DATA  %d  -AUTOSAVE-` `0x24270`）；池内零控制码、零换行 → 折行为布局驱动（固定宽），规模 M。移植：格式化在适配器内按原格式串语义完成（`%d`/`%s`/`%%`），排版与字形经共享 `TextService::layout(&TextRun) -> Vec<Glyph>`（Ω 级联更正 2026-12-05：共享缝真名为 `crysirror_core::service::TextService::layout`，`HostServices` 无此方法） 与 `font_library`（字体取宿主/用户字体；`SimHei` 句柄同一性不保留，度量以共享整形器为准——探针 §3 已定界）。
  - 规模：宿主侧 6 条 S（窗口、节拍、键盘轮询、D3D11 初始化 `0x58c0`、HLSL 编译 `0x5b40`/`0x5bf0`、D2D/DWrite 工厂）全部由共享服务替代，不移植。
- **audio（wav/XAudio2 → 共享音频）**：3 函数 / 564 B，span `0x006db0`–`0x006f10`；`xaudio2_9.dll` 运行期加载 `0x6db0`（`LoadLibraryExW` + `GetProcAddress`，**不在导入表**）、RIFF/`WAVE` 解析 `0x6e60`（`0x46464952`/`0x45564157`）、`SetFilePointer` `0x6f10`、源声源播放 `0x6fd0`；674 个 wav 皆 RIFF PCM（format tag 1），以 `sound\{bgm,se,voice}\%d.wav` 三条格式串寻址（无逐文件字面量）；186 处内联触发点（`0x1240`、`0x1d9e`、`0x26f17`、`0x28259`…）。规模：加载与播放 S、186 处触发点 M（机械）。移植：`src/audio.rs::open_wav(bytes)` 经共享 `crysirror_audio::decoder` 解码，bgm/se/voice 三通道组 → `Command::PlayAudio{channel, voice}`/`StopAudio`/`SetAudioGain`，状态经 `audio_playing`/`audio_info`；XAudio2 适配器与混音器归共享引擎，适配器不留第二套。
- **save（`system.dat`/`save.dat` 格式与原生存档策略）**：20 函数 / 14,299 B，span `0x0064c0`–`0x045450`（CRT 与文件 IO 交叠）；路径字面量 `system\system.dat` `0x50954`、`system\save.dat` `0x50944`；启动读取 `fread(…,0x414,…)` @ `0x40f1b`（`system.dat`，基址 `0xc4ceaa0`）与 `fread(…,0xFDF8,…)` @ `0x40f56`（`save.dat`，基址 `0xc4beca8`，`fopen_s("system\\save.dat","rb")` `0x40eeb`）；`fwrite` `system.dat` 25 处（`0x27d3f`、`0x28a22`、`0x2ed7c`、`0x2f531`、`0x30b21`、`0x3fb17`、`0x44170`、`0x45433`…）、`save.dat` 2 处（`0x30ae6`、`0x310b1`）。原生策略：`system.dat` 随状态变更即时整体重写（25 处）；`save.dat` 仅在存档槽操作（`DATA  %d`、`DATA  %d  -AUTOSAVE-` `0x24270`，槽逻辑 `0x30b60`/`0x40ed0`）与 日计数上限 60（`0x3C`）的自动存档期限（Ω 更正 2026-12-05：计划期「60 秒」系误读——`0x3C` 驱动日计数/周标记/日 36 门，全文无秒级计时器；冻结测试名 `..._at_60s` 仅作锚名保留）（`cmp [0xc4bc320], 0x3C` @ `0x27cfb`，M）写出。移植：`src/data.rs::SystemTable`——`parse` 严格要求 1,044 B（261 × u32 LE），`bytes()` 原样回写（未命名槽逐位透传，⊘ 归零或钳制）；`src/save.rs::SaveBlob`——版本化快照（`snapshot_schema`）承载系统表 + 移植侧状态，只写 CrySirror 存档命名空间（`HostServices::storage(ClientId)` + `write_atomic`，`Mount::Save`，每槽一份 + 自动存档槽），绝不写回安装目录；原生导入/导出只对 `system.dat` 字节（`import_original_save`/`export_original_save`），`save.dat` 导入返回具名 `Open`（见决策 3）。写入按 blob 原子：部分读失败时前一状态保持活跃。
- **rules（经营逻辑）**：游戏逻辑余量 876 函数 / 294,086 B，span `0x001240`–`0x04b293`（与 CRT/IO 交叠）。按探针 §4.4 分批，每叶 ≤ M：批 A（关键路径）= 160 字节患者/角色记录骨架（`0x27ce8` 循环 `add esi,0xA0; cmp esi,0xC4BCE7C`、冷却 `[esi-0x2C]`、关系字段 `0x2894b`；L 行中的**布局**部分，未命名字段原样透传）+ 日程推进/60 s 自动存档/`DAY   %d` HUD（`0x24e33`/`0x27cfb`/`0x27cdd`，M）+ 存档槽（`0x24270`/`0x30b60`/`0x40ed0`，M）；批 B = 网购/经济（`网购`/`单价`/`购买数量`/`费用`/`研究经费`/`%d.%dK`：`0x19520`/`0x1baa0`/`0x1a720`/`0x1dfc5`，M）+ 行动选择与地图导航（`0x43575`/`0x19520`，M）+ 概率判定（`rand` 92 处/46 体：`0x1240`、`0x32a5`、`0x7b88`、`0x8100`、`0x9daa`、`0x378c3`、`0x39130`；`srand` 以 `GetTickCount` 播种 `0x41017`，M——移植以会话种子 + 共享随机源复刻分布，同种子重放确定）；批 C = 信赖度界面（`信赖度`/`关系`/`普通`：`0x42c9f`/`0x23000`，阈值 `cmp [eax+0xc4bc684], 0x64` @ `0x28984`，M）+ 暗网/研究品（`禁制品交易`/`伪造数据`/`病毒研究`：`.rdata 0x4ccc8`–`0x4cdc4`，M）+ 发病/外出计数（`发病天数`/`外出中……`：`0x47b82`/`0x144a0`，M）+ CG 解锁视图（`pic\menu\gal.tad`、`pic\icon\gal.tad`，S）。**留 Open**（具名失败，ADR 0105 登记）：检查流程（L：`0x10000a`/`0xf1bd`/`0x10f10`/`0x11430`/`0x11c93`）与记录字段语义全量（L 余量）。`src/rules.rs::BEHAVIOURS` 为唯一清单真源：每行 `{name, rva, size, status}`，状态 ∈ {Implemented, Open}。
- **story（文本表 + 展示流程）**：池寻址（3,642 段 / 3,422 段经指针槽，S）、`wsprintfW` 文本绘制（S，归 render 的文本路径）、固定宽折行与窗口布局（M）、选项菜单（`选项`/`确定`/`取消`：`0x2b990`/`0x2f7a0`/`0x17780`，M）、逐场景对话排序（文本密集体 `0x42c9f`/`0x10000a`/`0x1baa0`/`0xf1bd`/`0x421d5`，L）。移植：`src/story.rs` 以 RVA 派生的稳定 id 引用段（⊘ 内嵌文本），展示骨架 = 取段 → 格式化 → 共享 `layout` → 固定宽折行 → 等待输入（`VmYield::WaitForInput`）；选项菜单为命中矩形列表；逐场景排序留 Open。文本表本身见决策 2。
- **adapter**：`impl VmAdapter for PrisonVm`（`engine_id()` = `"prison"`、`snapshot_schema`、`step`、`snapshot`/`restore`、`restore_resources`、`system.dat` 导入导出）+ `impl VmFactory for Factory`（`create(client, &ClientSpec)`）+ `pub fn register(registry: &mut AdapterRegistry) -> Result<()>` + `pub struct Config`（profile、exe 摘要、画布）`::validate`，与 `crysirror-cmvs/src/adapter.rs` 同构。launch 侧 `src/detect/prison.rs::detect(dir, &names, &name)`：`system/system.dat` ∧ `pic/*.tad` ∧ `Shaders/*.hlsl` ∧ 无归档容器 → 读 `game.exe` 算 SHA-256，等于 profile 摘要 → `Plan{engine:"Prison", project(..., "prison", json!({profile, executable, canvas}))}`；布局全中而摘要不符 → `bail!("unsupported Prison build <digest>")`（可见，沿 cmvs 时间戳不符先例）；布局不全 → `Ok(None)`。

## 08.14 标题/主菜单与存读入口（设计冻结 2026-12-06）

交付阻断 08.14 的设计证据。RVA 皆为 profile `prison-i386-2026-06`（crate 已改名 `crysirror-pasture`，本节用新名；上方旧行未及改名者以本节为准）。取证形态：只读 `game.exe` 字节 + `objdump -d`，⊘ 执行；VMA = RVA + `0x400000`。

### 1. 标题状态机（⊢ 实测）

- **引导**：`0x40ed0` 状态 0 读 `system\system.dat`（`fread(…,0x414,…)` @ `0x40f1b`）与 `system\save.dat`（`fread(…,0xFDF8,…)` @ `0x40f56`）；状态 1/2 为 logo 淡入淡出（alpha `0xc4bec8c` 步进 ±3/±5，计数 `0xc4bec94`，`0x410d7`/`0x4129c`）；状态 3 结束于 **`0x41341: movl $0x1, 0xc4bc2ec`**——`0xc4bc2ec` 即屏幕模式（0 引导 / 1 标题 / 2 游戏），并在 `0x4134b` 用 `0x407190` 清标题菜单对象 `0xc4cf5a0`。
- **每帧**：`0x25b20` 分派——模式 0 → `0x40ed0`（`0x25df2`）；模式 1 → 标题绘制 `0x44290`（`0x25e85`）；模式 2 → 游戏绘制 `0x42db80`（`0x25e91`）。输入侧在同一函数：`GetForegroundWindow` 焦点位 `0x4a3ff0`，指针浮点 `0x4a3fe8`（x）/`0x4a3fec`（y）写于 `0x25b82`/`0x25b92`，本帧按下 `0x4a3ff1`。
- **场景控制器** `0x408100`（对象 `0xc4bc2e0`，字段 +0 淡入 alpha、+4 状态、+0xc 子屏、+0x10 目标、+0x14 目的地、+0x18 提示）：状态 1 / 子屏 1 → 标题菜单更新 `0x43f00`（`0x408142`）；目标 0 → 回标题（子屏置 1 @ `0x4081f3`，同时清零标题菜单对象）；目标 1 按目的地分派——`0` → `0x408226`（启动，`0x40828e` 以 `0xc4becb0`（record0+8）判空档）、`2` → 画册（`0x4082d6`，置菜单态 3、画册块 `0xc4ceec8`）、`3` → 新档（`0x408369`：`0x408381` 置模式 2、`0x4083e7` `GetTickCount` 播种、**`0x4084c6` 日=1**、`0x4084e4` 周=1）；落定 2 @ `0x40856a` 读入所选存档记录（`imul $0xC18` + `rep movsl`，`0x4085bc`，源 `0xc4beca8` → 目标 `0xc4bc318`）。

### 2. 绘制命令（⊢ 实测）

- **资源预载** `0x45160`：`pic\title.tad`（字面量 RVA `0x76348`）装入对象 `0x4a4000`（`0x45161`/`0x45166`，加载器 `0x4064c0`）；随后 15 件菜单容器（`0x76364`–`0x76594`，含 `pic\menu\{sys,end,gal}.tad` RVA `0x76498`/`0x764e0`/`0x76504`）。`pic/title.tad` 实测 8 段（头 `8 q371401 …`，段尺寸 371401/30512/4990/14671/12653/12091/12371/8398）：段 0–2 为背景/标题美术，**段 3–7 = 五项菜单条**。
- **标题帧** `0x44290`：段 0–2 各一次整屏绘制（`0x44321`/`0x443ac`/`0x445d5`），五项菜单条居中于 y = `238 + 85i`（选中项 `254 + 85i`，常量 `0x76d48`=238、`0x76d68`=254、`0x76c00`=85、`0x76b54`=30），选中判定 `cmp 0xc4cf5a0, i+1` @ `0x4451d`（索引为 1 基）；logo 对象 `0x4baa20`；版本字面量 `V1.01`（RVA `0x7631c`）在 `0x446fc` 经文本助手 `0x46770` 以颜色字面量 `BLACK`（RVA `0x4c914`）绘制。
- **移植映射**：段 → `render::NativeDraw::Frame{site: 0x76348, segment, dest, tint}` → `Scene::draw`/`finish`，无新共享能力；`V1.01` 走的是字面量+颜色名绘制族，与 `render::TEXT_SITES` 的四条 `wsprintfW` 站点不同族，`text_site()` 会具名拒绝——本叶先按「不绘版本字样」实现并在 README 记为已知差异，或在 `TEXT_SITES` 增一站点（二选一，实施时按最小改动取前者）。

### 3. 输入命中（⊢ 实测）

- **标题五项**：循环 `0x43f30`–`0x4440dc`（`0x43f00` 内）。矩形：x ∈ [`0x76fe8`=902, `0x7707c`=1152]，y ∈ [`238+85i−30`, `238+85i+30`]（i=0..4 → 208–268 / 293–353 / 378–438 / 463–523 / 548–608）。命中即 `0xc4cf5a0 = i+1`（悬停高亮）；点击后按项分派：i0 → 控制器（状态 2 / 目标 1 / 目的地 0）并置菜单态 1（`0x443fcf`）——**启动**，i1 → 菜单态 2 = DATA 存档列表（`0x444004`），i2 → 控制器目的地 2 = 画册（`0x444078`），i3 → 菜单态 4 = 设定（`0x444095`），i4 → `exit(0)`（`0x4440fe`，IAT `0x44c180`）。
- **键盘**：上下沿 `0x4a3e37`/`0x4a3e35`，重复计数 `+0x40`（≤3 后步进），索引 `+0x3c`/`+0x34` 以 40 取模（`0x444190`–`0x4441ba`）。
- **DATA 列表**：输入 `0x423890`（自 `0x4441cc`）；返回按钮矩形 x ∈ [80, 200]、y ∈ [620, 670]（`0x76bf0`/`0x76cec`/`0x76f0c`/`0x76f50`，`0x4441d8`），点击后把菜单态与索引清零回标题。
- 画布 `RECT {0,0,1280,720}` @ `0x776f0`（crate 侧 `input::CANVAS` 已同值）。

### 4. 存读入口（⊢ 实测）

- **`save.dat` 槽位**：21 槽 × `0xC18` = 65,016 B，基址 `0xc4beca8`；记录 +8 = 日（0 = 空槽 → `-NO DATA-` RVA `0x50924` @ `0x25545`）。列表绘制 `0x24270`（函数体自 `0x42300c`）：槽标签 `DATA  %d` RVA `0x508fc` @ `0x424ba2`、自动槽 `DATA  %d  -AUTOSAVE-` RVA `0x508d0` @ `0x424b9a`，每槽 `DAY   %d` RVA `0x50910` @ `0x424e81`（`wsprintfW` @ `0x424e8b`）。写盘 `fwrite(…,0xFDF8,…)` @ `0x430ae0`/`0x4310ab`；启动读 @ `0x40f56`；读档拷贝 @ `0x4085bc`。
- **`system.dat`**：1,044 B（261×u32），读 @ `0x40f1b`，25 处写（08.8.1 已覆盖）。
- **移植**：`save::OriginalSaveDat`（`slot`/`slot_day`，+8 日偏移已在 `SLOT_DAY_OFFSET`）、`rules::{slot_label,day_label}`、`save::write_slot` 已有；缺的是**槽列表模型**（哪槽有档、自动槽、空槽文案）与「点击 → 写槽 / 读槽」路由。

### 5. 与现有 crate 的缺口（file:line 实测于 `/tmp/wt-pasture`）

| 能力 | 已有 | 缺 |
|---|---|---|
| 标题绘制 | `render.rs:232` `NativeDraw::Frame`、`render.rs:284` `PicTable::scan`、`render.rs:402` `Scene::draw` | 标题屏幕模型（8 段、五项条、选中高亮） |
| 输入命中 | `story.rs:231` `Menu::hit`、`input.rs` 指针/按下 | 五项矩形表与项→目的地路由、键盘上下/确认 |
| 屏幕机 | `vm.rs:155` `Machine::step`、`adapter.rs:312` `step_inner`、`adapter.rs:369` `draw_hud` | 模式（引导/标题/游戏）与逐帧分派；`begin_day`（`adapter.rs:348`）无任何调用方 |
| 新档 | `rules.rs:534` `slot_label`、`rules.rs:683` `advance_day` | 日=1/周=1 的 campaign 起点（原生 `0x4084c6`/`0x4084e4`） |
| 存读 | `save.rs:234` `OriginalSaveDat`、`save.rs:272` `slot_day`、`save.rs:339` `write_slot`、`SLOT_DAY_OFFSET`（`save.rs:63`） | 21 槽列表（空槽判定、自动槽、`-NO DATA-`）与点击写/读 |
| 退出项 | `VmYield::Halted`（core） | 项 4 → `Halted`（⊘ 新增宿主 API） |

### 6. 未知项（不臆测，标条件）

- **五项菜单的字面名称不在文本池**：菜单条是 `title.tad` 段 3–7 的贴图，池内无对应文案；项语义仅由点击效果推定（0 启动 / 1 存档列表 / 2 画册 / 3 设定 / 4 退出，⊢ 各分支 RVA 如上）。移植按贴图原样绘制，不补写文案。
- **目的地 0 的二义**（`0x40828e` 依 record0 日>0 分两路，`0x487c38`/`0x488a78` 两个 .data 指针未展开）：启动项在「空档 → 新档」与「有档 → 继续」之间二选一的精确条件未全证；实施叶须以「空档即新档、有档即续档」显式声明并测试，或继续取证后再定。
- **目的地 1**（`0x409cf8`）未展开，非本叶范围。
- **既有文档站点勘误**：上方旧行与 `docs/native-api/pasture.md` §4.3 把 `DAY   %d` 站点记作 `0x24e33`、`DATA  %d` 记作 `0x24270`；实测 `0x24e33` 是 `movl 0xc4bdeb4` 指令中段，`wsprintfW` 站点为 `0x24e81`/`0x24e8b`，`0x24270` 是 DATA 屏绘制入口。该勘误牵动 08.6/08.8.1 行文，本叶不改，登记待裁。

### 三锚（08.14，冻结）

- α⁺：`pasture_title_menu_hit_maps_five_items`；α⁻：`pasture_title_menu_unknown_item_fails_by_name`；αᶜ：`crates/crysirror-pasture/src/adapter.rs#step_inner`（经 `CLOSURE_EXTRA_ROOTS=/tmp/wt-integration`）。
- 另四点：`pasture_title_frame_draws_native_segments`、`pasture_title_start_reaches_begin_day`、`pasture_save_slot_list_roundtrips`（正锚族），`pasture_title_click_outside_menu_is_ignored`（负锚族）；皆随叶行命令逐名核对。

## 08.15 对话/剧本系统（设计冻结 2026-12-07）

first_line 缺口（`dialogue-sequencing`）的设计证据。取证形态：只读 `game.exe` 字节 + `srpgdis`（iced-x86）反汇编，⊘ 执行。早年行文 RVA/VA 混写；本节一律成对标注（VA = RVA + 0x400000），`.data` 剧本表与 `.rdata` 文本指针按 VA 存储，池段 id 仍按 `text.rs` 口径取 RVA（id = 指针值 − 0x400000）。

### 1. 剧本容器 = `.data` 内 24 B 记录流（⊢ 实测）

对话/剧本既不是 `.tad` 池段，也不是独立脚本文件，而是 exe `.data` 内的**静态记录数组**：每条 24 B（步长 0x18），记录地址本身即调度键。

| 偏移 | 字段 | 实测 |
|---|---|---|
| +0x00 | kind u32 | 0 = 文本行；1 = 场景命令（+0x10 携辅助指针，如 VA 0x452424）；0x16 = 页界；6/7/9 = 选项记录（RVA 0x3D288 以同一 24 B 步长读 kind）；其余未解（具名失败） |
| +0x0C | voice u32 | ≤0 或 0xFFFFFF9B(−101) 静默；>0 → `sound\voice\%d.wav`（RVA 0x38DAC–0x38ED1） |
| +0x10 | aux u32 | 场景命令的辅助指针/对象（语义未解，具名留开） |
| +0x14 | text u32 | UTF-16 池段 VA；id = 值 − 0x400000（与 `text.rs` 同口径） |

首场景（新档引子）实测：表基 VA 0x488A78 / RVA 0x88A78。
- 记录 0（+0x00）kind 1、+0x10 = VA 0x452424；
- 记录 1（+0x18，VA 0x488A90）+0x14（VA 0x488AA4）= VA 0x456E48 → 段 id 0x56E48；
- 记录 2（+0x30，VA 0x488AA8）+0x14（VA 0x488ABC）= VA 0x456E80 → 段 id 0x56E80；
- 记录 3（+0x48，VA 0x488AC0）kind 0x16（页界）；记录 4（+0x60，VA 0x488AD8）kind 1。
- 记录 1/2 的 voice 字（+0x24/+0x3C）皆 0 → 静默。字节：RVA 0x88A78 `01 00 00 00`…+0x10 `24 24 45 00`…+0x2C `48 6E 45 00`…+0x44 `80 6E 45 00`…+0x48 `16 00 00 00`。

剧本运行期对象 VA 0xC4CF388：+0x0C = 当前页基（记录指针）；+0x14 = 当前行文本指针（= VA 0xC4CF39C，绘制侧读取）；+0x38 = 已揭示字数（VA 0xC4CF3C0）；+0x3C = 行索引（VA 0xC4CF3C4）；+0x94/+0x98 打字机状态。页基/行索引/已揭示的写入在 RVA 0x38ED9–0x38F3F（§2）。

### 2. 行推进与确认（⊢ 实测）

每帧链：游戏绘制 RVA 0x2DB80 尾部 `cmp [0xc4bdf58],0; jle`（RVA 0x2EC30）→ 脚本态 >0 时调 RVA 0x3F710（RVA 0x2EC39）；0x3F710 按 0xC4BDF58 分派：3 → 文本页绘制 RVA 0x1ED90（RVA 0x3F73D）；2/5 → 选项层 RVA 0x1F210（RVA 0x3F750）；其余 → 淡变 RVA 0x3E510（RVA 0x3F749）。游戏绘制中段还调脚本更新主体 RVA 0x2F7A0（RVA 0x2E958）。

行推进在 RVA 0x2F7A0 内（RVA 0x38ED6–0x38F81）：
- 行文本 = `[页基 + 行索引*0x18 + 0x14]`（RVA 0x38ED9–0x38EDF；结果存 [obj+0x14]，RVA 0x38EE3）；
- 行 voice = `[页基 + 行索引*0x18 + 0x0C]`（RVA 0x38DA2–0x38DA9；`cmp …,0xFFFFFF9B`，≤0 跳过）；
- 打字机：已揭示 < 行长则逐拍 +1（RVA 0x38F07）；Ctrl 释放沿 0x4A3D8A/0x4A3D8B 立即补全（RVA 0x38F0B–0x38F3F；两字节由 WM_KEYUP 分支 RVA 0x44B4D/0x44B69 置 1）；
- 确认：左键本帧按下字节 0x4A3FF1（轮询分支 RVA 0x25BD1–0x25BEE，写点在 RVA 0x25BE9）或键闩 0x4A3DF5（RVA 0x38F62；写入点未定位，⊘ 声称）；下一页记录 kind `[页基+(索引+1)*0x18]`（RVA 0x38F6F）== 0x16 → 调页调度 RVA 0x315A0（RVA 0x38F7C）；否则行索引 +1、已揭示清零（镜像路径 RVA 0x1ED69–0x1ED76）。

页调度 RVA 0x315A0（大 switch，键 = 当前页/记录地址）：
- 首场景记录基 0x488A78 分支（RVA 0x315C6）：播 se 7、置覆盖标记 0xC4BDFFC=1、坐标 0xC4BDFE4=440.0/0xC4BDFE8=510.0（RVA 0x315F5–0x31629）；
- 页界后的记录 0x488AD8 分支（RVA 0x31BBD）：经 RVA 0x31120 装载下一脚本表 VA 0x488EC8（RVA 0x31BC5/0x31BCF），并清 0xC4BDF5C/0xC4BDF88；
- 剧本装载 RVA 0x31120：`[obj+0x0C]=表指针`、清 +0x38/+0x3C、置 0xC4BDF58=1（RVA 0x31128）。

### 3. 文本渲染（字体/窗口，⊢ 实测）

文本页绘制 RVA 0x1ED90（VA 0x41ED90；DWrite 助手 RVA 0x6770，`SimHei` 字面量 RVA 0x4C900）：
- 行文来自 VA 0xC4CF39C、裁剪长度来自 VA 0xC4CF3C0（RVA 0x1F082/0x1F0E1/0x1F134/0x1F13A）；
- 同一行两遍：盒 `.rdata` RVA 0x77DB0 = `(122, 544, 1080, 40)` 与 RVA 0x77DA0 = `(120, 542, 1080, 40)`（阴影/描边两遍），字号 `0x41E00000` = 28.0 px，色常量 RVA 0x77E10 = `[0,0,0,255]`、RVA 0x77E40 = `[255,255,255,255]`；
- 池内零控制码（`text.rs` census）→ 折行只能来自 1080 px 定宽；本场景两行 21/24 字（`len` 实测），28 px 下可单行容纳（⊢ 字数；字形度量以共享整形器为准）。

### 4. 「enter 之后首句可见」最小实现面（冻结）

- **启动接线**：标题项 0（新档、空自动存档）在控制器 RVA 0x82B4 处 `push 0x488A78`（VA）、`call` VA 0x431120（RVA 0x31120），并置 0xC4BC338=1（RVA 0x82BE）。移植：`adapter.rs::start_or_continue` 的 NewCampaign 臂装载首场景页（运行期从用户 exe 重建）；续档臂维持现状（其 0x487C38「是否观看序章？」确认脚本仍具名 Open）。
- **页模型**：`story.rs::ScriptPage`——按表基 RVA 0x88A78 从 `.data` 重建记录流：逐条 24 B、kind ∈ {0,1,0x16}（其余携 RVA 具名失败）、文本指针必须解析为当前 `TextTable` 的段 id（否则具名失败）、页界必须出现（上限 64 条）；⊘ 内嵌文本，产物只有 kind/voice/aux/segment id。页界后的场景记录地址即 `PageStep::SceneCommand(rva)`。
- **展示**：`Story::open_page` 呈现当前行；前进语义本叶裁决：整行呈现（原生逐拍打字机 +1 字/拍 RVA 0x38F07，移植记为已知差异并落 README）；左键（宿主 pressed 边沿）→ 下一行；行索引越过页界 → 具名 `Open`（`dialogue-sequencing`，携场景记录 RVA 0x88AD8），⊘ 静默跳过。
- **绘制**：`render.rs` 增 `NativeDraw::DialogueLine { site: 0x1ED90, text, style }`（原始池文本，不经 `wsprintfW` 站点；复用 `NATIVE_FACE`/`wrap_fixed_width`/`Visual::Text` 路径），盒 `(122,544,1080,40)`、28 px、白色，阴影第二遍 `(120,542)` 黑色；`adapter.rs::step_inner` 的 `Screen::Game` 在 HUD 之外绘当前行（顺序 HUD → 对话行）。
- **复用点**：08.14 的标题路由（`TitleItem::Start` → `start_or_continue`）、`Scene::draw/finish`、`story::Story` 的 present/resume、`input::InputMap` 的按下边沿；共享 crate 零改动。
- **规模与拆分**：本叶 M = 页重建 S + 行推进 S + `DialogueLine` M + 启动/帧接线 S；页界后的场景命令流（RVA 0x315A0 大 switch，L）与检查/记录交互族如实拆出，留 `dialogue-sequencing`/`examination-flow` 的既有 `Open`，不并入本叶。
- **有界缺口（具名 Open，⊘ 臆测）**：页界后场景命令流（RVA 0x315A0 的数百分支、0x488AD8→0x488EC8 及其后续）、页界推进时 [obj+0x0C] 的写入点（寄存器间接，未静态定位）、记录 kind 1 的 aux 语义（0x452424）、0x4A3DF5 键闩写入点、打字机速率；另 record kind 9 的报文族（RVA 0x3CB48–0x3CB5F：name=[cmd+0xA0]、line=[cmd+0xD4]）不属本叶口径。以上留 `dialogue-sequencing`，触达即具名失败。
- **旧行勘误（待裁）**：旧行所引检查流程锚 `0x10000a` 不是本镜像可解析的 RVA/VA（⊢ `.text` 上界 RVA 0x4B400，VA 0x10000A 亦低于基址 0x400000）；后续检查流程叶须重新定址。本叶不改旧行。

### 三锚（08.15，冻结）

- α⁺：`pasture_story_intro_page_presents_two_lines`；α⁻：`pasture_story_page_scene_record_fails_by_name`；αᶜ：`crates/crysirror-pasture/src/story.rs#Story`（经 `CLOSURE_EXTRA_ROOTS=/tmp/wt-pasture`；`ScriptPage` 为实施叶入口符号，落码前 closure 按开放叶具名红）。
- 另三点：`pasture_story_dialogue_line_draws_native_box`（正锚族）、`pasture_story_intro_page_real_file_parses`（`PRISON_GAME_DIR` 门控，未设即具名 skip）、`test_story_replay_is_deterministic`（既有叶锚保留）；皆随叶行命令逐名核对。

## 08.16 游戏内存档/读档（设计冻结 2026-12-07）

交付阻断 08.16（save 步「该台未呈现此界面（menu.md：无菜单）」）的设计证据。取证形态同 08.15：只读 `game.exe` 字节 + `srpgdis`（iced-x86）反汇编与 `.tad`/`.data` 静态解码，⊘ 执行。RVA 为 profile `pasture-i386-2026-06` 内偏移（VA = RVA + `0x400000`）；`.data` 内全局对象与表按 VA 存储；`.tad` 段号按装载后的容器索引。

### 1. 游戏屏状态机与命令条（⊢ 实测）

- **对象**：控制器 `0x408100`（对象 VA `0xC4BC2E0`）状态 2 / 子屏 2 时以 `ecx = 0xC4BDF58` 调游戏主体 `0x42B200`（RVA `0x2B200`；调用点 `0x40815C`）。`0xC4BDF58` 是剧本/游戏共用对象：`+0` 剧本态（0 空闲；1–3 运行，`0x431120` 置 1）、`+4` 游戏屏态 `0xC4BDF5C`（0 地图默认屏；`0x14` DATA 存读屏；`0x15` 设定屏）、`+0x20` 命令条门 `0xC4BDF78`、`+0x30` 命令条悬停 `0xC4BDF88`（1 基）。
- **分派**：更新 `0x42B50A`（RVA `0x2B50A`）：屏态 `0x14` → `jmp 0x423890` 且 `ecx = 0xC4BDE84`（`0x42B551`/`0x42B557`）；`0x15` → `0x42EC50`（设定，08.14 之外）。绘制 `0x42E8E0`（RVA `0x2E8E0`）：屏态 `0x14` → `call 0x424270`（`0x42E93D`/`0x42E947`）；`0x15` → `0x42F7A0`。
- **命令条（默认屏）**：更新 `0x42A0D0`（RVA `0x2A0D0`），入口门 `[0xC4BDF78] == 1`（`0x42B2F9`）且剧本不在 1–3（`0x42B2A3` 的 `dec/cmp/ja`）；绘制 `0x42BF10`（RVA `0x2BF10`），门在 `0x42E230`（`[0xC4BDF78]==1`）与 `0x42E23D`/`0x42E244`（`[0xC4BDF58]==0`）。六槽循环 `cmp edi,6`（`0x42A337`；绘制 `cmp esi,6` @ `0x42C441`）。
  - 命中：`x ∈ [1168, 1246]`（`0x477088`/`0x4770B4`），`y = 115 + 82i ± 39`（`0x476C74`/`0x476BF8`/`0x476B70`，i = 0..5）；悬停写 `0xC4BDF88 = i + 1`（`0x42A152`）。
  - 图：`pic\menu\map.tad`（字面量 RVA `0x76398`，对象 VA `0x4AAE40`，装载 `0x44518E`/`0x445193`）。悬停高亮 = 段 6（`0x42BFEF` push 6，绘制 `0x42C056`）；六项图标 = 段 `7 + i`（`0x42C2D8` `mov eax,7; add eax,esi`，绘制 `0x42C2E5`）；另有段 `0x2B` 装饰（`0x42C3B4`）。
  - 点击路由（`0x42A18C`–`0x42A2C2`，按悬停值 1..5）：i0 → 屏态 4、i1 → 5、i2 → 6、i3 → 7、**i4 → 屏态 `0x14`（DATA 存读屏，存档方向）**（`[esi+4]=0x14` @ `0x42A2B8`）；i5 无动作。进入时重置 DATA 对象：`0xC4BDE84 = 0`（存档方向）、`0xC4BDE88/98/9C/A0/A4/A8/B8/BC = 0`、`0xC4BDE8C/90/94 = 0`（`0x42A2C2`–`0x42A324`）。
- **无快捷存读**：WndProc 只对 Shift/Ctrl/Alt 做 `GetAsyncKeyState`（VK 0xA0–0xA5；`0x444A1A`–`0x444B9D`）并维护 6 个键闩；逐帧轮询只读鼠标左/右/中（VK 1/2/4；`0x425BC1`/`0x425BF9`/`0x425C2A`）与 `WM_MOUSEWHEEL`（0x20A；`0x444C89`，写滚轮字节 `0x4A3FF7/8`）。全文无 F5/F9/ESC 处理，原生没有 quicksave/quickload；右键（`0x4A3FF2`）在 DATA 屏/设定屏是返回（`0x423DB2`/`0x42F6EC`）。

### 2. DATA 存读屏（⊢ 实测）

- **对象 VA `0xC4BDE84`**：`+0` 方向（1 = 读档/标题入口，`0x44400E`；0 = 存档/游戏入口，`0x42A2C2`）、`+4` 对话框态 `0xC4BDE88`（0 无，4 空槽存档，5 覆盖存档，6 读档，7 删除）、`+8/+0xC/+0x10` 行内动作 `0xC4BDE8C/90/94`（1 存档、2 读档、3 关闭）、`+0x14` 点击行 `0xC4BDE98`、`+0x18` 选中行 `0xC4BDE9C`（1 基绝对行）、`+0x1C/+0x20` `0xC4BDEA0/A4`、`+0x24` `0xC4BDEA8`、`+0x28` `0xC4BDEAC`、`+0x2C` 行悬停 `0xC4BDEB0`、`+0x30` 顶端行 `0xC4BDEB4`（0..0x10）、`+0x34` `0xC4BDEB8`、`+0x38` 滚动条拖拽 `0xC4BDEBC`。
- **槽表**：21 × `0xC18`，基址 VA `0xC4BECA8`（`0xFDF8 @ 0x40F56`）；记录 `+8` = 日（0 = 空槽）。行 0 = 自动存档（标签 `DATA  %d  -AUTOSAVE-` RVA `0x508D0`；其余 `DATA  %d` RVA `0x508FC`；`wsprintfW` 实参 = 0 基行号，`0x424B95` 的 `test ecx,ecx` 选自动槽格式）。
- **视口**：5 行可见（输入循环 `cmp esi,5` @ `0x423B15`），行带 `x ∈ [204, 1076]`、`y = 193 + 80i ± 40`（`0x476CF4`/`0x477050`/`0x476CD8`/`0x476BF0`/`0x476B74`）；顶端 `0..0x10`（17 个位置）。滚轮上/下（`0x423B1B`/`0x423B41`）步进并钳制；滚动条 `x ∈ [1097, 1131]`、`y ∈ [132, 580]`，步长 448/17 ≈ 26.3529（`0x41D2D2D3`），拖拽 `0x423B56`–`0x423C17`。
- **绘制**（`0x424270`）：`DATA  %d`/`-AUTOSAVE-` 框 (`240, row−36`) 20 px（`wsprintfW` @ `0x424BA2`/`0x424B9A`）；`DAY   %d` (`240, row−4`) 20 px（`0x424E81`，`wsprintfW` @ `0x424E8B`）；`-NO DATA-` (`485, row−20`) 28 px（`0x425545`）；记录 `+0` 的 `%d` (`225, row−20`) 23 px（`0x425000`）与记录 `+0x18` 的 `%d%%` (`370, row−20`)（`0x425140`）——两字段语义未证（§6，留 Open）。选中行高亮 `0x42462C`–`0x42471D`；对话框与按钮 `0x424749`–`0x424B40`；底板/选中条用 `pic\menu\sys.tad`（对象 VA `0x4A8E18`，段 push 见 `0x4243A6`/`0x424CA7`）与 `pic\menu\ward.tad`（对象 VA `0x4A5B90`，`0x424ED4`/`0x425056`）。
- **行点击**：
  - 占用行（`+8 > 0`）：右端删除条 `x ∈ [1043, 1077]`（`0x47702C`/`0x477054`）点击 → 选中该行并直接进删除确认（态 7；`0x42399E`）；行体 → 选中并启三动作钮（`0x423AD0`）：存档 id 1 仅当屏模式 `0xC4BC2EC == 2`（游戏）且非自动槽（`0x423ADE` 的 `cmp/cmove`），读档 id 2，关闭 id 3；读档/删除与方向无关。
  - 空行：行体点击 → 存档确认（态 4；`0x423A9C`）；自动槽（行 0）点击只启关闭钮（`0x423AB6` 的 `edx==0` 支）；读档方向（`[0xC4BDE84]==1`）下空行点击忽略（`0x423A2D`–`0x423A38`）。
  - 行选择后三动作钮 `j = 0..2`（屏底横排）：`x = 573 + 205j ± 96`、`y ∈ [570, 640]`（`0x476ECC`/`0x476CF8`/`0x476C24`/`0x476ED8`/`0x476F30`；`0x424060`–`0x42417E`）；id 1 → 态 4（日 0）/5（日 > 0），id 2 → 态 6，id 3 → 清选中（`0x424170` 的 `cmp edx,3`）。
- **确认对话框**（态 > 0，两钮 `j = 0..1`，落在选中行）：`x = 880 + 105j ± 43`、`y = 选中行 ± 19`（`0x476FE0`/`0x476C3C`/`0x476B80`/`0x476B2C`；`0x423E60`–`0x42403A`）。是（j0）：态 4/5 → `0x430A90(selected−1)` 写槽（`0x423FD6`；`0x423FA3` 播 se 8）；态 6 → 控制器 `+4 = 2`、`+0x10 = 2`、`+0x14 = selected−1`（`0x423F3C`–`0x423F56`），由 `0x40856A` 分支把记录拷回活块（`imul 0xC18` @ `0x4085BC`）并进游戏；态 7 → `0x430B60(selected−1)` 清槽（`0x423F9C`）。否（j1）→ 清对话框/悬停/选中（`0x423FDD`–`0x424008`）。
- **按钮/提示文字**：标签表 VA `0x4A2EAC`（8 B/项，项号即 id；第二字为链式 next id，与绘制无关）：1 `存档`（VA `0x476028`）、2 `读档`（`0x476030`）、3 `算了`（`0x459580`）、4 `要保存数据吗？`（`0x476038`）、5 `要覆盖数据吗？`（`0x476054`）、6 `要读取数据吗？`（`0x476070`）、7 `要删除数据吗？`（`0x47608C`）、8 `确定`（`0x475208`）、9 `取消`（`0x4760A4`）。动作条标签取 id 1/2/3（`0x425708`；钮图 `pic\menu\item.tad` 对象 VA `0x4AA9A8` 段 8 + 悬停 1，`0x42564C`–`0x425697`）；确认提示取 id = 对话框态（`0x4247D8`），两钮取 8/9（`0x424B1B`）。移植按池段 id（指针 − 0x400000）引用，⊘ 内嵌文本。
- **关闭与返回**：右上关闭钮 `x ∈ [1029, 1067]`、`y ∈ [102, 132]`（`0x477018`/`0x47704C`/`0x476C34`/`0x476C80`）→ 清选中/悬停，标题侧清标题对象（`0x424232`），游戏侧置屏态 0、清 `0xC4BDF88`（`0x42424D`）；右键同（`0x423DB2`）。标题侧另保留返回钮 `[80,200] × [620,670]`（08.14 已记，`0x4441D8`），点击清标题菜单（`0x44424F`/`0x444256`）。
- **标题入口**：标题项 1 置标题菜单态 2、`0xC4BDE84 = 1` 并清 DATA 对象（`0x444004`–`0x444076`）；标题输入 `0x4441BE` 调同一 `0x423890`。故 DATA 屏是标题与游戏共用的一台，方向差只在 `+0`；08.14 的「行点击即读/写」路由被本节取代为「选中 → 三动作钮 → 确认」（本叶不改 08.14 旧行，登记待裁）。

### 3. 写盘/读盘/自动存档（⊢ 实测）

- **存档对象 VA `0xC4BEC98`**：`+0x0C` FILE*、`+0x10` 21×`0xC18` 槽数组（= `0xC4BECA8`）、`+0xFE08` `system.dat` 镜像（= `0xC4CEAA0`，1,044 B）。
- **写槽 `0x430A90(slot)`**（RVA `0x30A90`）：`fopen_s("system\save.dat","wb")`（IAT `0x44C1A8`）→ `imul 0xC18` + `rep movsd`（`0x306` dword）把活块 `0xC4BC318` 抄入记录 → `fwrite(…,0xFDF8,…)` @ `0x430AE0` → `fclose`；随后 `system.dat[0] = slot`（`0x430B07` 写 `this+0xFE08`）→ `fopen_s("system\system.dat","wb")` @ `0x430B09` → `fwrite(0xC4CEAA0, 0x414, 1)` @ `0x430B20` → `fclose`；`ret 4`。
- **清槽/删除 `0x430B60(slot)`**（RVA `0x30B60`）：重初始化该记录（清零；记录 `+0x100/+0x104/+0x108 = 1`；8 个 `0x30` 子记录、13 个 `0xA0` 病人记录），若 `system.dat[0] == slot` 则置 `0xFFFFFFFF`（`0x4310BE`–`0x4310CC`），再 `fwrite` 整个 `save.dat`（`0x4310B1`）与 `system.dat`（`0x431104`）。
- **自动存档**：日推进尾部 `0x427CFB`（RVA `0x27CFB`）：`cmp [0xC4BC320],0x3C; jge skip`，否则 `push 0; ecx = 0xC4BEC98; call 0x430A90`（`0x427D0C`）→ 每个日推进（日 < 60）把活块写进槽 0；随后 `0x427D70` 算周/日模。08.8.1 的 `advance_day` 自动存档即此语义，槽 0 即 `-AUTOSAVE-` 行。
- **读档**：控制器 `+0x10`（目标）= 2 的分支 `0x40856A`（RVA `0x856A`）：置屏模式 2（`0x408578`）、初始化视图、把记录 `[+0x14]` 拷回活块并恢复资源；标题「继续」与游戏 DATA 屏的读档共用该分支。

### 4. 移植契约与交付桥（save 步）

- **交付桥（端口裁决，README 记为已知差异）**：原生命令条只在剧本空闲（`0xC4BDF58 == 0`）且门 `0xC4BDF78 == 1` 时绘制（`0x42E23D`/`0x42E244`），而引子页界（记录 VA `0x488AC0` kind `0x16`）交页调度 `0x431BBD` 装载表 VA `0x488EC8`（同处清屏态 0、悬停 0），其后的 prologue 记录流（kind 1/0/2/0x16 长链，VA `0x488EC8`–`0x4893F0` 至少 56 条）仍是 `dialogue-sequencing` 的 Open。为让交付 save 步在引子首行后可达存读屏，端口在 `Screen::Game` 每帧绘制命令条（HUD → 对话行 → 命令条），即**放宽上述两个原生门**；地图底图 `0x42D890` 未移植仍具名 Open；输入优先级定为命令条/DATA 屏先于对话推进（命中 UI 的点击不消费对话行）。`dialogue-sequencing` 落地后恢复门控并删除桥（README/验证节写明）。
- **交付坐标**：逻辑 1280×720 → 设备 2400×1080 按既有步进实测映射（`x×1.875, y×1.5`；`enter` 步 1740,357 ≡ 逻辑 928,238）。命令条 item 4 中心 (1207,443) → 设备 (2263,664)；DATA 行 i 中心 y=289.5+120i；行选中后底部动作钮 j 中心 (573+205j, 605) → 设备 (1074.4+384.4j, 907.5)；确认钮 j 中心 (880+105j, 选中行 y) → 设备 x 1650+196.9j；删除条设备 x 1956..2019；关闭钮 (1965,175)；滚动条 x 2057..2121。`save` 步由 observe 改为 tap (2263,664) 后观察存读屏（交付表在实施叶回填）。
- **快捷存读**：原生无（§1），`quicksave`/`quickload` 不自造按键；两交付步按 DATA 屏的槽写/读映射并在交付表具名（或按不适用具名 skip）。
- **规模与拆分**：本叶 M = 命令条 S + 游戏屏态 S + DATA 屏模型/交互 M + 槽持久化 S；若实施超过 M，按 08.16a（命令条 + DATA 屏壳）/08.16b（槽写/读/删 + `system.dat[0]` 语义）拆。

### 5. 与现有 crate 的缺口（file:line 实测于 `/tmp/wt-pasture`）

| 能力 | 已有 | 缺 |
|---|---|---|
| 游戏屏 | `adapter.rs:298` `Screens`（Boot/Title/Game）、`adapter.rs:498` `step_inner` 的 Game 臂只绘 HUD+对话行 | 游戏屏态 `0xC4BDF5C`（0/0x14）、命令条对象/命中/item→屏态路由、输入优先级 |
| 命令条 | 无 | `game.rs` 新 `CommandBar`（6 槽、悬停、段 6/7+i 绘制、item 4 入口） |
| DATA 屏 | `title.rs:356` `SlotList`（标题读档列表、`title.rs:407` 行点击即命令）、`save.rs:339` `write_slot`/`save.rs:353` `read_slot` | 共用 `DataScreen`（方向 0/1、top/滚轮/滚动条、行悬停/选中、三动作钮、两钮确认、删除条、关闭/返回钮、对话框态） |
| 槽持久化 | `SaveBlob`/`Mount::Save`、`save.rs:272` `slot_day`、`save.rs:339` `write_slot` | `system.dat[0]` = 最后槽/删除置 −1 的字节保真写、`clear_slot`、`load_slot`（记录→活块） |
| 自动存档 | `rules.rs:740` `advance_day` 自动存档槽（08.8.1） | 与 DATA 行 0 的展示接线（`-AUTOSAVE-`） |
| 快捷存读 | 无 | 原生无（按键面零证据）；交付步映射 DATA 存/读 |

### 6. 未知项（不臆测，标条件）

- **命令条 i0–i3/i5 的屏名**：dispatch 只给出索引→屏态（4/5/6/7；i5 无动作），不命名其界面内容；i4 的图标 art 为 `pic\menu\map.tad` 段 11（= 7+4），语义仅由点击效果推定（DATA 存读屏），不补文字。
- **记录 `+0`（`%d` @ x=225）与 `+0x18`（`%d%%` @ x=370）字段语义未证**：列表不解释；实施叶可原样整数显示或具名 Open（不得赋予含义）。
- **DATA 屏 sys.tad/ward.tad 段映射与选中/对话框贴图**：`0x424270` 内段号 push 已列，逐段视觉对应留实施叶按 RVA 核对；不臆测段号。
- **`0x488EC8` 之后的 prologue 流**（页调度大 switch 的其余键与场景命令）仍属 `dialogue-sequencing` 的 Open，不属本叶。
- **0x42A0D0 的 item i0–i3 分支行为**（states 4/5/6/7 的对象初始化）不在本叶展开，触达即具名失败。

### 三锚（08.16，冻结）

- α⁺：`pasture_game_menu_opens_save_screen`；α⁻：`pasture_game_menu_unknown_item_fails_by_name`；αᶜ：`crates/crysirror-pasture/src/title.rs#SlotList`（经 `CLOSURE_EXTRA_ROOTS=/tmp/wt-pasture`；落码后以 `src/game.rs#CommandBar`/`src/title.rs#DataScreen` 为实施叶入口，closure 按开放叶具名红）。
- 另五点：`pasture_data_screen_save_slot_roundtrips`（正锚族）、`pasture_data_screen_confirm_required_for_occupied`、`pasture_data_screen_delete_clears_slot`、`pasture_data_screen_top_clamps_to_sixteen`、`pasture_save_system_slot_word_tracks_write`；皆随叶行命令逐名核对。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 逻辑移植 vs 放弃 | 逻辑移植（S8 owner 裁决「NekoPack都需要独立完成接入」）；分母完整清点、实现按 ≤ M 分批、未实现行具名 `Open` | 平台闭包仅 3.0%，没有可抽取的小引擎核，体量即游戏本身；静态足以恢复行为对等（数值门限/分派/逐屏流程皆为普通 `cmp`/`call`，资源/音频/文本契约已确证）；先例 `crysirror-cm3d2`/`crysirror-amanatsu` 同形态 | 放弃（S8 前的移出裁决已被撤回）；「VM 适配」——对象不存在（无脚本载体）；一次变更内闭合全部 ≈20 M + 3 L——违 R34 麻雀先行，走 D6 拆分 |
| 文本表来源 | **运行期从用户安装的 `game.exe` 只读重建**：`text::verify_pool_identity` 先核摘要，`text::scan_pool` 扫 `.rdata` + `.trstr` 得 `TextTable`，代码以 RVA 派生的稳定 id 引用段；仓内零文本、零派生数据文件 | 文本池与 RVA 表皆绑定单一摘要，运行期读同一权威即无第二真相；上游 PR 仅含代码，可复现构建；汉化段（`.trstr`）是用户数据，CrySirror 规则「No game data or translation text is distributed」；只读字节 ⊘ 执行，不越静态分析边界 | 构建期提取入适配器数据文件——即使 gitignore，构建不可从仓复现，且派生文件一旦误提交即分发游戏文本；手工把 UI 字面量写进 Rust 源——同属文本入仓（以 `test_sources_embed_no_game_text` 与评审「短摘录只入文档」守住） |
| exe 身份判定 | launch 探测对 `game.exe` 全文 SHA-256，等于 `9c5f86d6…4bd5da67` 方认 profile；布局全中而摘要不符 → 具名失败 | 无 `VS_VERSIONINFO`、无导出目录，摘要是唯一身份；RVA 表绑定摘要，换构建复用即错 | 以 PE 时间戳/节尺寸判定（cmvs 先例）——本样本无版本资源且汉化补丁可改时间戳；宽松识别后运行期再失败——违背「未知适配器可见失败」，把失败推到离用户更远处 |
| 存档格式复刻范围 | `system.dat`（261 × u32）字节级读写保真 + 原生导入/导出；`save.dat`（65,016 B 无名字段转储）不复刻写入、导入返回具名 `Open`；移植侧状态走版本化 CrySirror 快照，只写 `Mount::Save` | `system.dat` 布局完全确证（整除、值域、读写长度 `0x414`）；`save.dat` 文件自身不携带字段语义，逐字段重建前承诺读取即编造；探针 §4.5 明示留开 | 两件皆复刻字节级——`save.dat` 需先完成记录布局重建（L 级行为的附属工作量），阻塞格式层交付；两件皆不复刻——`system.dat` 已知而不做是无谓缺口 |
| 渲染路径映射 | 精灵/背景 → 共享图像资源 + `Command::PutVisual`（乘色即像素着色器语义）；文本 → `layout`/`font_library`；2D 直通、无投影、无私有着色器 | 像素着色器仅 `color * Texture.Sample`，顶点着色器直通且热度着色被覆盖（原生无效代码）；adopt 契约「不私有化通用图像/文本/合成机制」；F1 要求共享 crate 零改动 | 以 WGSL 重写两个 HLSL 入 `crysirror-shaders`——越 T 且所写即已有共享能力的子集；上传原生合成画面——ENGINE_ONBOARDING 明禁 |
| `.tad` 解码位置 | 本 crate `image::decode_tad`（容器层），像素解码走共享 `decode_standard` | 容器为 Prison 专有封装，内含标准 PNG；T 禁改共享 crate | 加入 `crysirror-formats-arc` 共享注册表——越 T，须 ADR 0105，列为上游后续候选 |
| 可写命名空间载体 | `HostServices::storage(ClientId)` + `write_atomic`（`crysirror-core::service`） | 探针文所引 `crysirror-castorage` 仓内不存在（核对 ⊢）；`ClientStorage` 已提供客户端作用域的 Save/Cache 根 | 沿探针文写 `crysirror-castorage`——引用不存在的 crate |
| 行为清单真源 | `rules::BEHAVIOURS` 常量表为唯一真源，`docs/native-api/prison.md` §4 由测试核对一致性 | 单一真相；清单完备性可机判（`test_behaviour_inventory_covers_all_profile_rows`） | 文档手抄两份——第二真相 |
| 热度着色（`RedLevel`/`BlueLevel`） | 不复刻 | 原生顶点着色器内结果被 `output.color = input.color` 覆盖，从未生效（安装内原文 ⊢） | 复刻——实现原生不存在的行为 |
| 真实数据验证形态 | `examples/prison_extract.rs` 以 `PRISON_GAME_DIR` 门控（未设即具名报错），证据记 `docs/validation/prison.md` | 游戏数据不可入仓；沿 `ws2_census.rs`/`aoi_census.rs` 先例 | 入仓 fixture——违反不分发游戏数据 |
| 游戏内存档入口 | 命令条 item 4（index 4）→ 屏态 `0x14`；DATA 屏方向 `+0`：0=存档（游戏入口）1=读档（标题入口），标题与游戏共用一台 | 原生唯一入口（`0x42A2B8`；`0x44400E` 与 `0x42A2C2` 两个方向写点）；无按键快捷（§08.16.1）；共用屏避免第二套槽交互 | 自造快捷键/暂停菜单——无字节证据；另建游戏专用存读屏——第二真相 |
| 命令条在对话页可见（交付桥） | 放宽 `0xC4BDF78==1` 与 `0xC4BDF58==0` 两个原生门，README 记已知差异，`dialogue-sequencing` 落地后恢复 | save 步在引子首行后须见存读入口；原生门在页界后仍关闭（prologue 为 Open），不改桥则交付不可达 | 立即实现 prologue（L，越本叶）；把 save 步改为等待整段 prologue（无静态终点，不可验收） |
| 槽删除与 `system.dat[0]` | 复刻 `0x430B60` 清记录 + `system.dat[0]`=最后槽/删除置 −1；写槽同语义（`0x430B07`/`0x4310BE`） | 字节保真；`system.dat` 是原生唯一可变元数据，写槽函数把槽号写进其首字 | 忽略 `system.dat[0]`——原生写出后的字节不可复现；把最后槽放进 SaveBlob 头——第二真相 |

## 08.17 DATA 屏方向切换（2026-12-07）

交付阻断 08.17（15 项口径的 load 缺口；W5-PAS6 记「DATA 屏无方向切换输入面」）的设计证据。取证形态：只读 `game.exe` 字节 + `objdump -d`（LLVM，PE32 i386，926,720 B），⊘ 执行。08.16 起 UI 引用为 VA（= RVA + 0x400000）、模块表为 RVA；本节逐处标注。方向字段 = DATA 对象 VA `0xC4BDE84` 的 `+0`（RVA 0x84BDE84，落在 `.data` 虚拟区 RVA 0x7A000–0xC0CF618 的 BSS 尾部——该节原始仅 0x41A00 B，对象初值 0）。

### 1. 方向字段的写入点全集（⊢ 实测）

- **文件级引用恰 7 处**（`objdump -d game.exe | grep c4bde84` 逐行核对；全文件字节计数同 7，`.data/.rdata/.trstr` 无对象指针副本）：
  - 写点 2：`0x44400E` `movl %edi,0xC4BDE84`——标题项 1 分派（`0x443FFF` `cmpl $0x1,%edi` 成立，故写 1 = Load；同块 `0x444004` 置标题菜单态 2）；`0x42A2C2` `movl $0x0,0xC4BDE84`——命令条 item 4（`0x42A2B8` `movl $0x14,0x4(%esi)` 置游戏屏态 DATA，同块 `0x42A2C2`–`0x42A324` 清方向与 DATA 对象其余字）。
  - 读点 1：`0x423A2D` `cmpl $0x1,0xC4BDE84`——更新体唯一的语义门：Load 方向下空档点击忽略（`0x423A2D`–`0x423A38`），Save 方向空档点击进取档确认（态 4，`0x423A9C`–`0x423AC4`；自动槽空档除外）。
  - 传参 4：`0x42B551`（游戏更新分派 `jmp 0x423890`）、`0x42E942`（游戏绘制分派 `call 0x424270`）、`0x4441C7`（标题输入 `call 0x423890`）、`0x444716`（标题绘制 `call 0x424270`），皆 `movl $0xC4BDE84,%ecx`；更新体 0x4238B8、绘制体 0x424296 立即覆写 ecx，无经 `[ecx]` 的间接读写。
- **调用链闭合**：`0x423890` 的直接调用者仅 `0x42B557`（游戏分派）与 `0x4441CC`（标题输入）；`0x424270` 仅 `0x42E947`（游戏绘制分派）与 `0x44471B`（标题绘制）。更新体被调函数（`0x406E60` wav 解析、`0x406FD0` 播放、`0x430A90` 写槽、`0x430B60` 清槽、`0x44C0DC` `wsprintfW`）对方向字段零引用（上句 7 处即全集）。
- **屏内切换不存在**：绘制体 `0x424270`–`0x425B20` 对方向字段零引用（`grep -c` = 0），两个方向绘制同一帧——窗口标题 `pushl 0x4a34ac`（悬停标签表 `0x4a348c` 的 id 5 项，指针 VA `0x475190`「数据」），行标签 `DATA  %d`/`-AUTOSAVE-`，动作/提示/确认标签取表 `0x4a2eac`（`0x4247D8`/`0x425708`）。无 SAVE/LOAD 标签页、无页号或按下态字段可切方向。
- **键盘不映射方向**：更新体输入面只读指针浮点 `0x4a3fe8/ec` 与鼠标字节 `0x4a3ff1`（左按）、`0x4a3ff2`（右按）、`0x4a3ff4`（左持）、`0x4a3ff7/8`（滚轮上/下）；键闩 `0x4a3d88–8d`、`0x4a3e88–8d` 零引用（WndProc `0x4448A0` 只记录 Shift/Ctrl/Alt，VK 0x10/0x11/0x12、物理 0xA0–0xA5，`0x444A1A`–`0x444B9D`）。逐帧轮询 `0x425BC1/0x425BF9/0x425C2A` 只 push VK 1/2/4（鼠标左/右/中；IAT `0x44C0CC` = `GetAsyncKeyState`），`WM_MOUSEWHEEL`（0x20A，`0x444C89`）只写滚轮字节。
- **游戏内 DATA 屏唯一入口**：全 `.text` 把 `0x14` 写入 `[reg+4]` 的指令仅 `0x42A2B8` 一处 → 游戏内方向恒为 Save；Load 方向唯一入口是标题项 1。

### 2. load 可达性（⊢ 实测，修正「load 仅 title 可达」）

- 方向字段不门控读档：占用行的三动作初值 `0xC4BDE8C/90/94` 中 `0x423AED` `movl $0x2,0xC4BDE90`（读档）**无条件**；仅存档动作 `0x423AD4`–`0x423AE8` 依赖 `0xC4BC2EC==2`（游戏模式）且非自动槽（`0x423AD2` 的 `test edx,edx`）。
- 读档确认（态 6）`0x423F3C`–`0x423F56` 写控制器 `+4`=2（状态）、`+0x10`=2（目标）、`+0x14`=选中记录号，`0x40856A` 分支把记录拷回活块并进游戏（与标题读档共用）。
- 结论：游戏内 load 路径 = 命令条槽 4（`0x42A2B8`）→ DATA 屏（Save 方向）→ 点占用行（行带 x∈[204,1076]、y=193+80i±40）→ 动作钮 j=1（读档，中心 `0x476ECC`=563 + `0x476CF8`=205 → (768,605)）→ 确认钮 j=0（是，中心 `0x476FE0`=880 + `0x476C3C`=105 → (880, 行 y)）。方向字段全程不写、不切换。
- 前置条件：占用行须日字 > 0（记录 `+8`；空档在 Save 方向点击走存档确认，自动槽空档点击只启关闭，`0x423AB6`）。交付 load 步因此要求 save 步真正写槽（§3 选项 A）。

### 3. adopt 方案与 15 项口径选项（交 Ω 裁决）

- 移植维持现状：`DataDirection::{Save,Load}` 仅在入口构造（标题项 1 / 命令条 item 4），屏内无切换件；⊘ 发明标签页或快捷键（非目标）。本节不立实现叶：原生不存在切换件。
- 现状差距（`/tmp/wt-pasture` 实测）：适配器已具备游戏内读档——占用行 `actions[1]=2` 方向无关（`title.rs:888–895`）、`route_game_ui` 分发 `DataOutcome::Load`（`adapter.rs:863–865`）、`load_into_game` 执行 `0x40856A` 语义（`adapter.rs:962–979`）；`tests/game.rs::pasture_data_screen_save_slot_roundtrips` 已在 Save 方向走通「占用行 → 读档 → 确认 → Load」（集成树 `c2a812f9` 复跑 ok）。缺口不在适配器，在交付步骤脚本：save 步当前只观察 DATA 屏出现（W5-PAS6），未写槽；load 步无占用行可读，且可观察量不可能来自「方向切换」。
- 选项：
  - **A（建议）**：save 步补「选中行 → 存档钮 j=0（中心 (563,605)）→ 确认 j=0（中心 (880, 行 y)）」真正写槽；load 步开 DATA → 点同槽行 → 读档钮 j=1 → 确认 j=0；可观察量 = 态 6 提示（标签 id 6「要读取数据吗？」）出现、确认后回到游戏屏。坐标全为实测逻辑值；设备映射按该轮 save 步同法换算（08.16 §4 的 `573` 笔误已由 `0x476ECC`=563 修正）。
  - **B**：load 步折返标题项 1（Load 方向）读档。与固定步序冲突（回标题为后续 `return_title` 步），且原生游戏内已可达，不采用。
  - **C**：具名 skip「无方向切换输入面」。与 §2 证据矛盾（读档动作方向无关），不采用。
- 伪事实勘误（登记待裁，不改旧行）：W5-PAS6 的「游戏内入口固定 Save 方向，方向/标签页 UI 未冻结」——方向固定属实，但 load 不需要方向切换；08.16 §2 已记「读档/删除与方向无关」。

### 4. 失败可见策略

- 无屏内方向切换：交付脚本或未来 UI 若请求「切换方向」，一律具名失败并指向本节（⊘ 静默改写 `0xC4BDE84`）。
- 方向字只接受 0/1（`DataDirection::native`）；越界值（快照/导入）按具名 `Open`，不猜。
- 标题方向出现 Save 结果已具名失败（`route_title_data` 的 bail）；游戏方向确认空档读档已具名失败（`load_into_game` 的 bail）。
- Load 方向空档点击忽略是原生语义，保留（`title.rs:881–885`）；⊘ 改写成存档。
- 未知键映射继续由 `input.rs` 具名失败（08.5 语义）；⊘ 以 F5/F9/ESC 自造 load 键。

### 5. 证据复跑命令

```
EXE="$HOME/Downloads/cabi-被隔离的人们-解压/M/07/game.exe"
objdump -d "$EXE" | grep -c 'c4bde84'                                  # 7：2 写 / 1 读 / 4 传参
objdump -d "$EXE" | grep 'c4bde84'
python3 -c "b=open('$EXE','rb').read(); print(b.count(bytes.fromhex('84 de 4b 0c')))"   # 7：数据节无指针副本
objdump -d --start-address=0x423890 --stop-address=0x424263 "$EXE" | grep -cE '4a3d|4a3e[0-9a-f]{2}'   # 0：键闩不入更新体
objdump -d --start-address=0x423890 --stop-address=0x424263 "$EXE" | grep -oE '0x4a3ff[0-9a-f]' | sort | uniq -c
objdump -d --start-address=0x424270 --stop-address=0x425b20 "$EXE" | grep -c 'c4bde84'  # 0：方向不入绘制
objdump -d --start-address=0x424270 --stop-address=0x425b20 "$EXE" | grep -E '4a2eac|4a34ac'
objdump -d "$EXE" | grep -E 'movl\s+\$0x14, 0x4\(%e..\)'               # 仅 42a2b8：游戏内 DATA 唯一入口
objdump -d --start-address=0x423aed --stop-address=0x423b01 "$EXE"     # 读档动作无条件（0xC4BDE90=2）
cd /tmp/wt-integration && cargo test -p crysirror-pasture --release --test game 2>&1 | tee /tmp/p2a-pri-game17.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-game17.log && grep -qE '^test pasture_data_screen_save_slot_roundtrips \.\.\. ok' /tmp/p2a-pri-game17.log && grep -qE '^test pasture_game_menu_opens_save_screen \.\.\. ok' /tmp/p2a-pri-game17.log && cargo test -p crysirror-pasture --release --test title 2>&1 | tee /tmp/p2a-pri-title17.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-title17.log && grep -qE '^test pasture_save_slot_list_roundtrips \.\.\. ok' /tmp/p2a-pri-title17.log && git -C /tmp/wt-integration diff --quiet fork-main-integration...HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc
```

## 08.18 dialogue-sequencing 页面调度与场景命令流（2026-12-07）

交付阻断 08.18（W5-PAS8 诊断轮：load 确认后适配器具名停点 `dialogue-sequencing` @ RVA 0x42c9f）的设计证据。取证形态：只读 `game.exe` 字节 + `objdump -d`（LLVM，PE32 i386，926,720 B）与 `.data` 记录直读，⊘ 执行。代码地址用 RVA；`.data`/`.rdata` 表与记录用 VA（= RVA + 0x400000），逐处标注。本轮不改 08.15/08.16/08.17 旧行，勘误在本节登记。

### 1. 原生语义（⊢ 实测）

**页面边界**（游戏体 0x2F7A0 内，RVA 0x38ED6–0x38F7C）：

- 行读取：索引 `eax=[obj+0x3C]`、页基 `edx=[obj+0x0C]`、`ebx=3*索引`（×8 = 24 B）（RVA 0x38ED6–0x38EDC）；行文本 `[页基+索引*0x18+0x14]` → `[obj+0x14]`（RVA 0x38EDF–0x38EE3）。
- 打字机：已揭示 `<` 行长则 +1（RVA 0x38F07）；Ctrl 键起字节 `0x4A3D8A/0x4A3D8B` 把已揭示补到行长（RVA 0x38F0B–0x38F3F；两字节由 WndProc `WM_KEYUP` 分支 RVA 0x44B4D/0x44B69 置 1）。
- 确认：键起字节、左按字节 `0x4A3FF1`、键闩 `0x4A3DF5` 任一非零（RVA 0x38F47–0x38F69）。
- 页界判定：`cmp dword [页基+索引*0x18+0x18], 0x16`（RVA 0x38F6F）成立 → `ecx=obj; call 0x315A0`（RVA 0x38F7C）；否则索引 +1、已揭示清零（RVA 0x38FF7–0x39020）。
- 同一「边界 → 调度器」形另有四处：RVA 0x1EA11/0x1EA1A（脚本体 0x1E930）、0x1ED1A/0x1ED22（脚本体 0x1ECxx）；定时调用 RVA 0x1EB2E（淡变计数 `+0xF0` 到 25，无页界）；场景体调用 RVA 0x3CBFD（页基 0x48EFB8/0x4918C8/0x491268/0x493DA0/0x496758/0x499398，动画终了）。五处共同结构：`ecx = 脚本对象 VA 0xC4CF388`，无其他实参。

**页面调度器 0x315A0（RVA）**：

- 入口：`mov ecx→ebx`；`0xC4BDF58 = 0`（脚本态清空闲）；键 `edx = [obj+0x0C]`（当前页基）。
- 分派：RVA 0x315C6–0x35D09 共 203 条 `cmpl $<页基 VA>, %edx`（函数下界 RVA 0x315A0，下一函数 prologue RVA 0x36BD0）；其后 RVA 0x35F1A 起是按 `[obj+0x0C]` 的逐页后处理链（0x48BE98 等），未命中即返回。
- 键 0x488A78（引子）：`push 7` 播 se 7（RVA 0x315CE）；`0xC4BDF6C = 1`、`0x7190(0xC4BDFE4)` 清效果对象、`0xC4BDFFC = 1`、坐标 `0xC4BDFE4/E8 = 440.0/510.0`、`0xC4BDFF4 = 1.0`（RVA 0x315F5–0x31629）。
- 键 0x488AD8：`push 0x488EC8; ecx = 0xC4CF388; call 0x431120`（RVA 0x31BBD–0x31BCF），随后 `0xC4BDF5C = 0`、`0xC4BDF88 = 0`。
- 键 0x488EC8：`0xC4BDF6C = 0x10`、坐标 `0xC4BE034/030 = 299.0/1207.0`、`0xC4BE048 = 1`、`0xC4BE050 = 0xFF`、`0xC4BE03C = 1.0`（RVA 0x31BED–0x31C37）。
- 其它已见写点：装载 `0x431120`（0x488D18 @ 0x31636、0x4894F8 @ 0x319F3、0x488EC8 @ 0x31BCF、0x48AAA0 @ 0x31D81、0x4899C0 @ 0x31E06、0x48A9F8 @ 0x31E52 …）；屏态 `0xC4BDF5C`、过渡字 `0xC4BDF6C`（0..0x12）、屏控坐标 `0xC4BE030/34/48/50/3C`、角色位 `0xC4BCF38/0xC4BCF8C/0xC4BCFC4` 等。逐键语义未全解 ❓。
- 装载器 0x431120：`0xC4BDF58 = 1`；对象 `+0x00/+0x04/+0x08/+0x10..+0x3C` 清零、`+0x0C = 表 VA`、`+0x40` 子对象清、`+0x50 = 1.0`、`+0x90/+0x98/+0x9C/+0xA0/+0xB0..+0xC0` 清零、`+0x94 = 1`（RVA 0x31128–0x311A5）。装载后行索引/已揭示均为 0。

**场景命令流记录形态**（24 B 步长；索引 scale `3*8` 见 RVA 0x38D9C/0x38DA2）：

| 偏移 | 字段 | 证据 |
|---|---|---|
| +0x00 | kind | 0 文本行、1 名记录、2 命令、0x0C/0x0D 命令、6–9 选项、0x16 页界（见下） |
| +0x04 | arg | kind 2/0x0D 的整数/指针参（kind 2 消费 RVA 0x1EB4B–0x1EB5C；kind 0x0D 消费 RVA 0x3761B–0x37686） |
| +0x0C | voice | `<=0` 静默，−101 哨兵（08.15）；播放 `sound\voice\%d.wav` |
| +0x10 | name/aux | kind 1 的名 VA；消费入 `obj+0x10`（RVA 0x1E953–0x1E95B） |
| +0x14 | text/label | kind 0 的池段 VA（id = VA−0x400000）；kind 6–9 的首标签指针 |
| 选项标签 | +0x14/+0x2C/+0x44/+0x5C/+0x74 | kind 6/7/8/9 = 2/3/4/5 项（RVA 0x387DE–0x390C8；循环界 2 @ RVA 0x387B6） |

- kind 1 = **名记录**（不是抽象场景命令）：名指针实测 `0x452424`="我"、`0x44D7AC`="千寻"、`0x44D888`="村上"（VA，均为 `.rdata` NUL 结尾 UTF-16 运行）；`我` 为单字，**低于 `text.rs` 池扫描的 ≥2 字门槛**，不会出现在 3,642 段表里——端口必须按指针直读该运行（同一 `is_text_unit` 谓词），⊘ 假定池 id。`0x45241C`="？？？" 是信赖度体静态字面（RVA 0x42C75），不是记录名指针。
- kind 0x00 文本行：文本绘制体 RVA 0x1ED90 读 `0xC4CF39C`（行）与 `0xC4CF398`（名），两遍盒（行白 `(122,544,1080,40)`/影 `(120,542)`；名白 `(232,672,1000,40)`/影 `(230,670)`），28 px、白/黑（盒与色 RVAs 0x77DB0/0x77DA0/0x77D90/0x77D80/0x77E10/0x77E40）。
- kind 2：+0x04 → `obj+0x30`、索引 +1（RVA 0x1EB4B–0x1EB5C）；实测值 1/5/6/7/0xB/−1/−11；语义 ❓。
- kind 0x0C：索引 +1、`obj+8 = 1`（RVA 0x1E961–0x1E96F）；+0x04 在该路径被忽略；语义 ❓。
- kind 0x0D：+0x04 → `obj+0xA8` 并 `call 0x3FAC0`（RVA 0x3761B–0x37686）；疑为 CG/画面命令 ❓。
- kind 0x16：页界。
- 其余 kind（3–5、0x0A/0x0B/0x0E/0x0F）在 `.data` 出现（普查），无已恢复处理体 → 具名失败。
- `.data` 近似普查（RVA 0x87C38 起 24 B 步长至文件载入末 0xBBA00）：kind 0 6,320；1 1,147；2 406；6 78；7 42；8 6；9 12；0x0C 39；0x0D 3；0x16 281（≈页界记录数；跨页基对齐差异未消除 ❓）。

**首场景链（⊢）**：

- 页 0x488A78：记录 `0x088A78` kind 1 名"我"、`0x088A90` kind 0 段 0x56E48、`0x088AA8` kind 0 段 0x56E80、`0x088AC0` kind 0x16。页界键 = 页基 0x488A78 → 上列引子分支。
- 页 0x488AD8：`0x088AD8` kind 1 名"我"、`0x088AF0` kind 0 段 0x5874C、`0x088B08` kind 0x16；页界键 = 0x488AD8 → 装载 0x488EC8。
- 页 0x488EC8：`0x088EC8` kind 1 名"我"、四行段 0x58784/0x587C4/0x58800/0x58834、`0x088F40` kind 0x16；页界键 = 0x488EC8 → 过渡字 0x10。
- 链内页基不恒为 kind 1：`0x088E38` 是 kind 0（文本指针 `0xC4F7150` 在 BSS 运行期缓冲，池外，须具名失败）；`0x088F58` 是 kind 2。页基由装载器 `[obj+0x0C]` 决定，不由「页界后记录的 kind」决定。
- `0x488AD8` 的装载点静态仅见 RVA 0x1B92F/0x1BA5C 两处（函数 0x1B290 的六项命中面，门 `0xC4BC338==1 ∧ 0xC4BDF6C==0xF`）；从引子分支（过渡字 1）到该门的会话回路未全证 ❓，08.18b 不以「页界后记录自动成页」补洞。

**勘误（登记待裁，不改旧行）**：

- 现有停点文案「页面边界把场景记录 0x00088ad8 交给页调度器」是端口自述，不是原生形：原生边界只以 `ecx=obj` 调 0x315A0，键是**当前页基** `[obj+0x0C]`（引子边界为 0x488A78）；0x488AD8 是页界后的下一记录候选，不是实参。
- 行为清单 `dialogue-sequencing` 的 RVA 0x42C9F 是探针文本密度锚：落在信赖度/患者卡绘制体（prologue RVA 0x41D7C；`pic\menu\map.tad` 对象 VA 0x4AAE40；患者记录 `0xC4BC620` 起 160 B 步长；2×3 循环 RVA 0x42C86/0x42C93）内部，既不是函数入口也无 0x315A0 调用。实施叶须把该行 RVA 改为 0x315A0（调度器）或 0x38F6F（边界），并同步 `docs/native-api/pasture.md` §4 与 `test_behaviour_inventory_covers_all_profile_rows`。
- `ScriptPage::rebuild` 现强制「页界后记录 kind 1」；首链反例 0x488E38（kind 0）与 0x488F58（kind 2）证明该不变量只对引子页成立，08.18a 放宽为「下一基候选」。

### 2. adopt 方案（08.18a/08.18b，冻结）

- **记录解码（08.18a）**：`story.rs` 的 `PageStep` 扩为 `Speaker { name_va }` / `TextLine { segment, voice }` / `Command { kind, arg }` / `Choice { kind, labels }` / `PageBoundary`；`ScriptPage::rebuild` 从任意基记录起、24 B 步进、页界必需（上限沿用 64；整链上限须证据）、文本/标签指针必须落在 `.rdata`/`.trstr` 且逐 unit 过 `is_text_unit`；名指针按同一谓词直读（⊘ 建第二表、⊘ 入仓、⊘ 依赖单字池段）。产物只有 kind/voice/arg/segment/name_va，⊘ 内嵌文本。
- **调度接线（08.18b）**：`story.rs` 新 `PageScheduler`——纯数据行表 `{page_rva, effect, next_page: Option<u32>, script_state}`；`dispatch` 键 = `[obj+0x0C]`；首批行 = 0x488A78（se 7 + overlay/过渡 1）、0x488AD8（next 0x488EC8）、0x488EC8（过渡 0x10）；未列键 → 具名 `Open` 携 page_rva 与页界记录 RVA。`Story::advance_line` 在页界调 `dispatch`：`NextPage(rva)` → 以同一 `game.exe` 字节 `ScriptPage::rebuild` 重开并呈现首行；`SceneEnd` → 清 `Story::script`（页结束，回地图/命令条）；`EffectOnly` → 记录状态并结束页。⊘ 把页界后记录直接当页。
- **绘制**：`render.rs::NativeDraw::DialogueLine` 增 `speaker: Option<&'a str>`，名盒/影盒按 §1，复用 `prepare_text`/`wrap_fixed_width`/`Visual::Text`；行盒不变。适配器 `draw_hud` 在行之外绘名。⊘ 私有渲染、⊘ 私有着色器、⊘ 上传原生合成画面。
- **输入**：`input.rs` 已有 `buttons::MOUSE_LEFT`/`buttons::CTRL`；`Story` 只接收「左键边沿」与「Ctrl 释放沿」（`prev CTRL && !now CTRL`，对齐 0x4A3D8A/8B 的键起语义）。整行呈现（打字机不移植，README 已知差异）。
- **门控与交付桥**：原生门 `0xC4BDF78==1 ∧ 0xC4BDF58==0`；门 1 由新游戏/续档置（RVA 0x83BB/0x85B2），脚本态由调度器清 0。页结束后按原生门绘条；页活跃期保留 08.16 交付桥（save 步在此期间点命令条），桥删除与交付步法重排同批（交付脚本为 Ω 面，不在本域 T）——README 具名该差异。
- **规模与拆分**：08.18a S/M（记录解码）；08.18b M（三键 + 接线 + 名绘制）；余 200 键是 L 余量，按页链增量，不并入本门。

### 3. 失败可见策略

- 未知 kind（3–5、0x0A/0x0B/0x0E/0x0F 等）→ `bail!("scene record {rva} kind {kind:#x} ...")`；⊘ 跳过。
- 文本/名指针出 `.rdata`/`.trstr`、含非 text unit、或指向 BSS 运行期缓冲（如 0x488E38 的 `0xC4F7150`）→ 具名失败携记录 RVA；⊘ 空串/跳过。
- 截断流（64 条内无页界）→ 具名失败（整链另设上限须证据）。
- 页界后的记录是可调度页基但行表未实现 → 具名 `Open` `dialogue-sequencing`，携 page_rva、页界记录 RVA 与下一记录 RVA；⊘ 把下一记录当调度参数（纠正现有文案）。
- 选项 kind 与标签数不符（6→2/7→3/8→4/9→5）或标签指针无效 → 具名失败。
- 页面结束且无下一页（如引子 0x488A78）是合法状态：回地图/命令条，不报错；只有交付步要求观察原生不存在的页推进时才具名 skip。
- ⊘ 为「让 load 步过」而静默改写 `[obj+0x0C]` 或跳过页界。

### 4. 与交付 15 项的关系

- **load**：解锁。页界不再抛 `dialogue-sequencing`；引子页界走调度器（0x488A78 → se/overlay/脚本态 0）回到游戏屏。
- **first_line**：增强。行长 + 名（232,672）两段都绘；名文本来自指针直读。
- **page**：结构性解锁。页界 → 调度器 → 0x488AD8→0x488EC8 装载可观察；0x488AD8 的触发回路未证 ❓，若交付步要求该页需后续页链叶。
- **choice**：08.18a 解码选项记录（6–9 = 2–5 项）；引子链不含 6–9，路径可达性取决于后续页 dispatch → 部分解锁。
- **skip**：Ctrl 释放沿映射整行呈现（原生 0x4A3D8A/8B），解锁。
- **backlog / auto**：未找到原生入口（无历史缓冲/自动模式字段证据）→ 保持具名 skip（❓ 不臆造）。
- **transition**：调度器写 `0xC4BDF6C` 0..0x12 与 `0xC4BE030/34` 双坐标；过渡渲染未恢复 → 只记录状态，步项仍 deferred。
- **config**：设定屏（RVA 0x2EC50）属别门 Open，不解锁。
- **quicksave/quickload**：原生无键（08.16），按 DATA 存/读映射或具名 skip；本门不改。
- **return_title**：load 通过后可观察；本门不新增回标题输入。
- **save**：页活跃期仍依赖交付桥（§2 门控）；桥删除随交付步法重排。

### 5. 证据复跑命令

```
EXE="$HOME/Downloads/cabi-被隔离的人们-解压/M/07/game.exe"
objdump -d "$EXE" | grep -c 'calll\s*0x4315a0'                       # 5：调度器调用点
objdump -d --start-address=0x438f5f --stop-address=0x438f85 "$EXE"   # 页界 cmp 0x16 / call 0x315a0
objdump -d --start-address=0x4315a0 --stop-address=0x4316e0 "$EXE"   # 入口 + 键 0x488a78
objdump -d --start-address=0x431bbd --stop-address=0x431c40 "$EXE"   # 键 0x488ad8 → 0x488ec8
objdump -d --start-address=0x431120 --stop-address=0x4311a8 "$EXE"   # 装载器
objdump -d --start-address=0x41e930 --stop-address=0x41e980 "$EXE"   # kind 1/0x0c 消费
objdump -d --start-address=0x41eb40 --stop-address=0x41eb70 "$EXE"   # kind 2 消费
objdump -d --start-address=0x442c40 --stop-address=0x442ca0 "$EXE"   # 0x42c9f 所在体（信赖度屏）
python3 - "$EXE" <<'PY'
import struct, sys
b = open(sys.argv[1], 'rb').read()
e = struct.unpack_from('<I', b, 0x3c)[0]
n = struct.unpack_from('<H', b, e + 6)[0]
o = e + 24 + struct.unpack_from('<H', b, e + 20)[0]
base = None
for i in range(n):
    vs, va, rs, rp = struct.unpack_from('<IIII', b, o + i * 40 + 8)
    if va <= 0x88a78 < va + max(vs, rs):
        base = rp + 0x88a78 - va
def u32(r): return struct.unpack_from('<I', b, base + r - 0x88a78)[0]
for r in range(0x88a78, 0x88b38, 0x18):
    print(hex(r), [hex(u32(r + d)) for d in (0, 4, 0xc, 0x10, 0x14)])
PY
cd /tmp/wt-integration && cargo test -p crysirror-pasture --release --test story 2>&1 | tee /tmp/p2a-pri-story18.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-story18.log && grep -qE '^test pasture_story_page_scene_record_fails_by_name \.\.\. ok' /tmp/p2a-pri-story18.log
```

## 08.19 Pasture 交付项矩阵（2026-12-07）

交付阻断 08.19（交付 15 项口径的余项：`quicksave`/`quickload`、`backlog`、`auto`、`skip`、`config`、`return_title`、`choice`、`page`、`transition`）的设计证据与结论。取证形态：只读 `game.exe` 字节 + `objdump -d`（LLVM，PE32 i386，926,720 B），⊘ 执行；结论由 `tests/game.rs` 的合成 fixture 钉住。代码地址为 objdump 地址（VA = RVA + 0x400000），本节 RVA 与 `crate::settings` 常量逐一对应；同表落 `docs/native-api/pasture.md` §12。

### 1. 九项矩阵（⊢ 实测）

| 项 | 结论 | 实现位置或 absence 证据 | 关键 RVA |
|---|---|---|---|
| quicksave / quickload | **absent**（原生无快捷键；交付步映射 DATA 屏存/读或按不适用具名 skip） | WndProc `0x4448a0` 只处理 Shift/Ctrl/Alt（VK `0x10`/`0x11`/`0x12`、物理 `0xA0`–`0xA5`）与 `WM_MOUSEWHEEL`（`0x20A`）；逐帧轮询 `0x425b20` 只读 VK `1`/`2`/`4`；全文无 F5/F9/ESC 分支或轮询站点（`input::POLL_SITES` 15 站点清单）；移植不加键，`quicksave`/`quickload` 走命令条槽 4（`0x42a2b8`）的 DATA 存/读 | `0x444a1a`–`0x444bb1`、`0x444c89`、`0x425bc1`/`0x425bf9`/`0x425c2a`、`0x42a2b8` |
| backlog | **absent**（无历史缓冲/回看） | 剧本对象 `0xC4CF388` 只携当前指针：名 `+0x10`、行 `+0x14`（写在 `0x43cb5f`）、选项标签 `+0x18`/`+0x1C`/`+0x20`/`+0x24`/`+0x28`；行指针字 `0xc4cf39c` 恰 8 处引用（1 写 7 读），无环形缓冲或追加；剧本体 `0x436bd0`–`0x439130` 不读滚轮字节、右键或其他键字节（滚轮读者只在 boot/DATA/ward/标题体） | `0xc4cf39c`、`0x43cb5f`、`0x436bd0`–`0x439130`、`0x4a3ff2`/`0x4a3ff7`/`0x4a3ff8` |
| auto | **absent**（无自动/计时推进） | 行推进仅确认掩码 `0x438f47`–`0x438f69`：Ctrl 键起字节 `0x4a3d8a`/`0x4a3d8b`、左按 `0x4a3ff1`、键闩 `0x4a3df5`；无模式字、计时器或逐拍计数，WndProc 无对应按键（同上两项） | `0x438f47`–`0x438f69`、`0x4a3d8a`/`0x4a3d8b`、`0x4a3ff1`、`0x4a3df5` |
| skip | **present, implemented**（08.18b 已接） | Ctrl 键起把已揭示字数补到行长（`0x438f0b`–`0x438f3f`），同字节亦为确认（`0x438f47`）；端口整行呈现，Ctrl 释放沿即确认（`adapter::Stage::poll_input`、`buttons::CTRL`） | `0x438f0b`–`0x438f3f`、`0x438f47` |
| config | **present, implemented**（本叶） | `src/settings.rs::{Settings, SettingsMode, SettingsUpdate, SettingsOutcome}`（`from_table`/`write_words`/`gain_milli`/`update`/`draw`/`track_value`）+ `adapter.rs` 接线（`Screens::settings`、`open_settings`/`close_settings`、`route_title_settings`、`apply_settings_update`/`apply_settings_gains`）；入口 = 命令条槽 5（第六臂 `cmp [esi+0x30],6` @ `0x42a340`，`0x42a3aa` 存屏态 `0x15`，清 `0x4c` 字节块 `0x42a38d`–`0x42a3d0`）与标题项 3（菜单态 4 @ `0x444095`）；五字 = `system.dat` 槽 1 两态（`0xc4ceaa4`）与槽 2–4 音量（`0xc4ceaa8`，0..=100、重置 `0x50`=80）；增益 = 六通道对象 `0xc4bbe00[0..6]` 的 `+0x30` 上 `value/100`（`0x2efff`/`0x2f02e`）；值文本站点 `0x30635`（`render.rs` 的 `DATA_TEXT_SITES` 增 `settings-volume-value`）。持久化差异：原生整写 `system\system.dat` 1,044 B，端口留活 `SystemTable`（快照携带）、⊘ 写资产挂载 | `0x42ec50`/`0x42f7a0`、`0x42a340`/`0x42a3aa`、`0x444095`、`0xc4ceaa4`/`0xc4ceaa8`、`0x2f3c2`、`0x2efff`/`0x2f02e`、`0x2ed6f`–`0x2ed91`、`0x30635` |
| return_title | **present, implemented**（本叶） | `SettingsOutcome::ReturnTitle` → `Story::new` + `Screens::enter_title`（同清 DATA/设定屏）。原生：游戏内底右钮（仅模式 2 `cmpl $2, 0xc4bc2ec` @ `0x2f2ee`；arm 确认字 `0xc4bdf4c` @ `0x2f61c`）→ 左钮确认（`0x2f4e1`–`0x2f4f9`：控制器状态 2 `0xc4bc2e4`、目的地 0 `0xc4bc2f0`）→ 控制器过淡变切换（`0x40818f`–`0x408206`：屏模式 1、清剧本态与标题对象）；另有剧本化结局路径（游戏屏态 `0x12`，淡变 `0x42b6dc`–`0x42b74c`）在未恢复场景流内。原生黑场淡变 = deferred transition render（README 已知差异） | `0x2f2ee`、`0x2f61c`、`0x2f4e1`–`0x2f4f9`、`0x40818f`–`0x408206`、`0x42b6dc`–`0x42b74c` |
| choice | **present, partially implemented**（08.18a 解码；逐页动作表 Open） | kind 6–9 = 2–5 标签记录（`story.rs::PageStep::Choice`，08.18a）；命中环 `0x4387de`（kind 7）/`0x438c31`（kind 9）：`x ∈ [287.5, 992.5]`、行 `y = 160 + 90i ± 35`、1 基悬停写 `obj+0x8c`、逐项经硬编码逐页动作（`0x4897b0`、`0x48ade8`、`0x48b2b0`、`0x488100`、`0x48fe70`、`0x48ff90`、`0x492348`、`0x494bc8`、`0x493f50`、`0x496380`、`0x49d010`、`0x49f788` —— 装载另一页或控制器目的地）；逐页动作表未恢复且引子链无 6–9 记录 → choice 步保持 `dialogue-sequencing` 具名 `Open`（携记录 RVA） | `0x4387de`/`0x438c31`、`0x76d94`/`0x477010`、`0x76c9c`/`0x76c14`/`0x76b64`、上述动作表 VA |
| page | **present, implemented**（08.18b） | 页界测试 `0x438f6f`（`cmp …,0x16`）以当前页基调页调度器 `0x4315a0`；装载页从同一字节重开（`story.rs::PageScheduler`/`ScriptPage::rebuild`）。无回页输入：剧本体不读滚轮/右键（backlog 行）；其余约 200 页基键保持 `dialogue-sequencing` 具名 `Open` | `0x438f6f`、`0x4315a0` |
| transition | **present, partially implemented**（状态记录；过渡渲染 deferred） | 页行写 `0xC4BDF6C`（实测 1…0x12；引子 1 与 0x10）与覆盖四边形 `0xC4BE030/0x34/0x3C/0x48/0x50`；ward 屏按过渡 3 与 0x0f/0x10 门控输入；过渡绘制体（`0x425e80` 区域）读状态字 `0xC4BC300`。端口记录调度器效果字（08.18b）；过渡渲染器与淡变族具名 deferred。过渡无触发输入——只门控/吞点击 | `0xC4BDF6C`、`0xC4BE030`/`0xC4BE034`/`0xC4BE03C`/`0xC4BE048`/`0xC4BE050`、`0x415284`/`0x419211`/`0x4168fd`、`0x425e80`、`0xC4BC300` |

### 2. adopt 方案（共享能力边界）

- 设定屏是 crate 私有 UI 屏（命中矩形 + 五字编辑 + 文本队列），不进共享场景/文本/音频 API：文本经既有 `NativeDraw::DataText` 站点（`0x30635`）与共享 layout；音频经既有 `audio::trigger`/`audio::set_gain`（`Group::ALL` 三通道组的 milli 增益）；输入经既有 `InputMap`/`DataPointer`；⊘ 私有混音器/解码器/WGSL/合成上传，⊘ 新增共享 API。
- 数据流（单一真相）：`Settings::from_table(machine.hooks().game.system())` 读五字 → `update` 返回 `SettingsUpdate{changed, outcome, left_hit, se_site, voice_site}` → 适配器 `write_words` 回活 `SystemTable`（快照携带；⊘ 写资产挂载）→ `apply_settings_gains` 以 `gain_milli`（`min(100)×10`，原生 `value/100`）下发 → se/voice 触发注册站点 → outcome：`Close`（游戏侧回地图并清命令条悬停；标题侧清标题对象）或 `ReturnTitle`（目的地 0 → `Screens::enter_title`）。
- 入口/退出：命令条槽 5（第六臂）与标题项 3 打开；关闭盒/右键/标题模式确认 → Close；游戏模式底右钮 arm + 左钮确认 → ReturnTitle。游戏设定输入先于 DATA 屏/命令条/对话推进；标题设定输入先于标题菜单。
- 几何（逐边字面量）：收音机中心 `x = 647 + 247i`、半宽 88、带 `y ∈ [184, 222]`；滑杆行 `y = 270 + 65i`、半高 20，`−`/`+` 在 `x = 375/945`、半宽 20；轨 `x ∈ [409, 911]`（点击映射 `(x − 409) / 502 × 100` 截断并钳制）；底钮 `x = 752 + 200b`、半宽 96、带 `y ∈ [521, 591]`；关闭盒 `[1029, 1067] × [102, 140]`；值文本盒 `(836, row − 20, 200, 40)`、24 px。se/voice 站点：`0x2ed22`（收音机/音量）、`0x2ef10`（滑杆钮）、`0x2ef56`（行样例）、`0x2ef9e`（voice 样例）、`0x2f175`/`0x2f1d7`（轨）、`0x2f39e`（底钮）、`0x2f4cc`（确认）、`0x2f5f1`/`0x2f656`（关闭/取消）。
- 已知差异（README 具名）：容器贴图（`pic\menu\{sys,item,map}.tad`）不绘，仅三值文本；原生整写 `system.dat` 不镜像；原生黑场淡变 = deferred transition render；关闭钮取实测常量 140。
- 勘误（登记待裁，不改旧行）：08.16「槽 5 无 dispatch（`0x42a286`）」——`0x42a286` 是槽 4 自己的臂，第六臂在六槽循环之后 `0x42a340`–`0x42a3d0`；README 记设计旧行的 `115`/`573`/`132` 与自引常量不符，端口取实测 `135`（`0x476c74`）/`563`（`0x476ecc`）/`140`（`0x476c80`）（573→563 已在 08.17 改）。

### 3. 失败可见策略

- 五字读取按槽索引（`SystemTable::word`）失败即错（收音机字带 `settings radio word` 上下文），⊘ 缺槽补零。
- 卷字越界（>100）读时不钳制——原生只在变更时钳（`0x2efb9`）；字原样透传，增益转 `min(100)×10`（共享模型上限 1000）。`pasture_settings_miss_changes_nothing` 钉住近失不改字、未命名槽逐位透传。
- 命令索引超出六槽循环（循环从不产出）→ `CommandItem::from_index`/`dispatch` 具名 bail（`0x42a337`/`0x42c441`/`0x42a340`），`pasture_game_menu_unknown_item_fails_by_name` 钉住；槽 0–3 的未恢复屏保持具名 `Open`。
- 标题项 3 由 bail 改为开设定屏；项 2（画册）保持具名 `Open`。
- ⊘ 自造 F5/F9/ESC 设定键（08.16 §1 键面零证据）；⊘ 写资产挂载（`system\system.dat` 只读）；⊘ 静默吞未知输入。

### 4. 证据复跑命令

```
EXE="$HOME/Downloads/cabi-被隔离的人们-解压/M/07/game.exe"
objdump -d --start-address=0x4448a0 --stop-address=0x444d40 "$EXE" | grep -oE 'pushl?\s+\$0x(1|2|4|a[0-5])' | sort | uniq -c   # 仅鼠标三键与修饰键
objdump -d --start-address=0x425b20 --stop-address=0x425c60 "$EXE" | grep -oE 'pushl?\s+\$0x(1|2|4)'                                # 三鼠标键
objdump -d --start-address=0x436bd0 --stop-address=0x439130 "$EXE" | grep -cE '4a3ff[278]'                  # 0：剧本体不读滚轮/右键
objdump -d --start-address=0x436bd0 --stop-address=0x439130 "$EXE" | grep -cE '4a3d8[ab]|4a3ff1|4a3df5'     # 仅确认掩码
objdump -d --start-address=0x42a330 --stop-address=0x42a3d0 "$EXE"   # 槽 5 → 屏态 0x15 @ 0x42a3aa
objdump -d --start-address=0x408180 --stop-address=0x408210 "$EXE"   # 目的地 0 → 模式 1（标题）
objdump -d --start-address=0x42ec50 --stop-address=0x42f7a0 "$EXE"   # 设定体
objdump -d --start-address=0x4387b0 --stop-address=0x438f80 "$EXE"   # 选项命中环 + 逐页动作
python3 - "$EXE" <<'PY'
import struct, sys
b = open(sys.argv[1], 'rb').read()
e = struct.unpack_from('<I', b, 0x3c)[0]
n = struct.unpack_from('<H', b, e + 6)[0]
o = e + 24 + struct.unpack_from('<H', b, e + 20)[0]
lo, hi = 0x4c000, 0x4c000 + 0x2d266
for rva in (0x76d94, 0x76c9c, 0x76c14, 0x76b64, 0x76bc4, 0x76d7c, 0x76b30, 0x76e30, 0x76ff0):
    off = 0x4a800 + (rva - lo)
    print(hex(rva), struct.unpack_from('<f', b, off)[0])
PY
cd /tmp/wt-integration && export PATH="$HOME/.cargo/bin:$PATH" && cargo test -p crysirror-pasture --release --test game 2>&1 | tee /tmp/p2a-pri-game19.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-game19.log && grep -qE '^test pasture_settings_volume_sliders_follow_native_geometry \.\.\. ok' /tmp/p2a-pri-game19.log && grep -qE '^test pasture_settings_confirm_returns_title \.\.\. ok' /tmp/p2a-pri-game19.log && grep -qE '^test pasture_settings_miss_changes_nothing \.\.\. ok' /tmp/p2a-pri-game19.log && grep -qE '^test pasture_game_menu_unknown_item_fails_by_name \.\.\. ok' /tmp/p2a-pri-game19.log
PRISON_GAME_DIR="$HOME/Downloads/cabi-被隔离的人们-解压/M/07" cargo test -p crysirror-pasture --release --test story 2>&1 | tee /tmp/p2a-pri-story19.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-story19.log && grep -qE '^test pasture_story_intro_page_real_file_parses \.\.\. ok' /tmp/p2a-pri-story19.log && grep -qE '^test pasture_scene_stream_decodes_first_chain \.\.\. ok' /tmp/p2a-pri-story19.log
PRISON_GAME_DIR="$HOME/Downloads/cabi-被隔离的人们-解压/M/07" cargo test -p crysirror-pasture --release --test save 2>&1 | tee /tmp/p2a-pri-save19.log | tail -1; grep -q 'test result: ok' /tmp/p2a-pri-save19.log && grep -qE '^test test_system_table_real_file_parses_261_slots \.\.\. ok' /tmp/p2a-pri-save19.log
```

`tests/story.rs` 的 `pasture_story_intro_page_real_file_parses`/`pasture_scene_stream_decodes_first_chain` 与 `tests/save.rs` 的 `test_system_table_real_file_parses_261_slots` 为 `PRISON_GAME_DIR` 门控（未设即具名 skip，非绿判据）；`tests/game.rs` 三新例为合成 fixture，无环境门。

### 三锚（08.19，冻结）

- α⁺：`pasture_settings_volume_sliders_follow_native_geometry`；α⁻：`pasture_game_menu_unknown_item_fails_by_name`；αᶜ：`crates/crysirror-pasture/src/settings.rs#Settings`（经 `CLOSURE_EXTRA_ROOTS=/tmp/wt-integration`）。
- 另两点：`pasture_settings_confirm_returns_title`（正锚族：底右钮 arm → 左钮确认 → ReturnTitle，含模式门的标题侧不可达）、`pasture_settings_miss_changes_nothing`（负锚族：近失不改字）；皆随叶行命令逐名核对。

## 三锚（冻结）

- Ω 口径（2026-12-05）：过滤运行一律逐名核对 `^test NAME \.\.\. ok` 且含 `test result: ok. N passed`（N≥1，不含 ` 0 passed`）；空转绿不算；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`test_tad_decodes_all_png_segments`、`test_scan_pool_builds_table_from_synthetic_utf16`、`test_system_table_roundtrips_261_slots`、`test_snapshot_restore_resumes_same_state`、`test_machine_advances_one_tick_per_admitted_frame`、`test_scene_submits_sprites_through_shared_commands`、`test_wav_plays_through_shared_channel`、`test_day_loop_advances_and_autosaves_at_60s`、`test_record_layout_stride_is_160_bytes`、`test_economy_purchase_applies_unit_price`、`test_rand_roll_is_reproducible_from_seed`、`test_trust_threshold_gates_at_100`、`test_story_formats_day_header_through_shared_layout`、`test_register_adds_prison_factory_to_registry`、`test_readme_records_logic_port_mode_and_profile`、`test_behaviour_inventory_covers_all_profile_rows` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`test_tad_rejects_header_length_mismatch`、`test_tad_rejects_non_png_segment`、`test_verify_pool_identity_rejects_other_digest`、`test_extract_requires_game_dir_env`、`test_sources_embed_no_game_text`、`test_system_table_rejects_truncated_blob`、`prison_save_dat_unnamed_fields_stay_named_open`、`test_unknown_key_mapping_fails_visibly`、`test_unknown_draw_behaviour_fails_with_rva`、`test_corrupt_wav_fails_visibly`、`test_open_behaviour_fails_with_rva`、`test_purchase_beyond_funds_is_rejected`、`test_unnamed_record_field_passes_through_verbatim`、`test_story_unknown_scene_fails_with_rva`、`test_detect_rejects_foreign_build_digest`、`test_validation_doc_separates_evidence_classes` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：真实游戏目录经 `examples/prison_extract.rs` 调 `verify_pool_identity` + `scan_pool` + `decode_tad` + `SystemTable::parse`（目录取自环境变量 `PRISON_GAME_DIR`，未设即具名报错；以 `key=value` 行输出汇总；下列命令为本机取值，他机自设）；本域 PR 自含宿主注册；适配器内无自有像素/音频解码器；仓内零游戏数据与文本；共享 crate 零改动 —— 验证：cd /tmp/crysirror-prison && touch /tmp/p2a-pri-ro.stamp && find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" | LC_ALL=C sort > /tmp/p2a-pri-ro.before && PRISON_GAME_DIR="$HOME/Downloads/cabi-被隔离的人们-解压/M/07" cargo run --release -p crysirror-prison --example prison_extract 2>&1 | tee /tmp/p2a-pri-extract.log | tail -1 && grep -q 'exe_sha256=9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67' /tmp/p2a-pri-extract.log && grep -q 'tad_files=210' /tmp/p2a-pri-extract.log && grep -q 'tad_segments=7727' /tmp/p2a-pri-extract.log && grep -q 'pool_segments=3642' /tmp/p2a-pri-extract.log && grep -q 'pool_chars=51997' /tmp/p2a-pri-extract.log && grep -q 'system_slots=261' /tmp/p2a-pri-extract.log && find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" | LC_ALL=C sort > /tmp/p2a-pri-ro.after && cmp -s /tmp/p2a-pri-ro.before /tmp/p2a-pri-ro.after && test -z "$(find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" -type f -newer /tmp/p2a-pri-ro.stamp)" && grep -n "crysirror_prison::adapter::register" crates/crysirror-launch/src/core.rs && ! grep -rlE 'png::|symphonia::|lewton|hound::' crates/crysirror-prison/src && ! git -C /tmp/crysirror-prison ls-files crates/crysirror-prison | grep -qiE '\.(exe|tad|wav|hlsl|dat)$' && git -C /tmp/crysirror-prison rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-prison diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-scene crates/crysirror-wgpu crates/crysirror-shaders crates/crysirror-io crates/crysirror-host crates/crysirror-formats-arc)"
