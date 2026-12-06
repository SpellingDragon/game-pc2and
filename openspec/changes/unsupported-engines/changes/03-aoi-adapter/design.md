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

## 三锚（冻结）

- Ω 口径（2026-12-05，r2 处置）：过滤运行一律 `--exact` 且核对 `test result: ok. N passed`（N≥1）；空转绿不算；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`test_census_reads_synthetic_vfs_and_box`、`test_load_image_decodes_iph_to_surface`、`test_machine_reaches_first_wait_from_synthetic_script`、`test_mount_archives_lists_all_vfs_entries`、`test_open_audio_strips_aog_header_via_shared_decoder`、`test_readme_records_adopt_mode_and_profile`、`test_syscall_inventory_covers_all_profile_entries`、`test_validation_doc_separates_evidence_classes`、`aoi_title_menu_opens_after_scroll_and_dispatches_game_start`、`aoi_halted_input_consumes_pointer_and_key_masks` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`test_census_requires_game_dir_env`、`test_corrupt_box_index_rejected`、`test_truncated_vfs_entry_reports_names`、`test_unimplemented_syscall_fails_visibly`、`test_unknown_iph_subtype_fails_visibly`、`test_unknown_opcode_fails_with_pc`、`aoi_menu_command_before_panel_build_fails_visibly` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：逐叶真实生产入口（03.11 为 `crates/crysirror-aoi/src/vm.rs#Machine`：面板/输入/等待谓词落 `Machine`，`AoiVm::step` 是唯一生产调用方）；真实游戏目录经 `examples/aoi_census.rs` 调 `census::census`（目录取自环境变量 `AOI_CENSUS_GAME`，未设即具名报错；census 以 `key=value` 行输出汇总；下列命令为本机取值，他机自设）；本域 PR 自含宿主注册；适配器内无自有音频解码器；共享 crate 零改动 —— 验证：cd /tmp/crysirror-aoi && touch /tmp/p2a-aoi-ro.stamp && find "$HOME/Downloads/巢作龙/解压" | LC_ALL=C sort > /tmp/p2a-aoi-ro.before && AOI_CENSUS_GAME="$HOME/Downloads/巢作龙/解压" cargo run --release -p crysirror-aoi --example aoi_census 2>&1 | tee /tmp/p2a-aoi-census.log | tail -1 && grep -q 'vfs_archives=19' /tmp/p2a-aoi-census.log && grep -q 'vfs_entries=10599' /tmp/p2a-aoi-census.log && grep -q 'box_scripts=352' /tmp/p2a-aoi-census.log && find "$HOME/Downloads/巢作龙/解压" | LC_ALL=C sort > /tmp/p2a-aoi-ro.after && cmp -s /tmp/p2a-aoi-ro.before /tmp/p2a-aoi-ro.after && test -z "$(find "$HOME/Downloads/巢作龙/解压" -type f -newer /tmp/p2a-aoi-ro.stamp)" && grep -n "crysirror_aoi::adapter::register" crates/crysirror-launch/src/core.rs && ! grep -rlE 'symphonia::|lewton|vorbis::|ogg::' crates/crysirror-aoi/src && git -C /tmp/crysirror-aoi rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-aoi diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)"
