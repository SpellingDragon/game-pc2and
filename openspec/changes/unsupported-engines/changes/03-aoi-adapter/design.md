# Design: 03-aoi-adapter

## 技术要点

- 文件簇：`crates/crysirror-aoi/{Cargo.toml, README.md, SOURCE_NOTES.md, src/{lib.rs, census.rs, archive.rs, media.rs, vm.rs, syscalls.rs, adapter.rs, save.rs}, examples/aoi_census.rs, tests/{census.rs, archive.rs, media.rs, vm.rs, adapter.rs, readme.rs}}`；`docs/native-api/aoi.md`。Cargo.toml 沿 `crysirror-willplus` 形态（`version/edition/rust-version` 取 workspace，`license = "MPL-2.0"`，`publish = false`，依赖 `crysirror-core`/`crysirror-runtime`/`crysirror-resource`/`crysirror-formats-arc`/`crysirror-image`/`crysirror-audio`/`crysirror-text`/`crysirror-tasks`/`anyhow`/`encoding_rs`/`log`）。
- **archive（vfs/box）**：
  - VFS 不在本 crate 解析。`pub fn mount_archives(root: &Path, registry: &mut FileRegistry) -> Result<MountSummary>` 枚举根下 `*.vfs`，经共享 `crysirror-formats-arc` 的 `aoi/vfs`（probe `VF`，版本 0x100/0x101/0x200）注册并挂载；`MountSummary { archives: usize, entries: usize, boxes: Vec<(String, Arc<[u8]>)> }` 把 `.box` 条目体交给 BOX 层。
  - VFS v1 数据形态（GARbro `ArcVFS.cs` 与实测一致）：头 16 B = `VF` + ver u16 + n u16 + stride u16 + data_start u32 + file_len u32；n × stride 条目 = 名 19 B SJIS zstr + off u32 + size u32 + unpacked u32 + packed u8。本游戏 stride = 32、packed = 0。共享实现以 `stride >= 27` 接纳并忽略后 5 字节。
  - `pub struct BoxArchive { entries: Vec<BoxEntry> }`，`pub struct BoxEntry { name: String, offset: u32, size: u32 }`；`impl BoxArchive { pub fn parse(bytes: &[u8]) -> Result<Self>; pub fn open(&self, name: &str) -> Result<Vec<u8>> }`。BOX8 数据形态：头 16 B = `AOIBOX8\0` + count u32 + 4 B 零（03.1 实测更正：初记 8 B 零会使头成 20 B，352/352 脚本按 16 B 头精确切分）；count × 24 B 条目 = 名 16 B zstr + off u32 + size u32。`open` 对条目体做 XOR `0x5F`。版本域外（非 `OX8\0`）、count 越界、条目越界 → 可见失败。
  - XOR 密钥为 profile 常量 `BOX8_XOR_KEY: u8 = 0x5F`，注记证据（352/352 解密首部 `AOIEV8`）。`AOIMY*` 等其他 BOX 变体不属本游戏 profile，列入 aoi.md 的未支持项。
- **image（agf/iph）**：`pub fn load_image(ctx: &DecodeContext, bytes: &[u8], name: &str) -> Result<ImageSurface>`——按内容分派到共享 `aoi/iph`（16 位 Bgr555 或行 RLE）或共享 `aoi/agf`（四类控制字命令 1–4）。本游戏无 `.agf` 文件（直方图无），AGF 路径以手工合成 fixture 守边界，适配器不重写解码算法。
- **audio（aog）**：`pub fn open_audio(ctx: &DecodeContext, bytes: &[u8], name: &str) -> Result<DecodedAudio>`——AOG 经共享 `aoi/aog` 去 44 字节 `AoiOgg` 头得 Ogg Vorbis；`.ogg`/`.wav` 直通；`DecodedAudio { codec: AudioCodec, data: Vec<u8> }` 交 `HostServices::begin_encoded_audio_resource` / `begin_audio_resource`，通道与等待经 `audio_playing`/`audio_info`。
- **script vm**：`AOIEV8` 载荷 = `AOIEV8\0\0` + u32 载荷长 + u32 首指令偏移（实测 0x10）+ 指令流。`pub struct Machine { pc: u32, script: Arc<[u8]>, vars, flags, frames, wait, … }`；`pub fn load(script: &[u8]) -> Result<Machine>`；`pub fn step(&mut self, host: &mut dyn HostServices, input: InputFrame, budget: u32) -> Result<VmYield>`。指令单元形态与操作码分母由 03.1 清点后写入 aoi.md；实现前不预设。原生值、分支、等待、错误路径按逆向证据实现，PC 单位为载荷内字节偏移。
- **syscalls → 共享能力映射**（`src/syscalls.rs`）：背景/立绘/动画（`.iph`）→ `begin_canvas_image`、`begin_layer_prefix_image`、`begin_pattern`；语音/SE/BGM → `begin_audio_resource` 族 + `audio_playing`/`audio_info`；消息与文本 → 共享 text 能力（文本来源由 03.1 清点，⚠️ 未确认）；输入等待 → `VmYield::WaitForInput`；计时等待 → `VmYield::WaitUntil`；视频（`iv50`）→ 控制流契约实现、帧解码显式 unsupported（共享缺口，ADR 0105 登记）；原生存档 → `export_original_save`/`import_original_save`（`dragon.sav/dragon.dat` + `dragon.red`，格式由 03.1 清点）。每个 syscall 的完整原生契约（操作数形态、返回、等待、失败分支、依赖）覆盖后方可进入正常分派；未覆盖者在清单中标 open，调用时可见失败。
- **adapter**：`impl VmAdapter for AoiVm`（`engine_id()` 返回 `"aoi"`、`snapshot_schema`、`step`、`snapshot`/`restore`、`restore_resources`、原生存档导入导出）+ `impl VmFactory for Factory` + `pub fn register(registry: &mut AdapterRegistry) -> Result<()>`，与 `crysirror-willplus/src/adapter.rs` 同构。注册自含于本域 PR（`crates/crysirror-launch/src/core.rs`，Ω 裁决 2026-12-05，对齐上游先例 `883f732e`）。
- **census**（以 03.1 落地代码为准，2026-12-05 更正）：`pub fn census(dir: &Path) -> Result<Census>`（直接读目录；初稿的 reader 闭包未采用），`pub fn require_game_dir(value: Option<OsString>) -> Result<PathBuf>` 承载环境门控（Rust 2024 下 `set_var` 为 unsafe，测试以传值代替改环境）；`pub struct Census { vfs_archives, vfs_entries, vfs_versions, vfs_len_mismatch, entry_ext, boxes, box_entries, box_scripts, box_script_bytes, script_magic_ok, script_magic_other, script_string_mismatch, script_strings, script_strings_ascii, script_strings_text, instruction_units, opcode_units: BTreeMap<u8, usize>, unsegmented_scripts, save_files, .. }`（`Display` 输出 `key=value` 行）；常量 `BOX8_MAGIC`、`SCRIPT_MAGIC`、`BOX8_XOR_KEY = 0x5F`、`OPCODE_DEFINED = 64`、`VFS_VERSIONS = [0x100, 0x101]`。`examples/aoi_census.rs` 以环境变量 `AOI_CENSUS_GAME` 取真实游戏目录（未设即报错，不静默跳过），输出分母报告。游戏数据不入仓。
- 共享能力原则：图像、字形、合成、音频机制一律经共享 API；适配器内不留第二套渲染器、混音器或解码器。

## UI 菜单态与输入消费（03.11 设计门，2026-12-06；只读静态取证，不改产品代码）

证据等级：✅ 自 `Dragon.exe`/`AGS.dll` 指令与数据原文读出（VA = 映像基址 `0x400000` + RVA；AGS 基址 `0x10000000`）；❓ 推断；未确证者写「未知」，不以推断冒充。

### 1. 标题是原生任务链，不是单帧（✅）

`0x409d51` 调 `_AgsTaskAllocChild@20(init=0x409d92, teardown=0x409d74, 0x60, "Title", &out)`；每帧入口由 `_AgsTaskChangeNext@4` 改写，共四段：

| 段 | RVA | 静态行为 |
| --- | --- | --- |
| 卷动 | `0x409d92` → `0x409e59` | `_AgsSoundBgmPlay(2)`；`_AgsTerritoryCreat(640,1440)` + `_AgsTerritoryActiveSet` + `_AgsTerritoryPaint("tit_a00.iph")`；`_AgsTerritoryChangeEffect(0xb,0xffff)`；`_MTaskAgsexButtonInit("se003.wav","se004a.wav",0x80000002)` 存 `task+0x54`；每帧 `_AgsTerritoryPointAdjust(0,n*10)`，条件 `_AgsTerritoryPointGetY(territory) < 0x1e0`（480 px ≈ 48 帧） |
| 背景 | `0x409eaf` | 按 `ground+0x58`（由 `ground+0x1ce`/`+0x1cf` 定为 0/1/2）绘 `tit_b00/b10/b20.iph`，淡入 `0xa` |
| 装配 | `0x409f11` | 绘 `tit_b01/b11/b21.iph`；`_AgsSpriteCreatFile` 建 `tit_a01..a04`（仅 `ground+0x19e==0` 建 `tit_a02`；仅 `ground+0x1a1!=0` 建 `tit_a05`）；`_AgsDebugIs()` 为真时另建 7 条 `<k0s4>*` 调试项；12 项 `_MTaskAgsexButtonEntrySp(panel, sprite)` + `0x4211c0(entry,i)`（跳表 `0x421929`/`0x421a25`，索引 ≤`0xE4`） |
| 轮询 | `0x40a1a9` | `_MTaskAgsexButtonRun(panel,&out)` → `out[0]` 为命中项：`task+0x04`→`0x422ce0(-1)`=`GameStart`；`+0x08`→`0x421b10(0)`=`GameSave`；`+0x0c`→`0x424013(0)`=`SystemWnd`；`+0x10`→`_AgsexSystemEnd`；`+0x14`→`0x432cab`=`OmkMain`；`_AgsDebugIs()` 分支再分派 7 个调试入口（`0x4340b8`/`0x433900`/`0x42ab20`/`0x42e590`/`0x42e080`/`0x406324`/`0x4062d5`） |

对交付阻断的判定：`enter: change=0.0000` 的根因是 `adapter.rs:148` 在 `machine.halted()` 后直接 `WaitForInput`，而 `native::boot_title` 只提交 `tit_a00.iph` 首段——既无卷动也无装配与轮询。菜单开启 = 装配段；项选择 = 轮询段的命中指针比较；确认 = 分派到的子任务；取消/退出 = `+0x10` → `_AgsexSystemEnd`（面板第二音 `se003.wav`）；存读档入口 = `+0x08` → `GameSave`；翻页：标题面板不读 `_AgsKeyWheel`（该口只在 `0x407dd0` 等其它菜单与 `0x4316ad` 等列表出现）→ 未知，留 Open。

### 2. 逐操作码 RVA 表（✅ 重取：映射 `0x405476` 227 B + 65 项表 `0x405372`）

| op | handler | 操作数（按序） | 原生调用（实读） | 记录 |
| --- | --- | --- | --- | --- |
| `0x60` | `0x404852` | 串 + u32×4 | `0x4072d0(str,a,b,c,d)` | 文本/资源四参 |
| `0x61` | `0x404959` | 串 | `0x407264(str)` → `0x4070fd` | 0x70 字节记录表按名查 |
| `0x62` | `0x404994` | 串 + u32×2 | `0x42354e(str,a,b)` | 文本容器 |
| `0x63` | `0x404a2f` | 串 + u32×2 | `0x4237c8(str,a,b)` | 已定义，本作未用 |
| `0x64` | `0x404aca` | 串 + u32×5 | `0x4074b2(str,a..e)` | 已定义，本作未用 |
| `0x65` | `0x404c05` | u32 | `0x407a25(n)` | 已定义，本作未用 |
| `0x66` | `0x404c32` | 串 + 标志(`0x40`) | `0x407a3f(str,flag)` | 精灵表置位 |
| `0x67..0x6f` | — | — | 错误分支 `0x40319a` | 未定义 |
| `0x70` | `0x404c9d` | 串 + u32×3 | `0x4187c8` | 建按钮记录（名字 + 三属性 + 显示） |
| `0x71` | `0x404d8a` | 串 + u32 | `0x4188d2` | 按名计数 |
| `0x72` | `0x404de8` | 无 | `0x41d630` | 分配 `MonsterSucceed` 任务 |
| `0x73` | `0x404df9` | 串 | `0x41ebb2`（→`0x416bba`×2） | 语义未定 |
| `0x74` | `0x404e3b` | u32 + 串 | `0x41ecdf` | 语义未定 |
| `0x75` | `0x404ead` | 串 | `0x41ed84` | 语义未定 |
| `0x76` | `0x404eef` | 串 | `0x41eaf4` | 语义未定 |
| `0x77` | `0x404f1e` | 串 + u32×3 | `0x41894f` | 按名取三属性（返回 -1/0） |
| `0x78` | `0x404fe7` | u32×3 | `0x418a06` | 累加 `+0x18`/`+0x14` 并取最大（本作未用） |
| `0x80` | `0x405090` | 无 | `0x423809` | 清 `ctx+0x46e2c` 表 |
| `0x81` | `0x40509a` | 串 | `0x405d08` → `0x423a1c` | 存名（BGM/音量/精灵开关组） |

本表更正 `docs/native-api/aoi.md` 两处归属（`0x70` 实为 `0x4187c8`，`0x72` 才是 `0x41d630`；`0x77` 为 `0x41894f`），并补 `0x63/0x64/0x65/0x71/0x78` 五行；操作数布局与 `vm.rs` 的 `layout()` 表逐项一致（含 `0x70`/`0x77` 为四值）。文档同步由实现叶完成。

### 3. 两级按钮结构（✅）

- 地面工作区 `_AgsTaskGroundWorkGet()` + `0x33a0`，500 项 × `0x1e8`：`+0x000` 占用字节、`+0x1c8` 名字（`_AoiStrcmp` 比较）、`+0x1d9/+0x1da/+0x1db` 三个经 `_AoiMathLimit` 夹取（0..6 / 0..3 / 0..4）的属性、`+0x1e0` 指向可视对象、该对象 `+0x200` 为显示位。`0x70` 建项、`0x71` 计数、`0x77` 取值、`0x78` 计量。
- 任务面板（`_MTaskAgsexButtonInit` 返回句柄）：条目 `0x34` 字节；`EntrySp` 加精灵项、`EntryBt` 加按钮项、`DataDefault` 生成默认数据；`WaitOn`/`WaitOff` 置 `entry+0x30`；`Run(panel,&out)` 写 `panel+0x3c` 四字并返回；`Get(panel,idx,&rec)` 拷 13 字。

### 4. halted 后引擎如何消费鼠标/键盘（✅）

- 唯一输入源是 AGS.dll 输入块 `[0x1002ad4c]+0x13c`；读取口 `_AgsKeyTrg`(`+0x28`)/`_AgsKeyCnt`(`+0x2c`)/`_AgsKeyTrgEx`(`+0x34`)/`_AgsKeyMouseX`(`+0x18`)/`MouseY`(`+0x1c`)/`_AgsKeyWheel`。**每次读取先查 `+0x14` 门锁，非零即返回 0/-1（整块输入被吞）**。
- 每帧泵 `_AgsKeyRun`：清零 `+0x28`/`+0x2c`，把 `+0x18`/`+0x1c` 存 `+0x20`/`+0x24`，再经 Win32 `GetCursorPos`/`ScreenToClient`/键盘状态表填掩码（键位→bit 表未反解，未知）。
- 等待谓词 `_CTaskWait@16(v,m1,m2,m3)` = 构造器 `0x10004420` + 谓词 `0x10004483`：`counter < v || v < 0` 时，若 `(Trg&m1)||(Cnt&m2)||(TrgEx&m3)` 则唤回，否则 `counter++`；`v>=0` 且计数用尽即完成。`0x07` 传 `(v,0x1403,0x2000,2)` ⇒ 「v 个 tick 或三掩码任一命中」。故 `aoi.md` 的「毫秒」为推断，静态只支持 tick 粒度。
- 结论：halted 不改变输入消费——输入是引擎每帧泵的全局状态，任务在等待谓词里轮询。适配器把 `InputFrame{buttons_pressed,buttons_down,pointer_x,pointer_y}` 映射为 Trg/Cnt/Mouse，等待计数器与掩码留 `Machine`，逐 tick 复评。

### 5. 与现有 `vm.rs` 的词汇对照

已映射（`syscalls.rs` → 共享 `Command`）：`0x40`/`0x41`/`0x42` → `PlayAudio`/`StopAudio`；`0x52`/`0x53` → `PutVisual`；`0x81` 部分 → `SetAudioGain`。
仅布局记录（`Machine::unmapped`，不派发、每 opcode 一次 WARN）：`0x60..0x66`、`0x70..0x78`、`0x80`（含 03.5 收口时并轨为 `Open` 的 22 项）。
缺词汇：面板（建/加项/运行/取结果/等待开关）、输入三态与指针、等待谓词（帧预算 ∧ 掩码）、版图（creat/paint/point adjust/point get/effect）、任务（alloc/change/free）、记录表（建/查/计量）。

### 6. host 命令扩展面（本域实现，共享零改动）

1. `Machine` 增 `UiPanel { entries: Vec<UiEntry { id, sprite_id, bound_action, wait_flag, extent }>, hit: Option<u32> }` 与 `Ground { records: [Record; 500] }`；`UiEntry.extent` 取自共享解码的 `ImageSurface`。
2. 下发仍走既有命令：精灵/文字 `PutVisual`、音频 `PlayAudio`/`StopAudio`/`SetAudioGain`；版图建模为覆盖全画布的 `PutVisual` 节点，卷动 = 同 `id` 重发新偏移（`SceneState` 以 `id` 替换）。**不新增共享 `Command`/`VmYield` 变体**（T 零改动）。
3. 等待：`Machine` 内保存 `Wait { v, masks, counter }`；`step` 每 tick 先复评谓词，未满足返回 `WaitForInput`（宿主每帧调用），满足则继续执行——`0x07` 的「帧预算可被输入取消」在适配器内闭合。
4. `snapshot`/`restore` 增面板、地面记录表、等待三字段，`snapshot_schema` 版本 +1（旧快照片具名拒绝）。
5. 通用按钮/命中机制登记为共享候选（ADR 0105），本域只留原生语义与记录表策略，不私有化图像/文字/合成。

### 7. 未知项（显式保留）

- 键位 → `Trg` 位序：`_AgsKeyRun` 的 latch 表未反解；测试用合成 bit，真机键位表由实现叶回填。
- 面板 `Run` 的命中几何（类方法经 vtable 分派，未定位到矩形比较体）。
- `0x73`–`0x76` 语义（`0x41ebb2`/`0x41ecdf`/`0x41ed84`/`0x41eaf4` 的最终目标未闭合）——本叶维持具名 `Open`。
- `ground+0x19e`/`+0x1a1`/`+0x1ce`/`+0x1cf` 四字节的上游写入者（存档字段来源未定，按原值透传）。

## 游戏主流程（03.12 设计冻结 2026-12-07；只读静态取证）

证据等级同 03.11 节：✅ 自 `Dragon.exe`/`AGS.dll` 指令与数据原文读出（地址均为 VA，映像基址 `0x400000`；AGS 基址 `0x10000000`）；❓ 推断；未确证者写「未知」，不以推断冒充。

### 1. `GameStart` 是三帧原生任务链，不是「跑一个脚本」（✅）

`0x422ce0(arg)`：`_AgsTaskAllocChild@20(init=0x422d0e, teardown=0, size=4, "GameStart", &out)`，并把 `arg` 写进任务工作块首字（`0x422d02`–`0x422d08`）。三帧：

| 帧 | RVA | 静态行为 |
| --- | --- | --- |
| 1 | `0x422d0e` | `arg != 0`（新游戏 `-1`）：`0x422db0` 把 `ground+0x33a0` 起 `0x11114` 个 dword 清零（`rep stosd`，500×`0x1e8` 记录表及后续状态），置 `ground+0x4704c=0x0a`、`ground+0x47298=2`、`ground+0x475fc=1`，`_AgsTaskChangeNext(0x422d72)`。`arg == 0`（读档）：只置 `ground+0x475fc=1`、`ground+0x47602=1`，`_AgsTaskChangeNext(0x422d62)`（跳过脚本开启） |
| 2 | `0x422d72` | `_AgsTaskGroundWorkGet` 后 `0x402334(ground+0x478b8 处句柄, "pro.box", 0, 0)` 以**子任务**打开 `pro.box/pro00.txt`（`0x4024b7` 定位条目 + `_AgsTaskAllocChild("Event", 0x204)`，`0x4023ff`），`_AgsTaskChangeNext(0x422d62)` |
| 3 | `0x422d62` | `call 0x41f175`（分配 `Office` 任务）后 `_AgsTaskFree` 释放 `GameStart` 自身（`0x422d6a`） |

调用点：标题轮询 `0x40a1d9` push `-1` 后 `_AgsTaskFree` 结束 Title 任务；读档 `0x4228af` 先把存档块 `+0x78` 的 `0x11114` dword 拷回 `ground+0x33a0`、`_AgsTaskFreeChildAll(0)`，再在 `0x4228de` push `0`。❓ `-1`=新游戏、`0`=读档（参数形态与存档块拷贝一致；无其它调用点）。

**对交付阻断的判定**：现行 `AoiVm::dispatch` 把 GameStart 当「读 `pro.box/pro00.txt` 并跑完即 `finished`」，与原生「开子脚本后把会话交给 `Office` 任务」不符；`pro00` 跑完即 `VmYield::Halted`，故真机点「重新开始」后 `change=0.0004`、状态 Stopped。

### 2. `Office` 任务是进游戏后的主画面（✅）

`0x41f175`：`_AgsTaskAllocChild(init=0x41f1ac, teardown=0x41f19b, size=0x240, "Office", &out)`。

Init（`0x41f1ac`）：

- `_AgsTerritoryCreat(0x280,0x1e0)`（640×480）+ `_AgsTerritoryActiveSet` + `_AgsTerritoryPaint(..., "ofc_a00.iph")` + `_AgsTerritoryChangeEffect(0xb,0xffff)`；
- `_MTaskAgsexButtonInit("se003.wav","se004a.wav",0x80000002)` 存 `work+0x1ec`；
- `ofc_b00..b09`（`0x448438` 为 `ofc_b%02d.iph`，i∈0..9）：`_AgsSpriteCreatFile` 存 `work+4+i*4`，`_AgsSpritePossoffsetSet(sprite,0,0x1e0)`，`_MTaskAgsexButtonEntrySp` 入面板，`0x4211c0(sprite,i+0x28)`；
- `ofc_c00..c08`（`0x448448`–`0x44849c`）与 `ofc_a01/a02/a03` 按 `ground+0x19e`/`+0x1a1` 条件建精灵（存入 `work+0x54`/`+0x84`/`+0x88`/`+0x8c`/`+0x90` 等）；
- `_AgsTaskChangeNext(0x41f74d)`。

第二帧 `0x41f74d`：

- `0x42322b` 把 `ground+0x46e64`/`+0x46e60` 夹到 `0..0xbebc200`、`+0x46e6c` 夹到 `0..0x3e8`（经济/资源上限）；
- `ground+0x47602 == 0` 时清 `ground+0x46f1c..` 与两张 `0x50` dword 表（`+0x3f308`/`+0x3f448`）；
- 两分支之后都执行 `0x402334(ground+0x478b8 处句柄, 0xffff0000, 0, 0)`：数字名 `0xffff0000` 经 `0x402472(ctx,id)` 解析为 `gw+0x3204 + id*0x18` 的槽位名（`_AoiMathLimit(0x1d,0,id)` 只接受 0..29），而 `0x4a` 的 `0x405589` 用 `_AoiStrncpy` 把名字**内联**写进该 24 字节槽（写入夹取上限 `0x1e`，30 号槽与选项表 `gw+0x34d4` 重叠，本作未用）。`pro00.txt` 的 `0x4a 0 "ev0000.box"` 因此让 `Office` 打开 `ev0000.box` 条目 0 = `ev0000.txt`；
- `_AgsTaskChangeNext(0x41f8ba)`：HUD 数字文本（`0x422e0a` 的 `%+010d`/`%+10d` 数字精灵）、`_CTaskWait(0)`，之后进按钮轮询链（`0x41fbf9`→`0x41fc80`…；`0x41fc92` 起 `_MTaskAgsexButtonRun`，命中 `work+0x2c` 调 `0x424013(1)`=SystemWnd）。轮询链后续段见未知项。

`ofc_*` 全部在 `chip.vfs`（27 条、名字唯一，`ofc_a00.iph` 244,716 B），可经共享 `aoi/iph` 解码。

### 3. `0x38` 的缺省容器 = 当前容器（✅，更正 03.4 结论）

- `0x4040dc`（`0x38` handler）：第二操作数 tag `0x01`（absent）时把**解释器状态块指针** `[ebp+0ch]` 作为 name 传给 `0x402334`（`0x404168`–`0x404178`）。
- 该状态块 = 任务工作块 `+4`（`0x402eac` 调 `0x402ee3(work[0], work+4)`）；其**首 `0x18` 字节**由 `0x4024b7` 写入容器文件名：`0x4028ec` `_AoiFilePathFileName(0x18, name)` → `0x4028fd` `strncpy(out+0, filename, 0x18)`（`0x4399f0`），随后整块被 `0x402334` 的 `rep movsd` 拷入子任务工作块。
- `0x402334` 先看 name 首字节：`0x00` 或 `0x2a`（`*`）则不开启（`0x40239a`–`0x4023b1`）；容器名首字节为字母，正常进入 `0x4024b7`。
- 结论：`0x38 <idx> absent` = 打开**当前脚本所在容器**的条目 `<idx>`。故 `pro00.txt` 的条件开（条目 3/2/1）与 `open00.txt` 的 `0x38 1 absent`（开 `open.box/open01.txt`）都是真实开启；现行 `vm.rs` 把 absent 记为「不能解析」须改为携带当前容器名。

### 4. 新游戏脚本链（✅ 指令原文；❓ 调度次序）

- `pro00.txt`（418 B 代码）：`0x05 0x50("ev901a0.iph",10) 0x05 0x40(2)`；16×`0x4a` 注册 `ev0000.box`…`ev1800.box` 到槽 0..6、10..18；清零 `0x0a/0x12c..0x137/0x149`，`0x11e=8`；`flag 0x8033`→条目 3（`pro03.txt`），否则 `flag 0x8032`→条目 2（`pro02.txt`），否则条目 1（`pro01.txt`）；`flag 0x8033/0x803c` 未置则置 `0x0190`；`flag 0x8035` 未置则置 `0x0191`；`flag 0x8037` 置位 → 直接 `0x18e`；否则 `0x30 "　要看ＯＰ么？"` + 两条 `0x33`（`0x18e "看"`、`0x1a0 "不看"`）+ `0x31`；`0x18e` 开 `open.box/open00.txt` 并置 `0x8037`；`0x1a0` `0x06 0x06` 结束。
- `pro01/02/03.txt`（822–834 B）：新游戏数值（`0x0b=1000`、`0x0d=200`、`0x18=6` 等）、`0x81` 教学句「扩建巢穴，增加财富，也别忘了H的练习哦。」（GBK）→ `ground+0x3f588`；三份为近似变体。
- `open00.txt`（9 B）：`0x38 1 absent` 后 `0x06 0x06`——即开 `open.box/open01.txt`（OP 脚本，22,709 B）。
- `ev0000.txt`（3,391 B）：按日计数 `0x000a` 与 flags 开事件箱；首段 `flag 0x0006` 为真 → BGM 2 → `counter 0x000b >= 0` → 开 `ev0000.box` 条目 2 = `ev0002.txt`；否则落 `0xd37`（BGM 2 + 结束）。
- `ev0002.txt`（543 B）：背景 `ev906a0.iph` + `ta05a05/ta06b00/ta06c00.iph`；13 段 `0x32`（说话人 + 语音 `!EA0773`..）/`0x30`/`0x31`，首句为「「主人。　我有话要跟您说」（说话人「库」，语音 `!EA0773`）；尾部 `0x50 ev027a0..a6` 换景 + `0x07 20/300` + `0xe0`。

首场景与首句（❓ 取决于 `flag 0x0006` 与调度）：新档 flags 全零 → `flag 0x0006` 为假 → `ev0002` 不播；进游戏后**首条可见文本是 `pro00` 的 OP 询问**（`0x30/0x33/0x31` → `MessageWnd`），同时 `Office` 画面（`ofc_a00.iph`）与 `pro03` 初始化、状态栏显示 pro03 的 `0x81` 教学句。若 `flag 0x0006` 置位（来源未知），`ev0002` 的首句即开场白。

### 5. 文本与选择的任务契约（✅ 除注明）

- `0x30 <str>`：文本缓冲（`_AoiStringInit` 懒建）追加 `<u>` + 串 + `</u>`，`0x405d08` 处理 `&`/`s` 标记。
- `0x32 <speaker> <voice>`：说话人串入缓冲 A，语音串存解释器字段（`!` 前缀）。
- `0x31`：以 `code_base + cursor - 1`（`0x403df3`）为**恢复地址**，取缓冲/说话人/语音句柄调 `0x407af0` 分配 `MessageWnd` 任务（`init=0x407d14, teardown=0x407ca4, size=0xe4`，`0x407b0d`–`0x407b21`）。
- `0x33 <u32 target> <str> <v2> <v3>`：往 `interp+0xf0/+0x11c/+0x144` 追加（恢复地址、`v2` 缺省 0、`v3` 缺省 1），上限 10（`0x403ff1` 检查 `interp+0x118 >= 0x0a`）；选项文本以 `<u>` 追加进同一文本缓冲。**操作数形态更正**：census 表 `0x33 => [W,V,V]`，真实 handler（`0x403ee7`）读 u32 + **三个** tagged 值；retail 306/306 处 0x33 全为 `(str, absent, absent)`，第三个 `0x01` 在 census 读法里恰是独立 NOP，两种读法同字节数；实现须按三值形态更新 `Machine::layout`，否则 `v2/v3` 立即数形态无法表达。
- `MessageWnd`：`0x407d14` 把 `work+0x24..0x34` 五个精灵入面板并播语音 `_AgsSoundWavePlayFile(voice,0x80000001)`；轮询 `0x407dd0` 读 `_AgsKeyTrg & 0x1403` / `_AgsKeyCnt & 0x1002` 作确认，`ground+0x47601` 为「本文已显示」字节，`ground+7` 的 1..4 经跳表 `0x408816` 分派（四目标与恢复地址写回点未解码，未知）。
- `0x81 <str>`：`0x405d08` 追加文本后 `_AoiStringGet` 取指针、`0x423a1c` `_AoiStrncpy(ground+0x3f588, ptr, 0x64)`——100 B 状态消息；`0x420290`（OfficeTarget，由 `0x4201e9` 的 mode 0 经 `0x420259` 分配）把它与 `<r0s2>` 拼接后经 `_AgsSpriteCreatText@24`（`0x4420d0`）作成文本精灵。AGS 的文本光栅化走 GDI（`CreateFontA`/`ExtTextOutA`），字体表为「黑体/宋体」（`AGS.dll:0x10027bf8/0x10027c08`）——游戏目录**不含字体资源**。
- 未知：`_AgsSpriteCreatText` 在对话窗口路径上的确切调用者、两字体选择规则、`MessageWnd` 选项命中几何与恢复写回。

### 6. 最小实现面（首场景可见 / 首句）

1. **GameStart 任务链**（03.12）：标题轮询 → `GameStart(-1)` 三帧 → `Office` 任务 + `pro.box/pro00.txt` 子脚本；脚本 halt 不再冻结会话（现行 `finished` 早退删除）。
2. **Office 首帧**（03.12）：640×480 territory + `ofc_a00.iph`（`chip.vfs`）经共享 `aoi/iph` 解码下发；`ofc_b*` 面板与 `ofc_c*` 状态件可选（首帧可见不依赖）。
3. **槽位开启**（03.12）：`0x4a` 槽表 + `0xffff0000` 数字名 → `ev0000.box/ev0000.txt` 子脚本。
4. **`0x38` 当前容器**（03.12）：`pro01/02/03` 与 `open.box/open01.txt` 的开启。
5. **文本/选择任务**（03.13）：`0x30/0x31/0x32/0x33` → `MessageWnd`；文本经共享 text 服务（不移植 GDI）；确认 `Trg&0x1403` / `Cnt&0x1002` 关闭并按恢复地址续跑；选项按 `interp+0xf0` 表分派。
6. **状态消息**（03.13）：`0x81` → `ground+0x3f588` → OfficeTarget 文本精灵；`pro01/03` 的教学句在此显示。

不做/注明：`0x50/0x51` 版图指令的完整语义仍 Open（pro00 的 `ev901a0.iph` 与 `ev0002` 换景依赖它，首帧不依赖）；Office 轮询链与 `ground+7` 跳表保持未知，留实现叶回填。

### 7. 未知项（显式）

- `flag 0x0006`（bank8）的写入者：352 脚本无 `26/27 80 06 00` 字面形态；`0x66`（`0x407a3f` 名称置位）等间接路径未排查——决定 `ev0002` 开场对话是否在新档播放。
- `MessageWnd` 确认后的选项几何、`0x408816` 四目标与恢复地址写回点。
- AGS 文本光栅化的确切调用点、「黑体/宋体」选择规则；GBK 字体资产不在游戏目录（Android 交付须宿主/内置 CJK 字体，风险项）。
- `0x50/0x51` 版图 operand 语义（03.11 已列，本叶不闭合）。
- Office 轮询链 `0x41fbf9`→`0x4201e9` 的 mode 0..3 分派（0=`OfficeTarget`、1=`0x41afd2`、2=`0x41ee20`、3=`0x401217`）与按钮命中语义。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| VFS 归档解析位置 | 复用共享 `aoi/vfs`，零改动 | 共享已有且覆盖 19/19 归档；重建即第二真相 | 在 `crysirror-aoi::archive::VfsArchive` 重写（D2 原文）——重复实现，违背 adopt「不私有化通用机制」 |
| BOX8 归档位置 | `crysirror-aoi::archive::BoxArchive`，不触 `crysirror-formats-arc` | T 禁改共享 crate；BOX 为 Aoi 专有容器，非通用机制 | 加入 `formats-arc` 共享注册表——越 T，须 ADR 0105，列为上游后续候选 |
| BOX XOR 密钥 | profile 常量 `0x5F`，附六字节证据 | 352/352 自证；GARbro 无版本 8 密钥 | 从 `AGS.dll` 逆向取密钥表——成本高；留作 03.1 交叉验证项 |
| 图片与音频解码 | 全部走共享 id（iph/agf/aog），适配器只做 `media.rs` 薄封装 | 同上；薄封装有 VM 图片与音频两族 syscall 共用 | 私有 `decode_agf`/`AogDecoder`（D2 原文）——重复实现 |
| 未知操作码 | 携 PC 可见失败，不入正常分派 | adopt 契约「unknown denominators remain explicit」 | 静默跳过或记为 no-op——违背「allowlist is not an implementation」 |
| Indeo 5 视频 | syscall 实现控制流契约，帧解码登记共享缺口（ADR 0105） | 共享无 `iv50` 解码器 | 略过视频 syscall——成为静默忽略命令 |
| 真实数据验证形态 | `examples/aoi_census.rs` 环境变量门控（未设即报错），证据记 `docs/validation/aoi.md` | 游戏数据不可入仓；沿 `ws2_census.rs` 先例 | 入仓 fixture——违反不分发游戏数据 |
| 操作码分母超限 | 03.1 回报后停在 ◉，拆「归档层 PR + VM 层后续变更」 | D6 | Ω 单方缩小契约（✗R29） |
| 标题→菜单的实现层（03.11） | 原生 Title 任务链（四段，`0x409d92`→`0x409e59`→`0x409eaf`→`0x409f11`→`0x40a1a9`） | 标题为原生任务，脚本零 `Title` 引用（352/352 实测）；只补绘制不改链等于保留静态死帧 | 以脚本 syscall 伪造菜单——无原生证据，且与 `boot_title` 已有契约冲突 |
| 输入消费位置（03.11） | `Machine` 内保留等待计数器与三掩码，`step(InputFrame)` 逐 tick 复评 `_CTaskWait` 谓词 | 谓词语义即「v tick 或掩码命中」，不引入共享 `VmYield` 新变体（T 零改动） | 给 `crysirror-core` 加 `WaitInputOrFrame`——越 T，且核心已有等价能力 |
| 面板/记录表实现层（03.11） | 适配器内 `UiPanel`/`Ground` 数据结构 + 既有 `PutVisual` 下发 | 复用共享图像/文字/合成；按钮命中几何是原生语义而非通用机制 | 新建共享 `crysirror-ui-button` crate——越 T，须 ADR 0105 |
| `0x73`–`0x76` 语义未闭合 | 维持具名 `Open`（WARN 一次 + 可见失败），只冻结 RVA 与布局 | adopt 契约「未知不得静默跳过」；反事实：强行派发会伪造控制流 | 猜一个语义派发——与 `0x0a` 停点同类错误 |
| 等待单位（03.11） | tick 粒度（谓词每 tick 自增），`VmYield::WaitUntil` 仅用于纯时间等待 | `0x10004483` 静态证据只支持计数；毫秒读法无调用点支撑 | 沿用 `aoi.md` 的「毫秒」推断——与谓词计数矛盾 |
| GameStart 的适配器模型（03.12） | 原生三帧任务链：开 `pro.box/pro00.txt` 子脚本 + 分配 `Office` 任务后自释放；脚本 halt 不结束会话 | 指令原文 `0x422d0e`/`0x422d72`/`0x422d62`；反事实：保留「halt 即 finished」则 enter 后必 Stopped（真机 change=0.0004 已示） | 维持「GameStart = 单脚本执行」（03.7/03.11 现行）——会话提前结束，与原生任务分配不符 |
| `0x38` 缺省容器（03.12） | absent = 当前脚本所在容器 | `0x4040dc`→`0x402334`→`0x4024b7`→`0x4399f0` 的容器名内联证据链；`pro00` 的条件开与 `open00` 的开 `open01` 依赖它 | 维持 03.4 的「不能解析」——`pro01/02/03` 与 `open01` 永不开启，首场景链断 |
| `0x33` 操作数形态（03.13） | u32 + 三个 tagged 值（census 表 `[W,V,V]` 更正为 `[W,V,V,V]`） | handler `0x403ee7` 三次 `0x40562d`；retail 306/306 为 `(str,absent,absent)`，同字节数但对立即数形态只有三值可表达 | 沿用 `[W,V,V]`——选项 `v2/v3` 立即数无法编码 |
| 文本渲染（03.13） | 共享 text 服务 + 宿主 CJK 字体；不移植 GDI | AGS 用 `CreateFontA`/`ExtTextOutA`，字体表「黑体/宋体」非游戏资产；adopt 禁私有渲染器 | 复刻 GDI 光栅化——第二套文字渲染，违背 adopt |

## 03.15 游戏内存档/菜单入口（2026-12-07）

只读静态取证；证据等级同 03.11：✅ 自 `Dragon.exe`/`AGS.dll` 指令与数据原文读出（VA = 映像基址 `0x400000`；AGS 基址 `0x10000000`），❓ 推断，未证写「未知」。复跑脚本（只读游戏目录，产物只落 /tmp，游戏文本不入仓）：`/tmp/aoi-static/pe.py`（PE 节表/导入/导出 + capstone 5.0.7 反汇编）、`/tmp/aoi-static/scripts.py`（VFS→BOX8→AOIEV8 提取与字符串堆；`python3 scripts.py` 输出 `scripts 352`）、`/tmp/aoi-static/census_layout.py`（操作数布局）；本节省略的逐指令清单由两脚本重放。

### 1. 确认后的脚本走向（✅ 逐单元）

`pro00.txt`（418 B）的 OP 询问段（`0x175`–`0x18d`：两条 `0x33` 目标 `0x18e`/`0x1a0`、`0x30` 提示、`0x31`）之后：

| 单元 | 字节 | 语义 |
| --- | --- | --- |
| `0x16b` | `0a 80 37 80 40 ff 8e 01 00 00` | flag `0x8037` 为真 → 跳 `0x18e`（跳过询问）；否则落 `0x175` |
| `0x18e` | `38 10 00 00 00 00 04 14 00` | `0x38 0 "open.box"` → **open.box/open00.txt** |
| `0x197` | `26 80 37 80` | 置 flag `0x8037` |
| `0x19b` | `02 a0 01 00 00` | 跳 `0x1a0`；`0x1a0: 06 06` 结束（同时是「不看」目标） |

`open00.txt`（9 B）= `38 10 01 00 00 00 01`（`0x38 #1 absent`，当前容器条目 1 = **open01.txt**）+ `06 06`。

`open01.txt`（22,709 B：代码 5,096 B + 字符串堆 17,613 B）是 OP/引子脚本：1,390 单元 = 638×`0x30`、386×`0x31`（逐行确认）、160×`0x32`、33×`0x52`/`0x53`、28×`0x50`/`0x51`、10×`0x40`+1×`0x41`，以及 `0x237` 的 `0xe1 "dragon.avi"`（Indeo 5，共享无解码器，ADR 0105）；尾部 `06 06`。**确认之后没有任何存档/菜单 UI，只有连续确认的引子文本与 OP 影片。**

Office 第二帧（03.12）同时按槽 0 开 `ev0000.box/ev0000.txt`；`ev0000.txt` 是日次/flag 分发器（首查 flag `0x0006`、计数 `0x000b`/`0x000a`，尾部 `0xd37` = BGM 2 + 结束），新档走 `0xd37`。`ev0000` 链无存档 UI：352/352 脚本字符串堆无 `sav_*`/`sys_*`/`dragon.sav` 引用，64 个定义操作码无存档/读档 op；含 save 字样的 4 个脚本（`mk0030` 未采用台词、`setu001` 体验版说明、`end001` staff、`open01` 影片名）都是剧情/说明文本，均不在 `ev0000` 链上。

结论：交付 save 步「确认后无可点击存档入口」的根因是入口不在脚本层，在 **Office 的原生按钮栏**（§2）。

### 2. 存档入口的原生形态（✅ 除注明）

1. **Office 按钮栏**（`0x41f1ac` init、`0x41f74d` 第二帧、`0x41f8ba` 尾段、`0x41fbf9`→`0x41fc80` 轮询）：
   - init 创建 `ofc_b00..b08`（170×90，i<9）与 `ofc_c00`（64×128，`work+0x2c`）；`ground+0x19e == 0` 时再建 `ofc_c02`（81×62，`+0x34`，存档键）与 `ofc_c03`（82×62，`+0x38`，读档键）；无条件建 `ofc_c04..c08`（`+0x3c`..`+0x4c`）与 `ofc_a0*` 状态件；全部 `_AgsSpritePossoffsetSet(sprite, 0, 0x1e0)`（收起）。`ground+0x19e` 仅 `0x409a5c` 启动置 0；352 脚本对 `0x19e` 的 flag/变量写法（`26/27 80|82 9e 01`、`20/22/80/82 9e 01`）零命中。
   - 尾段 `0x41f8ba`：清 `ground+0x47602`；i<9 时按 `ground+0x47606+i` 显示/隐藏 `ofc_b`，可见项 `_AgsSpritePossSet(sprite, 0xe, 0xf + i*0x31)` + `_AgsSpritePossoffsetSet(sprite, 0, 0x1e0)`；HUD 数字 `0x422e0a`；转 `0x41fa9f`（收起动画段）。
   - 轮询 `0x41fc80`：`_MTaskAgsexButtonRun(panel,&out)`；`out[0]`（命中项绑定的精灵句柄）与 `work+4+i*4`（i<9，b 栏）比较 → 记 `work+0x1e4`、转 `0x41fe50`；与 `work+0x2c` → `0x424013(1)` **SystemWnd**；`work+0x34` → `0x421b10(1)` **GameSave 存档窗**；`work+0x38` → `0x421b10(0)` **GameSave 读档窗**。展开段 `0x41fe50` 以 `_DTaskSpriteDirectionB@20` 滑动 b/c/状态三组，收起段 `0x41fa9f` 反向；`0x41fd99` 另以 `_MTaskAgsexButtonGet(panel, work+0x4c, &rect)` + `_MTaskAgsexButtonEntryBt` 建展开热点。标题轮询 `0x40a1a9` 的 `+0x08` 亦调 `0x421b10(0)`（标题只提供读档），`+0x0c` 调 `0x424013(0)`。
   - 命中的原生来源：`_MTaskAgsexButtonRun`/`RunHit`（`0x10001794`/`0x100017ed`）→ `0x100197df` → `_AgsSpriteHitPoss@12`（`0x1001195a`）→ 矩形体 `0x100119e5`（由精灵当前矩形字段构造 `x1/y1/x2=x+w-1/y2=y+h-1`）→ `_AoiRectHitPoss@12`（`0x10009889`：`x1≤px≤x2 ∧ y1≤py≤y2`，含边界）。收起态 bar 精灵在 possoffset (0,480)，其矩形在屏外 → 不可点；展开热点的矩形来源 ❓。
2. **GameSave 原生任务**（`0x421b10(arg)`；init `0x421b66`、第二帧 `0x421f23`、teardown `0x421b44`；任务块 `0x44700` B）：
   - arg≠0 = 存档窗，arg=0 = 读档窗（`0x421be2` 选字母 `'c'`/`'b'`）。精灵：`sav_a00` 120×93、`sav_a01` 104×93、`sav_%c00` 640×480（`sav_c00`/`sav_b00`）、`sav_%c12` 140×90、十槽 `sav_%c01..c10` 30×96（`_AgsSpritePossSet` 到 `(0x142, i*0x2b+0x2a)`）、十行 `sav_%c11` 312×132；确认键绑 `+0x444d4`（id `0x14` 存档/`0x15` 读档），取消键绑 `+0x444d0`（id `0x16`）。
   - 状态：`work+4` 页（初 -1）、`work+8` 槽、`work+0xc` 选中槽（初 -2）、`work+0x10+slot` 占用字节、`work+0x74` 载入成功标志；页 -1 时 `0x43a468(&hdr)` 建头并把 `ground+0x33a0` 的 `0x11114` dword 快照进 `work+0x78`（`0x42236c`–`0x422380`）。
   - 槽文件 `dragon.sav\dragon%02d.dat`（`0x4491d8`）：**存档** `0x4228ec` 调 `0x408d60(name, ground+0x33a0, 0x44450)`——容器编码 `0x434b40`（`0x408db6`）+ 逐字节 XOR `0x94`（`0x408e38`）+ `CreateFileA`/`WriteFile`（`0x408df5`/`0x408e54`）；**读档** 选中槽时 `0x422405` 调 `0x408f3f(name, work+0x78, 0x44450)`——`_AoiVfsCreateFile` + XOR `0x94`（`0x408fca`）+ 容器解码 `0x438130`（`0x408ff2`；13 B 头 `{u32,u32,u32,u8}`、5 B 块头 `{u32,u8}`、子码 `0x4392b0`/`0x438f69`/`0x438d10`，解压长度必须恰为 `0x44450`），确认键后 `0x4228af` 把 `work+0x78` 拷回 `ground+0x33a0`、`_AgsTaskFreeChildAll(0)`、`GameStart(0)`。
   - 返回：`_AgsKeyTrg & 0x1002`（`0x42275f`；SystemWnd 同掩码 `0x4244b2`）= 右键或 Esc；左键只选槽/确认。
3. **SystemWnd 是声音设置窗，不是存档**（`0x424013`，init `0x424066`）：640×480 `sys_a00` + 26×`sys_b%02d`（`sys_b00..b25`）+ `sys_c00..c02`（222×135）+ `sys_d00..d02`（58×464 长条）+ 6 个 `EntryBt` 矩形；轮询动作仅 `_AgsSoundBgmGet/Set`、`_AgsSoundWaveModeGet`、`_AgsSoundWaveVolumeGet/Set`、`_AgsSoundWavePlayPermitOn/Off`、`_AgsSoundCddaDriveGet`（`0x424794`–`0x424dd9`）。**无存档/读档项**。
4. **输入位表**（✅，`_AgsKeyRun` `0x100077ca` 经 `GetAsyncKeyState` `0x10023310`）：bit0=VK_LBUTTON、bit1=VK_RBUTTON、bit4..7=↑↓←→、bit8=Apps、bit9=Shift、bit10=Enter、bit11=Space、bit12=Esc、bit13=Ctrl、bit14=Alt、bit16+=F1..；宿主 `InputFrame` 的 `MOUSE_LEFT`（bit16）经 `vm.rs::ags_button_bits` 移到 bit0。故 `0x1403`（bit0/1/10/12）=左/右/Enter/Esc（MessageWnd 确认），`0x1002`=右/Esc（窗口返回），`0x2000`=Ctrl（`0x07` 等待掩码）。

### 3. adopt 实现方案（03.15b 叶）

1. `native::OfficeTask` 补轮询链：可见 b 项按 `ground+0x47606+i`（原值透传）、c 栏三入口（`+0x2c`/`+0x34`/`+0x38`，`ground+0x19e == 0` 才建项，与 `ui::Ground::second_button` 同字节）；收起/展开两态；命中模型沿用 03.11 §7 的「共享解码 extent 按项序堆叠」，native 矩形与滑入曲线维持 ❓（aoi.md 标「模型非原生矩形」）。
2. 新增 `native::SaveTask`（GameSave）：共享 `aoi/iph` 解码 `sav_*`（全部在 chip.vfs、无重名）、`PutVisual` 下发、十槽/页与 `0x421f23` 状态；存档写/读档读经 `save.rs` 容器与 `HostServices::storage(client)` 可写命名空间（`dragon.sav/dragon%02d.dat`；读取先 storage 后回退只读挂载）；读档走 `GameStart(0)` 回装地面块。`SystemWnd` 只实现入口与首帧（声音项逐项行为留后续叶，⊘ 冒充 config 判据）。
3. 共享零改动：⊘ 新 `Command`/`VmYield` 变体、⊘ 私有渲染/解码/压缩轮子进共享 crate；图像/文本/音频/字体全走共享能力；存盘只落宿主可写命名空间。
4. 失败可见：缺 `sav_*`/`ofc_c03` 具名失败（⊘ 空窗）；容器头/长度/子码不符具名拒绝（⊘ 部分写）；页/槽越界具名拒绝；`ground+0x19e != 0` 时两键不建（原生语义，不补 UI）。
5. 快照：`SaveTask` 相位/页/槽/占用表/快照块入 `AOIVMS` 快照（schema +1，旧快照具名拒绝）。

### 4. 与交付 15 项的关系

- 本门覆盖：**save**（Office `ofc_c02` → GameSave(1) 十槽写盘）、**load**（Office `ofc_c03` / 标题 `+0x08` → GameSave(0) → `GameStart(0)`）。
- 部分覆盖：**config** 的入口（`ofc_c00` / 标题 `+0x0c` → SystemWnd 声音设置）随本门呈现；逐页/滑条行为与判据留后续叶。
- 不覆盖（具名）：backlog、auto、skip、return_title、choice、page、transition——未取证到对应原生入口。`dragon.red`（`ARead8\0\0` 读文 DB；写者 `0x406960`，删后重写 `0x4062ec`）提示「已读」数据面存在，查看 UI 未定位（❓）；return_title 未在 SystemWnd/GameSave 找到分派。
- 交付其余项（title/enter/first_line 已过）不重开。

### 5. 未知项（显式）

- `0x100119e5` 的矩形字段语义（possoffset 是否并入）与 `0x41fe50`/`0x41fa9f` 的 `_DTaskSpriteDirectionB` 参数曲线 ❓。
- 容器子码 `0x4392b0`/`0x438f69`/`0x438d10` 的算法与 13 B 头第二/三字段语义；`dragon.dat`（写长 `0x339c`，首 u32 = `0x339c`；读 `0x423f50`/写 `0x423e30`）字段表 ❓。
- `work+0x4c` 展开热点矩形来源与 `0x41fd99` 的四项比较语义 ❓。
- `ground+0x19e` 的上游语义（只证启动写 0；标题第二键与 Office 存读键同门）❓。
- 触屏无右键/Esc：读档窗返回只走槽位确认或宿主映射 Esc（交付风险，叶内具名）。

## 03.19 Aoi 交付项第一批（2026-12-07）

只读静态取证与实现记录（分页/快存/配置/回标题四项；第二批 backlog/auto/skip/choice/page/transition 不在本节）。证据等级同 03.11：✅ 自 `Dragon.exe`/`AGS.dll` 指令与数据原文读出（VA = 映像基址 `0x400000` + RVA；AGS 基址 `0x10000000`），❓ 推断，未证写「未知」。

### 1. 四结论

| 交付项 | 结论 | 实现面 | 证据 |
| --- | --- | --- | --- |
| 翻页（page） | ✅ 原生十页签 × 十行 = 100 槽，已实现 | `save::{SLOT_PAGES, SLOT_TOTAL}`；`native::SaveTask` 页签/行框/百字节占用表；`ui::Ground` `+0x34` 页缓存；`0x44450` 块外的页值随会话保留 | `0x421e59`（十行框 `sav_%c11` `(0x142, 0x2a + i*0x2b)`，312×132 重叠 → 一 stride 为行命中带）；`0x4227c6`（页签命中存 `ground+0x34`）；`0x421f23`（刷新读 `ground+0x34` → `work+4`，按 `page*10+i` 探 `dragon%02d.dat`）；`0x422354`/`0x422321`（`work+0xc = page*10+row`）；`0x4228ec`（存档名零基 `page*10+row`）；`work+0x10..work+0x74` 百占用字节（0 未探/1 存在/0xff 缺失，`work+0x74` 载入标志） |
| 快存/快读（quicksave/quickload） | ⊘ 原生不存在（具名 absence），不写适配器代码 | 无 | `0x421b10` 的分派点只有两处：标题轮询 `0x40a1a9` `+0x08`（`GameSave(0)`）与 Office 轮询 `0x41fc80` `work+0x34`/`work+0x38`（`GameSave(1)`/`GameSave(0)`）；SystemWnd `0x424794`–`0x424dd9` 仅声音项；352/352 脚本串堆无 `sav_*`/`sys_*`/`dragon.sav` 引用、64 定义操作码无存读 op（03.15 §1 实测）；`chip.vfs` `sav_*` 28 条即全部存档精灵（03.17 实测）；`_AgsKeyRun` 位表无专用快存键路径（上述轮询只测 `0x1002`/`0x1403`） |
| 配置（config） | ✅ 声窗声音项 BGM/SE 音量已映射共享音频增益 | `native::SystemWndTask::set_sound_option`（`SYSTEM_VOLUME_ITEMS` 0=BGM/1=SE，`0..=0xf` 夹取，`gain_milli = v*1000/0xf`）→ `Command::SetAudioGain` 通道 0/1；`AoiVm::set_system_sound_option` 为宿主入口 | `0x42493c`–`0x424aab`（`_AgsSoundBgmVolumeGet/Set(-1, v)`）；`0x424b82`（`_AgsSoundWaveVolumeGet/Set(0x80000002, v)`）；`0x42498a`（`_AoiMathLimit(0, 0xf, v)`）；`sys_d00..d02` 滑条柄 |
| 回标题（return_title） | ✅ Office 开窗的 `sys_c01` 确认 → 重入 Title 链；同窗 `sys_c02` 结束会话 | `SystemWndTask::tick` → `SystemTick::{Close, ReturnTitle, EndGame}`；`Machine::return_to_title`（清 Office/脚本帧/窗口，保留 ground 块，起四段 Title 链）；`AoiVm` 对 `Halted` 置 `finished` | `0x424f95`/`0x42501d`–`0x425032`（「要返回标题画面吗？」`0x44958c` → `_AgsTaskFreeChildAll(0)`）；标题开窗在 `0x424fbd` 直接关；`sys_c02` 「要结束游戏吗？」`0x4495a4` → `_AgsexSystemEnd`（`0x424fc9`/`0x425006`）；退出键绑 `work+0x80/+0x84/+0x88`（按钮 id `0xe2/0xe3/0xe4`，`0x4241a0`–`0x424296`） |

### 2. adopt 与失败策略

- 共享零改动：音量走既有 `Command::SetAudioGain`；⊘ 新 `Command`/`VmYield` 变体、⊘ 私有混音/渲染/解码轮子。
- 适配器模型（native 未解码处具名）：页签与退出键矩形为「共享解码 extent 按创建序堆叠」（native `EntrySp` 放置 ❓）；两个 yes/no 消息框（`0x420630`，应答 `_AgsTaskCchildMsg`）折叠为按钮按下即确认；`return_to_title` 是问题文本「要返回标题画面吗？」的模型——解码源只证 boot 安装器创建 Title（`0x409d51` 单调用点），不证原生重入路径。
- 失败可见（⊘ 静默）：`ground+0x34` 页越界、`0x422354` 行越界、未知声音项代码均具名失败；`AOIVMS6` 旧快照（含 `AOIVMS5`）具名拒绝；窗口资产缺失沿用 03.17 具名失败。
- 具名 absence：快存/快读无原生入口（§1 证据面）；交付步骤映射最近原生路径（GameSave 存/读：标题 `+0x08` 或 Office `ofc_c02`/`ofc_c03`）或具名 skip，⊘ 伪造菜单。
- 快照 schema `AOIVMS6`：+ 百槽页状态（page、百占用字节、十行框、十页签、`ground+0x34`）+ SystemWnd mode/volumes/exits。

### 3. 分页实测计数

- 合成夹具：10 页签、10 行框/页、100 占用字节、槽名 0..99 零基；`dragon90.dat`（page 9 row 0）经 `HostServices::storage` 写入并回读为同一 `0x44450` 地面块。
- 真实数据：`sav_*` 28 条 `.iph`（a00/a01、b00..b12、c00..c12，03.17 `strings -a chip.vfs` 实测）覆盖页签/行框/确认键全组；页面切换与占用探测不触碰游戏目录（只读挂载仅作读回退）。

### 4. 复跑命令

`cd /tmp/wt-integration && export PATH="$HOME/.cargo/bin:$PATH" && cargo test -p crysirror-aoi --release --test adapter 2>&1 | tee /tmp/p2a-aoi-0319.log | tail -1`；逐名 grep 六锚（正锚 `aoi_save_pages_switch_across_ten_page_tabs`、`aoi_system_window_applies_proven_sound_options`、`aoi_system_window_office_exit_returns_to_title`；负锚 `aoi_save_page_out_of_range_fails_by_name`、`aoi_system_window_unknown_option_fails_by_name`、`aoi_system_window_end_game_halts_the_session`）与共享 crate 零守卫（`git diff --name-only fork-main-integration...HEAD -- crates/crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc}` 为空）。整 crate 回归 `cargo test -p crysirror-aoi --release`。

### 5. 未知项（显式）

- 页签/退出键的 native `EntrySp` 矩形 ❓；行框 312×132 与一 stride 命中带的取舍为适配器模型（native 命中体 `0x100119e5` ❓）。
- `sys_b*` 源/开关项（`_AgsSoundBgmGet/Set(0..2)`、`_AgsSoundWavePlayPermitOn/Off`）与 `sys_d*` 滑条矩形未映射；voice 组 `0x80000001` 无第二波形通道，保持具名。
- 两消息框的 UI（`0x420630`）未移植，只实现其确认分支的后果。
- 触屏无右键/Esc 的窗口返回缺口沿 03.15b（交付风险，叶内具名）。

## 03.20 Aoi 交付项第二批（2026-12-07）

只读静态取证与实现记录（backlog/auto/skip/choice/page/transition 六项）。证据等级同 03.11：✅ 自 `Dragon.exe`/`AGS.dll` 指令与数据原文读出（VA = 映像基址 `0x400000` + RVA；AGS 基址 `0x10000000`），❓ 推断，未证写「未知」。复跑：本节 RVA 可由 `/tmp/aoi-static/{pe.py,scripts.py}`（capstone 5.0.7 反汇编 + VFS→BOX8→AOIEV8 提取）重放，游戏目录只读、文本不入仓。

### 1. 六项结论

| 交付项 | 结论 | 实现面 | 证据 |
| --- | --- | --- | --- |
| 回想（backlog） | ✅ `LogWnd` 任务 `0x401217` 已实现 | `native::LogWnd`（20 行可见、一页 `0x14`、`0x1002` 关闭）；`ui::Ground` 会话历史 500 行（`0x4010de` 行表 `ground+0x2fe4` + 字符区 `ground+4` + 游标 `ground+0x2fe0` 于 `0x2fda` 回绕）；开窗时 `0x408859` 把说话人/`0x30` 行/空格追加进历史（`0x40897c`/`0x408beb`/`0x408c3c`）；`0x401000` 切 `<`/`>` 标记并按 `0x30` 字节切行；消息窗 `mes_a05` 命中开窗（`0x407fe2`，`ground+0x3f5ec` 实参）；快照 `AOIVMS7` 带历史与开窗态（`AoiVm::snapshot_schema=7`） | `0x401217` 分配（init `0x4012a3`、teardown `0x401253`、大小 `0x17c4`、名 `0x4450b4`）；init 置 `+0x17a8=0`/`+0x17ac=0xa`/`+0x17b0=1`/`+0x17b4=0x14`；精灵 `log_a00.iph`×2/`log_a01`/`log_a05`/`log_a06`（`0x445054`..`0x445084`）；`0x4010de` 行表 500×u32 与 `rep stosd` -1 初值；`0x408859` 三处 `0x401000` 调用 |
| 自动（auto） | ⊘ 原生不存在（具名 absence），不写适配器代码 | 无 | `0x407dd0` 轮询只读 `_AgsTaskGroundWorkGet`/`_AgsKeyTrg`（`0x4420e0`）/`_AgsKeyCnt`（`0x4420d8`）/`_AgsKeyWheel`（`0x442100`），无帧钟/计时器；`mes_a03..a07` 五个面板项恰五路处理：`mes_a03` 切 `ground+0x47601`（`0x407f62`）、`mes_a04` `_CTaskWait(-1,0x1c03,0,0)`（`0x407f97`）、`mes_a05` 开 `LogWnd`（`0x407fe2`）、`mes_a06` 重播语音（`0x407fff`）、`mes_a07` 开 SystemWnd（`0x40801c`），均不无输入自动推进；`ground+7` 是打字机速度档（`0x408816` 四目标 `0x408129`/`0x4081f2`/`0x4082bb`/`0x40837f` = 帧计数 mod 1/2/5/8），唯一写者 `0x423e15`（`dragon.dat` 写者，值 2）；352/352 脚本串堆的 `自動`/`快进` 均为台词内文字 |
| 快进（skip） | ✅ 已实现（掩码即全部机制） | `MESSAGE_CLOSE_TRG_MASK=0x401`/`MESSAGE_SKIP_CNT_MASK=0x2000`/`MESSAGE_SKIP_RIGHT_MASK=0x2`；`MessageTask::confirmed` 接受 `Trg&0x1403`/`Cnt&0x1002` 与三掩码并集 | `0x408484`–`0x4084aa`（另内联于 `0x408052`–`0x408078`）：`_AgsKeyTrg & 0x401` 或 `_AgsKeyCnt & 0x2000`（Ctrl）/`_AgsKeyCnt & 0x2`（右键）即关窗；无独立 skip 状态字段 |
| 选项（choice） | ✅ 已实现（行矩形为模型） | `MessageTask::option_rows`/`hit_option`/`choice`；`0x33` 标签进独立选项缓冲（`[ebp-0x10]`，`<u>`+标签+`\n`），不进 `0x30` 行缓冲（`[ebp-0x14]`）；命中把下标交给父任务、父任务夹 `_AgsTaskCchildMsg` 为 `0..count-1`（空=0）并落到 `interp+0xf0[i]`；`v2/v3` 增量写（`0x403051`）指针空间未解码→具名 WARN 不应用 | `0x4084cd`–`0x4087be`：`mes_b00.iph`（`0x44675c`）为单、`mes_b02.iph`（`0x44676c`）逐行（`work+0x7c[i]`），起点 `count*10` 夹 `0..=0x1e0`（`0x408533`）；`0x4087e5` `_AgsTaskPearentMsg(i)`；`0x402fe7`/`0x402ff1` 夹取；`0x403006` 写回 `interp+0xf0[i]`；`0x403f26`–`0x403f56` 选项缓冲；retail 306/306 `(str,absent,absent)` |
| 翻页（page） | ✅ 已实现（宿主键映射为模型） | `LogWnd::tick`：`PAGE_UP`/`PAGE_DOWN` → `work+0x7ec`/`work+0x7f0` 两按钮（±`0x14`），AGS 位 `0x10`/`0x20`（↑/↓）→ 单行 `work+0x7e4`/`work+0x7e8`；`_AgsexScroolBarPoint` 夹 `0..=total-20` | `0x401b19` 轮询：`0x401c35`（`trg&0x40000000`）→`0x401d5a` 命中 `work+0x7ec`，`0x401d7e: sub ecx,0x14`；`0x401c5b`（`trg&0x80000000`）→`0x401da4` 命中 `work+0x7f0`，`0x401dbf: add ecx,0x14`；`0x401bed`/`0x401c11` 单行键（`0x401cfe: sub ecx,1`）；滚轮 `0x401c82`；`0x401cc4` 命中 `work+0x7e0`（`log_a01`）链 `0x401e5d` 关闭动画；`0x401bc7` `trg&0x1002` 强制关闭按钮；夹取 `0x10002f50`；`InputFrame` 无滚轮通道（记录为 Open） |
| 转场（transition） | ✅ 已实现 family `0xa` digit 1（其余具名失败） | `native::Transition`（strength 步进 rate 2、cap `0xf`、`alpha=strength*255/0xf`）；Title 卷动段每帧把 alpha 进 territory tint（`0x409d92` 的 `(0xb,0xffff)`）；`from_progress` 供快照重建 | `_AgsTerritoryChangeEffect`（`0x100101b8`）写 `territory+0xd0/+0xd2`；`_AgsSpriteRun`（`0x1000f22a`）→`0x10011ee0` 拆分 `10*family+digit`（`0x10011ef4`）→ family `0xa` `0x10011fe9`；rate 表 `0x10011ff1` digit 1=2；cap `0x100120a3`；digit 1 延迟 30 ms（`0x10012158`，`_AgsSleep(0)` 轮询）；`param 0xffff` 跑完（`0x10012119` 仅在 <0xffff 时重置）；Office 首帧 `0x41f1ac` 同轮 |

### 2. adopt 与失败策略

- 共享零改动：⊘ 新 `Command`/`VmYield` 变体；回想/选项行全部走既有 `PutVisual`/`RemoveVisual`（共享 text 服务 + `SIMPLE_TEXT_LAYOUT`），关闭走 `RemoveVisual`；转场只改既有 Sprite tint；⊘ 私有渲染/文字/解码轮子。
- 适配器模型（native 未解码处具名）：LogWnd 行矩形 `LOG_LEFT/LOG_TOP/LOG_WIDTH/LOG_LINE_HEIGHT`（`log_*` 精灵几何 ❓）；`mes_b02` 选项行矩形（命中体在 vtable 后，03.11 §7 ❓）为 `MESSAGE_WIDTH` 宽一行高、堆在文本行下；历史按字符而非 GBK 字节切 `0x30`、额外按 `\n` 分行、语音引用不进可见行；`PAGE_UP`/`PAGE_DOWN` 映射 `log_a03` 两按钮（AGS 位 30/31 的 VK 未反解）；转场不做双屏交叉淡入、不睡眠（tick 粒度），只做版图 tint。
- 失败可见（⊘ 静默）：`Transition::from_effect` 对非 family `0xa`、非 digit 1、负数效果字具名失败；第 11 条 `0x33` 具名 `0x403ff1`；log 按钮无左键不动作；`v2/v3` 非零只 WARN（`0x403051` 指针空间未解码）；`AOIVMS6` 旧快照具名拒绝。
- 具名 absence：auto 无原生入口（§1 证据面）；交付步骤映射重复确认或具名 skip，⊘ 伪造自动模式。
- 快照 schema `AOIVMS7`：+ 会话历史行（`0x44450` 块外）与开窗 `LogWnd`（top、visual ids）；`AoiVm::snapshot_schema = 7`。

### 3. 复跑命令

`cd /tmp/wt-integration && export PATH="$HOME/.cargo/bin:$PATH" && cargo test -p crysirror-aoi --release --test adapter 2>&1 | tee /tmp/p2a-aoi-0320.log | tail -1`；逐名 grep 十锚（正锚 `aoi_backlog_window_pages_the_session_history`、`aoi_backlog_page_keys_scroll_by_the_native_step`、`aoi_message_choice_rows_resume_at_the_tapped_option`、`aoi_held_skip_keys_close_the_message_window`、`aoi_title_transition_ramps_the_territory_fade`；负锚 `aoi_backlog_button_needs_a_left_press`、`aoi_backlog_scroll_clamps_at_the_history_edges`、`aoi_message_choice_table_over_the_limit_fails_by_name`、`aoi_held_shift_does_not_close_the_message`、`aoi_transition_rejects_unmeasured_effects`）与共享 crate 零守卫（`git diff --name-only fork-main-integration...HEAD -- crates/crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc}` 为空）。整 crate 回归 `cargo test -p crysirror-aoi --release`。

### 4. 未知项（显式）

- `log_*` 精灵的 `EntrySp` 矩形与 `mes_b00`/`mes_b02` 行矩形 ❓（命中体经 vtable 分派）。
- `ground+7` 速度档的上游写者除 `dragon.dat` 写者 `0x423e15` 外未见 ❓；打字机逐字显示未移植（`ground+0x47601` 开窗即置 1）。
- AGS 键位 bit30/31 的 VK ❓（`PAGE_UP`/`PAGE_DOWN` 映射为模型）；`InputFrame` 无滚轮通道。
- 转场其余 family/digit 的 rate/delay 表未解（`0x14`/`0x1e`/`0x82`/`0xa0`…/`0x208`… 有分派目标无参数行），一律具名失败。
- `0x408859` 说话人块追加的语音引用（`0x40894b`–`0x40895c`）在 LogWnd 中的渲染语义 ❓；适配器只保留 `@名` 行。

## 三锚（冻结）

- Ω 口径（2026-12-05，r2 处置）：过滤运行一律 `--exact` 且核对 `test result: ok. N passed`（N≥1）；空转绿不算；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`test_census_reads_synthetic_vfs_and_box`、`test_load_image_decodes_iph_to_surface`、`test_machine_reaches_first_wait_from_synthetic_script`、`test_mount_archives_lists_all_vfs_entries`、`test_open_audio_strips_aog_header_via_shared_decoder`、`test_readme_records_adopt_mode_and_profile`、`test_syscall_inventory_covers_all_profile_entries`、`test_validation_doc_separates_evidence_classes`、`aoi_title_menu_opens_after_scroll_and_dispatches_game_start`、`aoi_halted_input_consumes_pointer_and_key_masks`、`aoi_game_start_hands_over_to_office_and_first_scene`、`aoi_first_line_message_window_shows_prompt_and_advances` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`test_census_requires_game_dir_env`、`test_corrupt_box_index_rejected`、`test_truncated_vfs_entry_reports_names`、`test_unimplemented_syscall_fails_visibly`、`test_unknown_iph_subtype_fails_visibly`、`test_unknown_opcode_fails_with_pc`、`aoi_menu_command_before_panel_build_fails_visibly`、`aoi_game_start_missing_office_entry_fails_by_name`、`aoi_message_window_without_text_fails_by_name` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：逐叶真实生产入口 —— 03.1 `crates/crysirror-aoi/src/census.rs#census`、03.2 `crates/crysirror-aoi/src/archive.rs#mount_archives`、03.3 `crates/crysirror-aoi/src/media.rs#load_image`、03.4 `crates/crysirror-aoi/src/vm.rs#Machine`、03.5 `crates/crysirror-aoi/src/adapter.rs#register`、03.6 `docs/NATIVE_ADAPTERS.md#Aoi`（文档叶无代码入口，下游为适配器索引）、03.7 `crates/crysirror-aoi/src/native.rs#boot_title`、03.9 `crates/crysirror-aoi/src/archive.rs#owner_stem`、03.10 `crates/crysirror-aoi/src/archive.rs#audio_path`、03.11 `crates/crysirror-aoi/src/vm.rs#Machine`（面板/输入/等待谓词落 `Machine`，`AoiVm::step` 是唯一生产调用方）、03.12 `crates/crysirror-aoi/src/adapter.rs#dispatch`（GameStart→Office 移交的唯一生产入口）、03.13 `crates/crysirror-aoi/src/vm.rs#Machine`（文本缓冲/选择表落 `Machine`）；真实游戏目录经 `examples/aoi_census.rs` 调 `census::census`（目录取自环境变量 `AOI_CENSUS_GAME`，未设即具名报错；census 以 `key=value` 行输出汇总；下列命令为本机取值，他机自设）；本域 PR 自含宿主注册；适配器内无自有音频解码器；共享 crate 零改动 —— 验证：cd /tmp/crysirror-aoi && touch /tmp/p2a-aoi-ro.stamp && find "$HOME/Downloads/巢作龙/解压" | LC_ALL=C sort > /tmp/p2a-aoi-ro.before && AOI_CENSUS_GAME="$HOME/Downloads/巢作龙/解压" cargo run --release -p crysirror-aoi --example aoi_census 2>&1 | tee /tmp/p2a-aoi-census.log | tail -1 && grep -q 'vfs_archives=19' /tmp/p2a-aoi-census.log && grep -q 'vfs_entries=10599' /tmp/p2a-aoi-census.log && grep -q 'box_scripts=352' /tmp/p2a-aoi-census.log && find "$HOME/Downloads/巢作龙/解压" | LC_ALL=C sort > /tmp/p2a-aoi-ro.after && cmp -s /tmp/p2a-aoi-ro.before /tmp/p2a-aoi-ro.after && test -z "$(find "$HOME/Downloads/巢作龙/解压" -type f -newer /tmp/p2a-aoi-ro.stamp)" && grep -n "crysirror_aoi::adapter::register" crates/crysirror-launch/src/core.rs && ! grep -rlE 'symphonia::|lewton|vorbis::|ogg::' crates/crysirror-aoi/src && git -C /tmp/crysirror-aoi rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-aoi diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)"
