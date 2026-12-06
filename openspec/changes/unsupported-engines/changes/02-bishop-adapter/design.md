# Design: 02-bishop-adapter

符号见 SKILL §〇。证据标注：✅ 实测确认（本仓/样本只读实测或源码原文）｜⚠️ 提及未确认｜❓ 推断。本文只定静态决策；未知分母由 02.1 回填，回填只增行不改锚名（✗R29）。

## ABI profile（02.1 建立，全程沿用）

| Profile ID | 识别证据 | 溯源身份 | 状态 |
|---|---|---|---|
| `bishop-bsa-v3` | 头 `BSArc`，version i16 @8 = 3，索引 V2 形制（12 字节项） | 15 个样本归档 ✅ | 已识别 |
| `bishop-bsa-v1` | version 1，索引项 0x28（名 0x20 定长） | GARbro `ArcBSA.cs` 原文 | 样本未触达；读取路径实现，状态标「未触达」 |
| `bishop-bsx-3.3` | 头 `BSXScript 3.3\0` | `data/bsxx.dat` SHA-256 `2693ce5050e619f9…` ✅ | 容器结构未知，02.1 解码 |
| 引擎二进制 | PE32 x86 | `kkmp.exe` `03abd735f4d2e844…`（疑加壳 ❓）；`data/Canvas.dll` `78617a55b79c426d…`；`kkmp.exe.org` `107bfb99454cdcdc…` 与前者何者为原生原件由 02.1 定 | 静态分析对象 |

原生画布、Lua 方言、启动序、存档格式均为 profile 参数，由 02.1 以证据回填；⊘ 以图片主流尺寸（1024×768）或共享库默认值代替证据。

## 技术要点

### 模块划分（`crates/crysirror-bishop/src/`）

| 模块 | 职责 | 落位的知识 |
|---|---|---|
| `archive.rs` | BSA 索引读取、`ArchiveFormat`/`Archive` 实现、`.link` 别名、`BSS-Composition` 层拆分、`register_formats` | 原生资源查找策略 |
| `image.rs` | BSG/GSA 像素解码、`ImageDecoder` 实现、`register_decoders` | 原生像素格式 |
| `script.rs` | `BSXScript 3.3` 容器解析 | 原生脚本容器 |
| `vm.rs` | `Machine`：共享 Lua 之上的执行策略、等待、通道、编码 | 原生执行/等待策略 |
| `system.rs` | 原生 Lua 绑定名录 `API` 与派发 `call_native` | 原生 syscall 契约 |
| `layout.rs` | `.layout`/`*anim_sc.txt` → 共享图层/动画服务 | 原生布局数据 |
| `save.rs` | 原生存档读写策略 | 原生存档策略 |
| `bootstrap.rs` | 启动序、`probe_archive`、挂载顺序 | 原生启动策略 |
| `adapter.rs` | `VmAdapter`/`VmFactory`、`register` | 引擎身份 |

`audio` 不设解码模块：样本音频全为 Ogg Vorbis ✅，解码/混音/通道走共享 `crysirror_audio`；适配器只保留通道族策略（bgm/voice/se 按归档来源分族，❓ 具体通道数由 02.1 定）。

### 函数签名（接口常数；实现须逐字一致）

```rust
// archive.rs
pub struct BsaFormat;                                   // impl ArchiveFormat；id() = "bishop/bsa"
pub struct IndexEntry { pub path: String, pub offset: u64, pub size: u64 }
pub struct Index { pub version: u16, pub entries: Vec<IndexEntry> }
pub struct BsaArchive { /* source, index, entries: Vec<ArchiveEntry> */ }
impl BsaFormat {
    pub fn read_index(source: &dyn AssetReader, names_limit: u32) -> Result<Index>;
}
impl BsaArchive {
    pub fn entry(&self, path: &str) -> Option<&IndexEntry>;
    pub fn read(&self, path: &str) -> Result<Vec<u8>>;   // 单条目整读，受 DecodeContext 字节上限约束
}
pub fn link_target(link_bytes: &[u8]) -> Result<String>;
pub fn composition_parts(bytes: &[u8]) -> Result<Vec<std::ops::Range<usize>>>;
pub fn register_formats(registry: &mut FormatRegistry) -> Result<()>;

// image.rs
pub fn decode_bsg(bytes: &[u8]) -> Result<ImageSurface>;
pub fn decode_gsa(bytes: &[u8]) -> Result<ImageSurface>;
pub struct BsgDecoder;
pub struct GsaDecoder;                                   // 两者 impl ImageDecoder
pub fn register_decoders(registry: &mut DecoderRegistry) -> Result<()>;

// script.rs
pub struct ScriptChunk { pub name: String, pub bytes: Vec<u8> }
pub struct ScriptPack { pub profile: &'static str, pub chunks: Vec<ScriptChunk> }
pub fn open_script_pack(bytes: &[u8]) -> Result<ScriptPack>;

// vm.rs
pub struct Config { pub archives: Vec<String>, pub canvas: [u32; 2] }   // serde deny_unknown_fields
pub struct Machine { /* lua: crysirror_lua::Lua, state */ }
impl Machine {
    pub fn new(client: ClientId, config: Config) -> Result<Self>;
    pub fn step(&mut self, host: &mut dyn HostServices, input: InputFrame, budget: u32) -> Result<VmYield>;
}

// system.rs
pub enum Status { Handled, OriginalNoop, Open }
pub struct ApiEntry { pub id: &'static str, pub purpose: &'static str, pub status: Status, pub gap: &'static str }
pub const API: &[ApiEntry];
pub fn call_native(machine: &mut Machine, host: &mut dyn HostServices, id: &str, args: &[crysirror_lua::Value]) -> Result<Vec<crysirror_lua::Value>>;

// bootstrap.rs / adapter.rs
pub struct Probe { pub entries: usize, pub has_boot_lua: bool }
pub fn probe_archive(client: ClientId, source: Arc<dyn AssetReader>, cancel: &Cancellation) -> Result<Option<Probe>>;
pub fn register(registry: &mut AdapterRegistry) -> Result<()>;   // engine id "bishop"
```

### 数据形态与不变量

- **BSA 索引读取（有界三段读）** ✅：16 字节头 → 校验 `BSArc`、字节 4 = `c`、version ∈ 1..=3、count 合理（i16，≤ 32,767）、`index_offset < len`；再读 `count × 12` 索引项（V1 为 `count × 0x28`）；名区长度未存于头 ✅，取 `max(name_offset) + 1`，单归档名区上限 16 MiB（`names_limit`）；名在名区内以 NUL 结尾，缺失即失败。目录标记：名首字符 `>` 进目录、`<` 退目录，路径以 `/` 连接。`count` 含标记项。索引位于文件尾 ✅，禁止整文件读入。
- **条目身份**：`ArchiveEntry.id` 按**路径**分配，⊘ 按位移分配——`define.bsa` 内多名共指同一位移 ✅。
- **条目名编码**：CP932 ✅（`map/date/対応表.txt` 以 CP932 正确解码；UTF-8 字节在 CP932 下不会得到同一汉字）。
- **`.link` 别名** ✅：条目内容为目标条目名的纯文本（如 `co010011`），`link_target` 去除行尾 CR/LF；空内容或含路径分隔符即失败。目标查找规则（同目录、扩展名沿用）❓ 由 02.1 以样本证实后固化。
- **BSG 解码** ✅（GARbro `ImageBSG.cs` 原文 + 样本普查）：头 `BSS-Graphics\0`；色模 @+0x30（0 BGRA32、1 BGR32 以 3 字节/像素存储、2 Indexed8 + 256×4 字节 BGRX 调色板（第四字节为填充））；压缩 @+0x31（0 raw、1 RLE、2 LZ）；压缩按通道平面交织（像素步长 4，色模 2 为 1）；行序自底向上，输出翻转为左上原点后再返回 `ImageSurface`（共享 `ImageDecoder` 契约：原生 pivot 由前端处理）。样本触达 8/9 色模×压缩组合，唯 (1,0) 未现。
- **`BSS-Composition`** ✅：层数字节 @0x11，层自 0x20 起，每层长 `0x40 + u32 @+0x36`；`composition_parts` 返回各层的字节区间，每层交给 `decode_bsg`。样本 3,198/5,320 为复合。
- **GSA 解码** ✅（GARbro `ImageGSA.cs` 原文）：头 `8C 8E 50 4D`，type i32/w/h/x/y @0xC0，像素 @0xD8 起 LSB 位流，2×2 块预测；type 3 或 0x83 为 BGR24，否则 BGRA32（α平面先行）；`type & 0x80` 做 5-6-5/8-8 位扩展。分部文件（`g01`–`g12`、`gs1`–`gs9`）与底图的叠加是两曲面的 alpha 合成 → 走共享 `crysirror_image::composition`，⊘ 私写混合；样本未触达 `.gsa` ✅，以合成 fixture 验证。
- **守卫**：所有解码器先做检查算术与范围校验（`data_offset + data_size ≤ len`、解压输出以 `unpacked_size` 为界、LZ 回引不得越过缓冲起点、RLE `remaining` 不得为负），截断或越界返回具名错误（含条目路径与字段名）；未知色模（>2）、未知压缩（>2）返回「unsupported BSG color mode N / compression N」，⊘ 返回空图。
- **脚本容器**：仅 `bishop-bsx-3.3`；其他 `BSXScript x.y` 返回「unsupported BSXScript profile x.y」。`ScriptChunk.bytes` 为解出的脚本载荷；方言判定经 `crysirror_lua::loader::detect`：`Source` → `Lua::compile`（profile 方言）；`Lua51`/`LuaJit`/`Lua53` → `load_any`；其余即失败并指名块与格式。
- **执行**：`Machine::step` 把 `budget` 映射为共享 Lua 的每调用指令预算（ADR 0050 有界执行）；协程（若脚本以之表达剧情流 ❓）经 `Lua::{create_thread, resume, yieldable, request_yield}`；脚本取资源经 `crysirror_lua::Host::require` 回到已挂载归档与脚本包。
- **原生绑定**：`API` 为分母（02.1 回填）。`call_native` 对未列入或 `Open` 的 id 返回具名错误；完整契约实现后方可把条目改为 `Handled` 并接入派发；`OriginalNoop` 须有原生证据。已知绑定名 ✅（`boot.lua` 调用点）：`LoadExScript`、`OutputData`、`InputData`。未完成项登记于 `crates/crysirror-bishop/SATD.md`（ADR 0105；先例 `crysirror-formats-arc/SATD.md`）。
- **注册语义** ✅：`DecoderRegistry::register` 拒绝重复扩展名（共享行为）；`register_decoders` 每个注册表只调用一次，二次调用的「duplicate image decoder」错误原样上抛，⊘ 吞错。

### 映射到 CrySirror 共享能力（adopt：适配器只留原生策略）

| 原生面 | 适配器实现 | 共享能力（既有公面，零改动） | 完成边界 |
|---|---|---|---|
| BSA 归档、`.link`、复合容器 | `archive.rs` | `crysirror_resource::{ArchiveFormat, Archive, FormatRegistry, ArchiveMount}`；条目经 `Archive::open` 暴露为 `AssetReader` | 索引读毕即 mount 就绪；条目按需读 |
| BSG/GSA 像素 | `image.rs` | `crysirror_image::{ImageDecoder, ImageSurface, DecoderRegistry}` | 单资源解码成功或具名失败 |
| GSA 分部叠加、图层合成 | `layout.rs` | `crysirror_image::composition` 及共享 Layer 服务 | 图层树发布到共享服务 |
| `.layout`、`*anim_sc.txt` 动画 | `layout.rs` | 共享补间/动画（先例 `crysirror_willplus/src/layers.rs`） | 逐图层等待完成 |
| 消息窗、名字、选项、履历 | `vm.rs` | 共享 GlyphRun/UI（`crysirror_text`） | 分页与等待策略留适配器 |
| `.ogg` BGM/语音/音效 | `vm.rs` | `crysirror_audio` 解码/混音/通道 | 回执持有至 Ready |
| `.mpg` 影片 | `vm.rs` | `crysirror_video` | EOF/取消即完成 |
| 脚本执行 | `vm.rs` | `crysirror_lua::{Lua, Host, loader}` | 指令预算 ↔ `step` 预算 |
| 原生存档（`save/common.dat`、`OutputData`/`InputData`） | `save.rs` | 作用域 Save 挂载 | 事务式提交；格式 ❓ 由 02.1 定 |
| 存储与编码 | `bootstrap.rs` | 作用域 Storage；编码为 profile 常数 | 原游戏目录只读 |

编码策略（profile 常数，✅ 字节级验证）：`bsxx.ini` UTF-16LE；`bsxx.cfg`、`map/date/*.txt` CP932；`boot.lua`、`*.layout` UTF-8；BSA 条目名 CP932；`*anim_sc.txt` ASCII。⊘ 全局单一编码假设。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 解码器落位 | 在 `crysirror-bishop` 内实现共享 trait（`ArchiveFormat`/`ImageDecoder`），经既有 `register` 挂入共享注册表 | 一级 D2 冻结接口；共享公面零改动 ✅；资源可脱离 VM 独立使用（adopt 验收） | 迁入 `crysirror-formats-arc`（CrySirror 惯例，但越 T；该 crate 为 GPL-3.0 承自 arc_unpacker，GARbro MIT 移植无必要入内）——上游评审若要求迁移，属 Ω 裁决的 T 扩展，⊘ 域代理自行迁移 |
| 索引读取 | 有界三段读，名区上限 16 MiB | 索引在文件尾 ✅，1.6 GB 文件不可整读；名区长度未存于头 ✅ | 整文件内存映射（NFS/SMB 与 Android 不可用；违 ADR 0102 注入 read-at）；读至 EOF 作名区（V2 索引不在尾部时过读） |
| 条目身份 | 按路径分配 id | 样本多名共指同一位移 ✅ | 按位移分配（别名条目互相覆盖） |
| 脚本方言 | 02.1 以证据定 profile 常数（❓ 假设 Lua 5.1） | `boot.lua` 用 `string.gmatch`（5.1+）；`COPYING_lua` 无版本字串 | 沿用共享库默认 `Dialect::Lua53`（数值格式、`__len` 语义静默偏差） |
| 未知/未完成原生 API | 具名可见失败，清单标 `Open`，SATD 记录 | 语义 skill §2：完整契约前不得接入派发，禁标 `Partial`；ADR 0102 可见失败 | 返回 nil/空表（静默成功，⊘）；接入后标 `Partial`（skill 明禁） |
| `kkmp.exe` 证据路径 | 静态分析为先；绑定表不可得时以脚本调用点推名录并在文档标「推断」 | 分析授权不含执行 ✅；`crysirror-willplus` 同病先例成立 ✅ | 动态脱壳/调试器（须显式授权，停 ◉ 请示）；放弃 VM 层（违 D6，⊘ 单方缩减） |
| GSA 范围 | 实现 + 合成 fixture 验证，标「样本未触达」 | adopt 契约要求含样本缺席项；GARbro 有格式原文 | 删 GSA（缩小契约范围，违 D7） |
| 测试 fixture | 测试内构造合成字节（小 BSA/BSG/GSA/BSX） | 不分发用户游戏数据；CI 可复跑 | 提交游戏切片（违分发禁令）；依赖本机游戏路径（CI 不可复现） |
| 画布尺寸 | 02.1 从配置/脚本证实后入 profile | 图片主流尺寸 ≠ 画布证据 | 直接取 1024×768（推断当事实） |
| 行为证据落位 | `docs/validation/bishop.md`（Ω 裁决入 T，2026-12-05）；README 只留契约与模式声明 | agents.md：dated behavior evidence in focused docs/validation notes | 全堆 crate README（日期化证据混入契约文档） |

## 交付阻断 02.7：`LoadExScript` 单元注册表（2026-12-06 静态搜索）

**结论：不可恢复，不立叶，终局 ◉。** 六个单元（`ScrollBar`、`CHInfoWindow`、`territory`、`training`、`day_result`、`check_achievement`）的名字与体都不在任何可读发行数据中；唯一候选载体是加壳引擎镜像内的加密系统脚本/字符串池，仿真停于 Enigma 自检（491.110M 指令；`BSA OPEN=0`、`LUA PROBE=0`），静态不可读。交付面维持 0/15（观察原文：`/tmp/p2a-delivery-bishop/menu.md`、`status-failure.txt`、`delivery-steps.tsv`）。

### 调用形态（`data/embed.bsa`，1,274 B）

- V3 归档，`count=1`，索引 @0x4E5；唯一条目 `boot.lua`，payload @0x10、长 0x4D5（1,237 B）。
- 第 30–35 行为六个**裸字符串字面量**：`LoadExScript( "ScrollBar" );` … `LoadExScript( "check_achievement" );`；无拼接、无表查、无解码片段，运行时生成被调用形态排除 ✅。第 42–54 行的 `OutputData`/`InputData` 是存档包装。

### 覆盖与排除（只读；复跑命令见本节末）

| 载体 | 规模 | 结果 |
|---|---|---|
| `data/bsxx.dat` | 4,573,162 B | 六名 × {ASCII/UTF-8、CP932、UTF-16LE、UTF-16BE}、大小写不敏感：0 命中 ✅ |
| 15 个 `.bsa` 条目名 | 20,609 条（含目录标记 964） | 0 命中；非标记条目扩展名仅 `ogg` 13,714、`bsg` 5,320、`link` 572、`txt` 35、`layout` 1、`lua` 1、无扩展 2 ✅ |
| 15 个 `.bsa` 载荷 | 5,616,507,097 B 全量 | 0 命中（ASCII/UTF-16LE；`ExScript`/`LoadExScript`/`OutputData`/`InputData` 亦 0；唯 `embed.bsa` 自身 `boot.lua` 命中 22 处）✅ |
| `kkmp.exe`、`kkmp.exe.org` | 各 9,737,216 B（加壳） | 0 命中 ✅ |
| 解包镜像 `kkmp.unpacked.bin` | 12,447,744 B（VA 0x400000–0xFDF000） | 精确 ASCII 14 处全为 Delphi/VCL 标识（`clScrollBar`、`FlatSB_*ScrollBar`、`TControlScrollBar`、`TScrollBarInc/Style`、`Horz/VertScrollBar`、`Show/EnableScrollBar`）；小写 UTF-16LE 1 处为 Windows 主题类名表（0x282374：`button…scrollbar…window`）；`LoadExScript`/`OutputData`/`InputData`/`boot.lua`/`bsxx.dat`/`.bsa`/`BSXScript` 各 0 ✅ |
| 其余文件（`Startup.exe`、`boot.exe`、`Canvas.dll`、`jpeg/ogg/vorbis/Mai@KF/EnvMonitor.dll`、`bsxx.cfg`/`bsxx.ini`/`setup.*`、`save/*`、`manual/*`、`movie/*`；与上列 BSA 合计 113 文件 5,959,694,542 B） | 非 BSA 部分 343,187,445 B | 唯 `Startup.exe` 4 处 VCL 类名（`CScrollBar`、`EnableScrollBar`、`ShowScrollBar`、`?AVCScrollBar@@`）✅ |

附加排除：单字节 XOR（1–255，ASCII+UTF-16LE，对镜像/`kkmp.exe`/`bsxx.dat` 三件）零命中；zlib 载体探针（7 个二进制，2,123 个候选头，3 处成功解压）零命中；常见名字散列（CRC32/Adler32/FNV-1a/FNV-1/DJB2）在镜像中零命中（散列缺席为弱证据，仅作旁证）。

### `bsxx.dat` 结构清点（全部记录）

| 区段 | 偏移 | 规模 | 内容 |
|---|---|---|---|
| 头 | 0x00–0x400 | 1,024 B | `BSXScript 3.3\0`；15 项目录（A 0x30–0x80、B 0x80–0xA8）；0xA8–0x400 为 8 字节记录（`<u16 value> 03 01 <u16 id> 00 00`，语义未定 ⚠️） |
| 代码 | 0x400–0x169369 | 1,478,505 B | 指令流 |
| 标签索引 | 0x169470 | 16,080 B = 2,010 × 8 | `(代码偏移, 名偏移)`；名偏移按 UTF-16 码元，首项 0/0 且逐项与标签名表对齐 ✅ |
| 标签名 | 0x16D340 | 63,796 B | 2,010 个 NUL 结尾 UTF-16LE：`init_variable`, `init_position`, `boot`, `boot_end`, `title`, `opening`, `L00_001`… |
| 对象偏移 | 0x17CC80 | 72,836 B = 18,209 × 4 | 偏移表，项数与对象名表相同（语义按对齐推断 ⚠️） |
| 对象名 | 0x18E910 | 481,900 B | 18,209 个 UTF-16LE 名（`black`, `warning`, `title`, `op`, `mask_move`, …） |
| 变量表 | 0x204380–0x205780 | 5,080 B | `@museum_state`；`#day`、`#time`、`#result`、`#select_value` 等 |
| 文本偏移 | 0x205AC0 | 148,344 B = 37,086 × 4 | 偏移表，项数与文本串数相同（语义按对齐推断 ⚠️） |
| 文本 | 0x229E40–EOF | 2,304,426 B | 37,086 个 UTF-16LE 串；末串完整收尾于 `那虚无的呢喃，随着风儿吹过消散而去……\0`（文件未截断 ✅） |

`bsxx.dat` 无一处六单元名，`LoadExScript`/`OutputData`/`InputData` 亦 0——该容器是**一个编译脚本程序**（标签/对象/变量/文本四张名表），不是单元注册表。

`op 0x60` 即时调用的归属（02.1c 方法）：`arr=[0x7D98A8]` 为 33,987 项程序表；`op=0x60 ∧ slot0.type=0x90` 的即时目标 = `addend + [0x7D98B0](0x5FD000)`。580 个去重目标全部落在 VA 0x5FF724–0x70C560（镜像节 6 代码区）✅——它们是**原生代码入口**，不是脚本体；六单元若在其中，也只能由镜像名表绑定，而该名表不可读（见下）。

### 为何不可恢复

- 引擎自有字符串整体缺席于镜像：`boot.lua`（连引导文件名）、`LoadExScript`、`OutputData`、`InputData`、`bsxx.dat`、`.bsa`、`BSXScript` 在 12.4 MB 镜像中各 0；唯一 `BSXX` 字串是清单描述 `BSXX game engine`（0x1FC8E2）。这与 02.1b 停点一致：仿真 491.110M 指令被 Enigma「Internal Protection Error」终止（ExitProcess @492.310M），`BSA OPEN=0`、`LUA PROBE=0`——解密引擎字符串/注册表的路径从未执行。
- 单字节 XOR 与 zlib 载体探针零命中 ⇒ 不是简单编码可救；要读注册表须先解开 Enigma 的字符串/VM 保护，超出本设计门的只读静态搜索。
- 即便假定六体在镜像系统脚本的 33,987 条记录中，名表缺失 ⇒ 无法建立 name→体 绑定；按猜测绑定违「不臆测」。

### 交付面的后续阻断（同属 0/15 的成因）

- `vm.rs` 启动序为 `embed.bsa → boot.lua → bsxx.dat`：`LoadExScript` 失败即止；即便六单元可载，`Record::execute` 仍对每条 BSXScript 记录具名拒绝，操作码目录为空（ADR 0105；`docs/native-api/bishop.md` §Script opcodes）。
- `system::API` 638 行中 635 `Open`（SATD 十组），原生绑定面未实现。

⇒ 02.7 的「补注册表」即使成立也不足以到标题；交付面恢复需要跨叶新方案。

### 终局选项（◉ 待 Ω 裁决）

1. 放弃该标题的交付面，保留归档/图像/布局等已实现能力与 02.2–02.6 证据。
2. 外部补体：owner 提供含注册表的原始发行版/更新版或其合法提取物（仓外私密目录），先证明形态再立叶。**02.8 补充实证（2026-12-07）**：六单元名藏在 PlayDRM 授权后才启动的引擎执行路径上（sec12 运行时解密），因此补体至少需要能通过 PlayDRM 验证的授权数据（序列号/reg.dat/注册表），仅有文件本体不够。
3. 以原生模块重写六单元——非「恢复」，且须先完成操作码目录与 635 行原生契约，需新授权与规模评估（D6）。

### 复跑命令（脚本与输出在仓外私密目录 `~/.pc2android/analysis/bishop-recovery/`；全部只读）

```
python3 ~/.pc2android/analysis/bishop-recovery/six_units_probe.py     # boot.lua 形态 + bsxx.dat 结构 + 镜像/BSA 名普查
python3 ~/.pc2android/analysis/bishop-recovery/bsa_census.py           # 15 归档逐文件条目与扩展名普查
python3 ~/.pc2android/analysis/bishop-recovery/payload_scan.py         # 113 文件 5.96 GB 载荷 mmap 扫描（ASCII/UTF-16LE）
```

## 02.8 脱壳攻坚（2026-12-06，owner 裁定不放弃）

**目标**：把 02.7 的「静态不可读」推进到仿真可达深度——过 Enigma 自检 → 到载荷 OEP → dump 完整镜像 → 搜六单元名与系统脚本池。02.8 的结论是 02.7 复评的唯一前置。

**判死线**：OEP 后（sec12 解密填充后）全镜像仍无六名 ⇒ 六体在引擎外，02.7 回落选项 ②（外部补体）/③（重写）。

**仿真器现状**（仓外私密 `~/.pc2android/analysis/bishop-unpack/`，Rust + Unicorn 2，14 模块 ~2900 行，22+ 轮迭代）：

- 已证实：Enigma 首段解密器为 LZSS（密钥 0xE82C69FB 实证），解压 dest=0x5FD000、decompressed_size=0x7AE000 = 载荷 SizeOfImage；载荷为第二 PE（MZP，Delphi，ImageBase 0x400000，入口 RVA 0x7945B7 → VA 0xB915B7）；sec12（载荷 RVA 0x1E1000–0x4F5000，3.1MB）解压后仍为零区，属密流设计内容（E14-3 已排除仿真偏离）⇒ 六单元名若在引擎内，必在 sec12 或其后的运行时解密区。
- 当前停点：仿真 491.110M 指令被 Enigma `Internal Protection Error` 终止（ExitProcess @492.310M；`BSA OPEN=0`、`LUA PROBE=0`）。错误文本写入时的内存 dump 已留 `kkmp.at-textwrite.bin`。
- 前期失控已排除：139.8M 处 `call [0xDAF02C]` → 0x9AF158 零区步行（导入描述符遍历后落入未解密的 sec12）；round21/22 已推进至 491M。

**手段（按序）**：

1. 自检点回溯：在 `kkmp.at-textwrite.bin` 定位 `Internal Protection Error` 文本的写入者，回溯调用链至判定分支；改判只作用于仿真内存副本。
2. 环境面修正（优先于改判）：PEB/TEB 字段、rdtsc/时间源、页属性（全 RWX 为可疑形态）、IAT 陷阱值形状（0x7F00xxxx）与 Enigma 隐藏导入期望的一致性。
3. 过自检后续跑至 OEP（VA 0xB915B7），验证 sec12 填充；dump 完整镜像搜索 `ScrollBar`/`CHInfoWindow`/`territory`/`training`/`day_result`/`check_achievement`/`LoadExScript`。
4. 结论落 `02-8-report.md`（必填 `verdict:` ∈ {six_readable, six_unreadable, selfcheck_blocked}、`oep_reached:` ∈ {yes, no}），同步本节与 pc2and `tests/test_bishop_unpack_report.py`。

**约束**：仿真例外仅限 kkmp.exe（owner 授权）；⊘ 原生执行/调试附加；dump 与产物只留仓外私密目录，游戏目录零写入。

结论（2026-12-07）：`authorization_blocked`——Enigma 自检链已过（无 Internal Protection Error）、载荷 OEP 0xD915B7 已执行（icount≈139.2M），但引擎被 PlayDRM 授权门阻断：本机无授权数据（HKCU\Software\PlayDRM 与 reg.dat 均空，实证「Not Authorized」→ 閉じる → Termination），sec12 主体不解密、六名不可读。六名恢复的唯一路径是 owner 提供 PlayDRM 授权数据（02.7 选项②）；否则只能原生重写（选项③）。02.8 为有效终局，叶已勾选。

**结论（2026-12-07，第八轮）**：Enigma 自检链已通过（两处按序记录的内存副本改判 + 统一时钟 + ntdll 文件面），游戏推进到 PlayDRM 授权界面（注册表单显示「認証が正常に行われていません。 / Not Authorized.」，序列号预填，点击唯一按钮「閉じる」即 Application.Terminate）；本机副本无 PlayDRM 授权数据（注册表键与 reg.dat 均缺），引擎未启动（BSA OPEN=0），载荷 sec12 主体仍零、六名与 `LoadExScript` 不命中。判定 `verdict: selfcheck_blocked`（阻断点为 PlayDRM 授权，不再是 Enigma 自检）、`oep_reached: no`（载荷入口 0xD915B7 在 icount≈139.2M 由外壳交接执行，但授权后引擎运行未达成）。证据与复跑命令见仓外 `~/.pc2android/analysis/bishop-unpack/02-8-report.md`。

## 三锚（冻结）

- Ω 口径（2026-12-05，r2 处置）：过滤/文件目标运行一律核对 `test result: ok. N passed`（N≥1）；空转绿不算；文档型叶以具名断言命令为锚；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`bishop_boot_lua_runs_on_shared_lua_vm`、`bishop_bsa_entry_identity_is_path_scoped`、`bishop_bsa_reopen_is_consistent`、`bishop_bsa_v3_index_reads_tail_entry`、`bishop_bsg_decode_is_deterministic`、`bishop_bsg_decodes_all_color_and_compression_modes`、`bishop_bss_composition_splits_into_layer_spans`、`bishop_dialect_comes_from_profile_constant`、`bishop_factory_create_is_repeatable`、`bishop_factory_registers_bishop_engine`、`bishop_gsa_decodes_bgr24_and_bgra32`、`bishop_machine_reboot_reaches_same_boot_state`、`bishop_native_call_dispatches_listed_api`、`bishop_native_inventory_has_unique_ids`、`bishop_open_api_is_registered_in_satd`、`bishop_platform_matrix_uses_four_states`、`bishop_readme_records_adopt_mode_and_profile` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`bishop_bsa_index_read_is_bounded`、`bishop_bsa_rejects_truncated_index`、`bishop_budget_exhaustion_yields`、`bishop_invalid_config_is_rejected`、`bishop_inventory_has_no_partial_rows`、`bishop_unknown_archive_profile_rejected`、`bishop_unknown_bsg_mode_fails_visibly`、`bishop_unlisted_native_call_fails_with_name`、`bishop_unsupported_bsx_profile_fails` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：`vm.rs`/`bootstrap.rs` 经 FormatRegistry/DecoderRegistry/crysirror_lua::Lua 消费 BsaArchive、decode_bsg、Machine；本域 PR 自含宿主注册（`crysirror-launch/src/core.rs` 调 `crysirror_bishop::adapter::register`）；共享 crate 零改动 —— 验证：cd /tmp/crysirror-bishop && grep -n "FormatRegistry\|DecoderRegistry\|crysirror_lua::" crates/crysirror-bishop/src/vm.rs crates/crysirror-bishop/src/bootstrap.rs && grep -n "crysirror_bishop::adapter::register" crates/crysirror-launch/src/core.rs && git -C /tmp/crysirror-bishop rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-bishop diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)"
