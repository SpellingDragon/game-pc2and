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

## 三锚（冻结）

- Ω 口径（2026-12-05）：过滤运行一律逐名核对 `^test NAME \.\.\. ok` 且含 `test result: ok. N passed`（N≥1，不含 ` 0 passed`）；空转绿不算；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`test_tad_decodes_all_png_segments`、`test_scan_pool_builds_table_from_synthetic_utf16`、`test_system_table_roundtrips_261_slots`、`test_snapshot_restore_resumes_same_state`、`test_machine_advances_one_tick_per_admitted_frame`、`test_scene_submits_sprites_through_shared_commands`、`test_wav_plays_through_shared_channel`、`test_day_loop_advances_and_autosaves_at_60s`、`test_record_layout_stride_is_160_bytes`、`test_economy_purchase_applies_unit_price`、`test_rand_roll_is_reproducible_from_seed`、`test_trust_threshold_gates_at_100`、`test_story_formats_day_header_through_shared_layout`、`test_register_adds_prison_factory_to_registry`、`test_readme_records_logic_port_mode_and_profile`、`test_behaviour_inventory_covers_all_profile_rows` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`test_tad_rejects_header_length_mismatch`、`test_tad_rejects_non_png_segment`、`test_verify_pool_identity_rejects_other_digest`、`test_extract_requires_game_dir_env`、`test_sources_embed_no_game_text`、`test_system_table_rejects_truncated_blob`、`prison_save_dat_unnamed_fields_stay_named_open`、`test_unknown_key_mapping_fails_visibly`、`test_unknown_draw_behaviour_fails_with_rva`、`test_corrupt_wav_fails_visibly`、`test_open_behaviour_fails_with_rva`、`test_purchase_beyond_funds_is_rejected`、`test_unnamed_record_field_passes_through_verbatim`、`test_story_unknown_scene_fails_with_rva`、`test_detect_rejects_foreign_build_digest`、`test_validation_doc_separates_evidence_classes` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：真实游戏目录经 `examples/prison_extract.rs` 调 `verify_pool_identity` + `scan_pool` + `decode_tad` + `SystemTable::parse`（目录取自环境变量 `PRISON_GAME_DIR`，未设即具名报错；以 `key=value` 行输出汇总；下列命令为本机取值，他机自设）；本域 PR 自含宿主注册；适配器内无自有像素/音频解码器；仓内零游戏数据与文本；共享 crate 零改动 —— 验证：cd /tmp/crysirror-prison && touch /tmp/p2a-pri-ro.stamp && find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" | LC_ALL=C sort > /tmp/p2a-pri-ro.before && PRISON_GAME_DIR="$HOME/Downloads/cabi-被隔离的人们-解压/M/07" cargo run --release -p crysirror-prison --example prison_extract 2>&1 | tee /tmp/p2a-pri-extract.log | tail -1 && grep -q 'exe_sha256=9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67' /tmp/p2a-pri-extract.log && grep -q 'tad_files=210' /tmp/p2a-pri-extract.log && grep -q 'tad_segments=7727' /tmp/p2a-pri-extract.log && grep -q 'pool_segments=3642' /tmp/p2a-pri-extract.log && grep -q 'pool_chars=51997' /tmp/p2a-pri-extract.log && grep -q 'system_slots=261' /tmp/p2a-pri-extract.log && find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" | LC_ALL=C sort > /tmp/p2a-pri-ro.after && cmp -s /tmp/p2a-pri-ro.before /tmp/p2a-pri-ro.after && test -z "$(find "$HOME/Downloads/cabi-被隔离的人们-解压/M/07" -type f -newer /tmp/p2a-pri-ro.stamp)" && grep -n "crysirror_prison::adapter::register" crates/crysirror-launch/src/core.rs && ! grep -rlE 'png::|symphonia::|lewton|hound::' crates/crysirror-prison/src && ! git -C /tmp/crysirror-prison ls-files crates/crysirror-prison | grep -qiE '\.(exe|tad|wav|hlsl|dat)$' && git -C /tmp/crysirror-prison rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-prison diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-scene crates/crysirror-wgpu crates/crysirror-shaders crates/crysirror-io crates/crysirror-host crates/crysirror-formats-arc)"
