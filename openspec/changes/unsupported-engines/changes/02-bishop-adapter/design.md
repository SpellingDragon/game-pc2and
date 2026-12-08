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
3. 以原生模块重写六单元——非「恢复」，且须先完成操作码目录与 635 行原生契约，需新授权与规模评估（D6）。【owner 裁定 2026-12-07 选此路线，落章 §02.10】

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

**结论（2026-12-07，第十六轮）**：破解版（`kkmp.exe` 相对 `.org` 仅 8 字节：外壳 loader 导入表 `user32.dll!MessageBoxA`→`Mai@KF.dll!M0`）的机制仿真为否定：静态确证 M0 行为（吞 MessageBoxA→扫 OEP 跳板→转入，无 PlayDRM 数据访问），但保真装载器 IAT 绑定（槽值 = image_base+RVA）并补齐 `shfolder.dll` 环境后，自然路径与 PlayDRM 表单路径对重定向槽 0xDAF040 均零读取，M0 从未执行；终端（258,487,981 ExitProcess 与表单流 364,908,434）、API 计数、dump 证据均与 `.org` 完全相同，sec12 主体零、六名除 VCL `ScrollBar`×14 外全 0。机理：本游戏的保护错误盒/VCL 框均经载荷重建导入表按名解析（`0xD923EC`），不经外壳 loader 槽，破解重定向无法绕过 PlayDRM 授权门。⇒ 无授权重写路线（02.7 选项③）或 owner 授权数据（选项②）仍是六名恢复的唯一路径；破解版不构成仿真依据。verdict 维持 `authorization_blocked` / `oep_reached: yes`。

## 02.10 无授权重写方案（owner 裁定 2026-12-07）

**裁定与依据**：02.8 第十六轮终局 `verdict: authorization_blocked / oep_reached: yes`（`~/.pc2android/analysis/bishop-unpack/02-8-report.md` §13.4 与文末「破解机制仿真实验（2026-12-07，终局：失败）」）：破解版 8 字节补丁的重定向槽 `0xDAF040` 在自然路径与 PlayDRM 表单路径、两样本 × 两时钟组合下均为 0 读取，`Mai@KF!M0` 从未执行；本机无 PlayDRM 授权数据（HKCU 键与 `reg.dat` 均缺）。owner 指示「如果没有就按照无授权推进」⇒ 落 02.7 终局选项③：以原生模块重写六单元。**重写不是恢复**：六名（`ScrollBar`、`CHInfoWindow`、`territory`、`training`、`day_result`、`check_achievement`）的原体不在任何可读发行数据中（§02.7 覆盖与排除表；`~/.pc2android/analysis/bishop-recovery/six-units-probe.log`、`payload-hits.json` 只读复核），任何「还原」声明都不成立。验收目标 = 视觉可用级最小交付（§02.10.3），⊘ 逐字节还原。

**adopt 边界（沿用）**：重写模块只承载六单元自身的状态机、原生策略与事件；图像、文字、合成、图层、音频、输入、存档一律走共享能力（§技术要点「映射到 CrySirror 共享能力」表）；⊘ 把完整私有渲染器/UI 框架/第二解释器搬进 VM。无法用共享能力兑现的需求 → 依 ADR 0105 登记并停 ◉，⊘ 域内私写。

**不可编造（硬规则）**：任何 opcode 语义未证即标「未解码」并保持现行为的具名拒绝（`Record::execute`）；⊘ 按通用 VM 家族常识补编号语义、⊘ 以「看起来像」的解释进入实现。已证与仅形态的分界以 §02.10.1 的证据列为准。

### 02.10.1 阶段①：BSXScript opcode 语义目录

**证据基础**：① `vm.rs` 文档注释与 `DISPATCH`（9 区间；记录 0x48 字节形态，`Record::decode`；NATIVE_CALL=0x231 的 `target=[rec+4]+base`、`args=rec+8`；0x60 即时形态 `target=slot0.addend+base`，3,382 记录/580 去重目标）；② 仓外静态转储 `~/.pc2android/analysis/bishop-unpack/opcodes-02-10/`：`disasm_opcodes.py` 只读 `kkmp.final.bin` 解三张跳表（0x753B90 58 项、0x753C96 21 项、0x753D08 10 项）并逐 handler 反汇编到 `handlers/`，复跑 `cd ~/.pc2android/analysis/bishop-unpack/opcodes-02-10 && python3 disasm_opcodes.py`；③ 本设计门同批冻结的逐项表 §02.10.5（102 个可达值、86 个唯一 handler、样本计数）与 `02-8-notes.md` round125（VMCALL target=0x61F764）、round128–130（0x2C/0x2D/0x50/0x4D/0x56/0x5C/0x5D 的运行时记录与虚拟 EFLAGS 环）。三处均只读，产物只在仓外私密目录，⊘ 抄入游戏数据/文本/二进制。

**定级口径**（本节与 02.10a 共用）：

- **已证语义**：区间内全部可达操作码的效果模型已由静态函数体或运行时记录证实并落 §02.10.5 逐项表，可按证据实现；未定项仅限表内 ❓ 标注的局部形态（实现前须解或红标 SATD）。
- **仅形态**：dispatcher 入口/handler 地址已定位、函数体已转储，但区间内至少一个操作码的整体效果未证。
- **未解码**：handler 地址未定位（仅 census 提及亦按此判）。

| # | 区间 | 定级 | 逐项依据（§02.10.5） | 未决 ❓（实现前须解或红标 SATD） |
|---|---|---|---|---|
| 1 | 0x00–0x39 | 已证语义 | 表 @0x753B90（58 项）全部 handler 已读并落表：DEC/INC/NOP/SHLD/SHRD/BSWAP/IDIV/DIV/IMUL/MUL/NEG/NOT/字符串族 0x0D–0x1B/STC-CLC-STD-CLD/CDQ/CMC/移位族/LOOP/Jcc 0x2C–0x39；标志掩码 ADD/SUB/CMP 0x9F、INC/DEC 0x9E、AND/OR/XOR 0x811A（round130 记录） | 0x00 占位（原地重分派，样本 2 未观察执行）；0x06 width=16 返 0；0x07/0x08 32 位符号细节 |
| 2 | 0x3A | 已证语义 | 0x756424 JBE（CF\|ZF）；比较链 `je 0x756424`（0x753B75–0x753B7E） | — |
| 3 | 0x3B–0x4F | 已证语义 | 表 @0x753C96（21 项）：JA、SETcc×16、ADC/ADD/SBB/SUB/CMP（CMP 掩码 0x9F/0x8） | — |
| 4 | 0x50 | 已证语义 | 0x757028 CMP（round130 记录 0xCF33E7 的 ZF 结果被 0x2CBE 消费） | — |
| 5 | 0x51–0x5A | 已证语义 | 表 @0x753D08（10 项）：LEA/MOV/MOVZX/MOVSX/XCHG/XOR/AND/TEST/OR/PUSH；round130 记录 0xCA7967（XOR） | 0x52 args=0x4900 的 VM 数据段基址（FS 段选择子静态未定）；0x55 双槽互写按 XCHG 命名待行为验收 |
| 6 | 0x5C–0x5F | 已证语义 | 0x757736/0x757751/0x75776C/0x757820：PUSHF/POPF/PUSHSTATE/POPSTATE（round130 的 pushfd/popfd 记录） | — |
| 7 | 0x60–0x61 | 已证语义 | 0x7578D4 CALLHOST（3,382 样本；slot0.kind=0x90 才加基址，slot1 一律加基址压栈；round125 VMCALL target=0x61F764）；0x757979 RET/YIELD（974 样本） | 0x61 宿主续体契约（返回值落在 VM thunk/脚本区） |
| 8 | 0x65–0x66 | 已证语义 | 0x756193/0x7561B6：JECXZ-16/32（CX/ECX=0 即跳） | — |
| 9 | 0x231–0x233 | 已证语义（0x233 无 handler） | 0x753B4D NATIVECALL（target+delta、args=&rec.args、返回值即下一条 esi）；0x757935 PUSHARG+JMP（575 样本）；比较链 `sub eax,0x1CC; je` 只覆盖 0x232 | 0x233 移出 `DISPATCH`（E21-6 census 修正，样本 0 条） |

**区间外增量**：0x5B 在比较链有 handler 0x7576A1（POP，2,042 样本；`cmp eax,0x5B` → `je 0x7576A1`，0x753CEA–0x753CF5），不在 vm.rs 冻结的 9 区间内；0x62–0x64、0x67–0x230、0x233 与 0x234 以上在比较链中无入口（`ja 0x753B36` 回环）。02.10a 须把 0x5B 归入目录，并把 0x233 按「无 handler」复核 vm.rs census 的「0x231–0x233 reach an engine handler」行。

**阶段出口**：目录已冻结（§02.10.5，102 个可达值）；未决 ❓ 项（段基址、0x61 宿主契约、0x00/0x06/0x07/0x08 局部形态、0x55 命名）进入 02.10a 的补证清单；补证只许只读静态证据（反汇编/转储/既有仿真日志；02.8 已终局，不再新增原厂仿真），补证前实现只按表内已证形态落地，未解项保持具名拒绝（⊘ 按常识补全）。

**定级更新（2026-12-07 设计门终）**：以 §02.10.5 的逐值冻结表为准；本表为 9 区间汇总，冲突时按 §02.10.5（0x61/0x232 语义已证，0x5B 有 handler、0x233 无 handler）。

### 02.10.2 阶段②：六单元原生 API 子集

**枚举判据**（⊘ 按类全量、⊘ 按常识）：① `boot.lua` 调用面（`LoadExScript`×6、`OutputData`/`InputData` 各 2 处包装；`~/.pc2android/analysis/bishop-recovery/six-units-probe.log`）；② `bsxx.dat` 记录级 census（`op 0x60` 即时目标 580 个、变量目标记录 53 条；`system::API` 638 行 = 580+53+5）；③ 最小路径 = 标签 `boot`→`boot_end`→`title`→首个场景标签（标签表 2,010 项，§02.7 清点），只有该路径**实际到达**的目标进入「实现子集」，其余保持 `Open`。

| # | 子集项 | 枚举来源 | 状态 | 落位 |
|---|---|---|---|---|
| 1 | `LoadExScript` 宿主绑定（参数名入链，无体即具名拒绝） | boot.lua 30–35 行；vm.rs Bridge | 已实现 | vm.rs |
| 2 | `LoadExScript` 单元注册表（六名→入口表，名字逐字含大小写） | 判据① | 待实现 | SATD-bishop-script-registry |
| 3 | BSXScript 记录解码（0x48 字节形态/槽宽校验） | vm.rs `Record::decode` | 已实现 | vm.rs |
| 4 | 记录执行（9 区间语义） | 判据②③ | 待实现 | 02.10a（目录）/02.10c（实现） |
| 5 | native 派发 seam（0x60/0x231 → `call_native`，machine/host 实参） | 635 行 `Open` 的派发缺口 | 待实现 | SATD-bishop-dispatch-seam |
| 6 | Delphi 字符串基元（`rtl-string-op` 子集；3 项 `Handled` 之外的到达项） | SATD-bishop-002（222 项） | 3 项已实现（201ABC/207444/229A58），到达子集待实现 | system.rs |
| 7 | 托管堆/引用计数/容器清空 | SATD-bishop-004（5 项） | 待实现 | system.rs |
| 8 | VMT 槽派发（六单元对象方法） | SATD-bishop-005（11 项） | 待实现 | system.rs |
| 9 | Random LCG（0x5FFBF0，`expr:random` 求值器） | SATD-bishop-006（native:1ffbf0） | 待实现 | system.rs |
| 10 | 变量/对象字段（`#day`/`#result`/`#select_value`/`#select_type`/`@museum_state` 与对象槽） | bsxx.dat 变量表（§02.7） | 待实现 | vm.rs |
| 11 | 文本/UI（消息窗、名字、选项、信息窗、滚动条） | 映射表「消息窗、名字、选项、履历」行 | 共享已实现；适配器绑定待实现 | crysirror_text |
| 12 | 输入消费（点击/滚轮/键盘 → 脚本等待） | vm.rs 现 `let _ = input` | 共享 `InputFrame` 已实现；消费待实现 | vm.rs |
| 13 | 图像/合成/图层（背景、面板、按钮） | 映射表「BSG/GSA」「GSA 分部叠加」行 | 已实现（`decode_bsg`/`decode_gsa`、`composition_parts`、`layout`） | image.rs/layout.rs |
| 14 | 音频（BGM/SE/语音） | 映射表「.ogg」行 | 共享已实现；适配器绑定待实现 | crysirror_audio |
| 15 | 存档 `OutputData`/`InputData` | boot.lua 42–54 行 | 待实现（最小验收外） | SATD-bishop-save |

**子集形态**：02.10b 把上表按「到达即入表」细化到逐 id（`system::API` 行状态翻转或新登记 SATD），未到达项保持 `Open`——⊘ 以样本可达子集冒充全量（D3）。`OutputData`/`InputData` 不进入最小验收（标题+首句不触达存档），只登记调用面与缺口。

### 02.10.3 阶段③：六单元最小重写与视觉可用验收

**六单元最小重写**（职责按 boot 调用序与名字语义暂定 ❓，实际接口面由 02.10b 的记录级到达集修订；每单元只承诺最小路径到达的入口，其余入口具名 `Open`）：

| 单元 | 职责（最小重写） | 输入 | 输出 | 与共享能力的边界 | 失败可见策略 |
|---|---|---|---|---|---|
| `ScrollBar` | 消息/对话窗的滚动条：范围、位置与拖动/滚轮到分页 | 滚动范围/位置、`InputFrame` | 滚动偏移事件（供消息窗翻页） | 共享 text 布局 + 共享输入；⊘ 私有滚动渲染 | 未知参数或未实现方法 → 具名错误，消息窗停当前页不推进 |
| `CHInfoWindow` | 章节信息窗：静态文本窗的显示/隐藏（含定时） | 文本（UTF-16LE 源）、显示时长 | 共享图层/文字显隐 | 共享 text/layer | 文本解码失败或未知参数 → 具名错误，窗口不出（⊘ 静默空窗） |
| `territory` | 领地面板（地图/据点） | 地图变量、选择事件 | 面板图层 + 选择写变量 | 共享 image/layer/input | 最小路径不触达时入口具名 `Open`，进入即报错，⊘ 空白面板 |
| `training` | 训练菜单 | 训练项表、选择结果 | 面板 + 变量写入 | 共享 text/input | 同上 |
| `day_result` | 日结画面 | `#day`/`#result` 等变量 | 结算面板（共享 text/layer） | 共享 text/layer | 同上 |
| `check_achievement` | 实绩/成就检查（无 UI） | 变量表快照 | 布尔/事件 | 变量存储（适配器内） | 未证实无副作用前 ⊘ `OriginalNoop`；未知条件 → 具名 `Open` |

**统一注册与失败面**：六名经 `LoadExScript` 进同一注册表（名字逐字：`ScrollBar` 大写 B）；装载幂等（boot 只调用一次的事实，二次装载按 02.10c 定为幂等或具名拒绝，二选一须有测试锚）；未实现入口 / 未知参数 / 未知单元名一律具名失败并登记 SATD（⊘ 返回 nil/空表/空面板）。

**视觉可用级最小交付定义（冻结）**：以下三项全过 = 视觉可用级最小交付（3/15）：

1. **title**：启动到达可观察标题帧（沿用 05.12 `title` 观测：非黑帧、有可观察绘制；截图 + `delivery-evidence.tsv` 绑构建 sha 与日期）。
2. **enter**：标题菜单可交互（点击/按键后状态变化，沿 05.12 的帧差阈值与操作日志）。
3. **first_line**：进入场景/首句（首句文本可见或场景帧变化，证据同 05.12）。

与 15 项交付验收的关系：15 项 = `title` 帧 + 14 能力步（`tests/test_delivery_path.py` 的 `menu_steps`：enter/first_line/save/load/quicksave/quickload/backlog/auto/skip/config/return_title/choice/page/transition）。本路线只承诺第 1–3 项；其余 12 项在 `menu.md`/`delivery-steps.tsv` 逐项具名记录（未触达 / 具名 `Open` / 实现后按实测菜单补坐标），D11 保持红、05.12 不勾、构建仅为内部验证件（D2 口径）。⊘ 以「按实际菜单不适用」掩饰未绘制菜单——`absent=` 只在标题菜单实际出现且缺项时使用（测试文件注释原文）。

**勘误（2026-12-07，02.10c 实证 + §02.10.6 取证；不改写本节历史）**：本节隐含的「六单元最小重写 + `LoadExScript` 注册表足以出标题帧」被 02.10c 实证推翻——六单元夹具锚 20 例绿（提交 `7244b4e5`），但零售 `boot.lua` 的六次 `LoadExScript` 之后，标题帧仍取决于 `data/bsxx.dat` 脚本程序的解码与执行；五个最小路径值（0xd8c/0xeab/0xefa/0xf48/0x37a97）是标签索引的代码偏移（§02.10.6），不是原生入口。视觉验收前移条件重冻结为：BSXScript 程序解码（02.10d）＋执行语义与宿主派发（02.10e）落地；title/enter/first_line 三项随其实施叶执行，3/15 口径与 05.12 证据链不变；02.10c 叶维持未勾（视觉验收未达成），⊘ 以夹具锚代勾。后续阻断（引擎解释器不在可读镜像、18 字节算子族操作数语义未证）逐层登记于 §02.10.6 ❓ 清单。

### 02.10.4 风险与并存路线

- **选项①（放弃交付）并存**：本方案不删改 02.2–02.6 既有实现与证据，随时可回退；02.10a 前 `vm.rs` 现行为（记录具名拒绝）保持不变。
- **选项②（外部补体）并存且优先**：owner 若提供可通过 PlayDRM 的授权数据（序列号/`reg.dat`/注册表）或含注册表的原始发行/更新版，02.8 仿真可复跑至引擎启动；六名若可读，则以原体装载替代重写。重写与补体共用同一 `LoadExScript` seam：补体到手即以原体优先，重写模块可弃。触发判据 = 02-8-report §4 的自然读证据（RegOpenKeyExA / `reg.dat`）由真实数据满足。
- **风险**：a) opcode 证据不足导致语义误写 → 以「未解码即具名拒绝 + 逐项补证」封口，⊘ 猜；b) 六单元原接口不可知 → 子集以实际到达为准，未到达不实现；c) 重写改变存档兼容（`OutputData`）→ 最小验收不含存档，`export_original_save`/`import_original_save` 保持具名 `Unsupported`；d) 视觉验收主观 → 沿用 05.12 既有阈值与截图证据链，⊘ 自造阈值；e) 六单元重写侵入渲染 → adopt 边界表逐条对照（共享 text/layer/image/audio/input），评审按「映射到共享能力」表核。

### 02.10.5 操作码语义冻结（2026-12-07，102 个可达值）

**范围与方法**：owner 2026-12-07 裁决后的「无授权重写路线」第①步（02.8 终局：破解机制实验失败）。纯静态：只反汇编转储镜像，不执行、不附加；产物只落仓外 `~/.pc2android/analysis/bishop-unpack/opcodes-02-10/`。镜像 `kkmp.final.bin`（12,447,744 B，VA 0x400000–0xFDF000）。解释器段 0x752A80–0x757A34 与三张分派表在 `kkmp.final.bin`、`kkmp.unpacked.bin`、`kkmp.round100.unpacked.bin`、`kkmp.final.round22.bin` 四份转储中逐字节相同（段 SHA-256 前缀 `c1a163974539831b`），跨轮可复核。✅

#### 分派链（指令级 ✅）

主循环 0x753B36：`esi` = 程序表索引，`rec = [0x7D98A8][esi] + [0x7D98A4]`，`op = [rec]`（0x7D98A0 为 token 异或键；本转储 [0x7D98A4]=[0x7D98AC]=[0x7D98B0]=0x5FD000）。

- **0x231**（0x753B4D–0x753B73）：内联原生调用——`target=[rec+4]+[0x7D98AC]`，`args=&rec.args`，`call target`（ecx=ctx、edx=delta、eax=基址、栈参数 &args 与 esi），`esi = eax`。
- **≤0x3A**（0x753B75）：0x3A → 0x756424；0x00..0x39 → 表 @0x753B90（58 项）。
- **>0x3A**（0x753C78）：0x50 → 0x757028；0x3B..0x4F → 表 @0x753C96（21 项）。
- **0x5B 与 0x51..0x5A**（0x753CEA）：`cmp eax,0x5B; je 0x7576A1`；0x51..0x5A → 表 @0x753D08（10 项）。
- **0x5C..0x66 比较链**（0x753D30 起）：0x60→0x7578D4；0x5C/0x5D/0x5E/0x5F→0x757736/0x757751/0x75776C/0x757820；0x61→0x757979；0x65→0x756193；0x66→0x7561B6；0x232→0x757935（`sub eax,0x1CC; je`）；其余回主循环。

⇒ 可达值共 **102** 个：0x00–0x39（58）、0x3A、0x3B–0x4F（21）、0x50、0x51–0x5A（10）、0x5B、0x5C–0x5F（4）、0x60–0x61（2）、0x65–0x66（2）、0x231–0x232（2）。0x233 无 handler（见「与既有结论的差异」）。

#### 记录、槽与上下文模型（✅；修正 E21-7 的 +0xE/+0xF 归属）

- 头 0xC：op u32@0、target u32@4、args u32@8。`target` 语义随族：0x231 为原生偏移；算术/逻辑族为标志掩码（见下）；其余 0 或未用。
- `args` 为子命令字：字节 +8 = 字符串指令前缀（0xF2/0xF3），字节 +9 = 子形态（0x49 = SEH 链单元，见 0x52/0x5A/0x5B）；其余 0。
- 三槽 ×0x14 @0xC/@0x20/@0x34：kind u32@0、refA u32@4、refB u32@8、reloc u8@0xC（≠0 加 [0x7D98B0]）、width u8@0xD（8/16/32/64；64 按 32 处理）、u8@0xE（观测默认 0x20，无读路径，❓）、stride u8@0xF（refB 元素步长，0 按 1）、addend u32@0x10。
- kind：**0x8C** 寄存器（refA=访问器号）；**0x8D** 内存左值（`address = 访问器(refA) + 访问器(refB)*stride + addend`，reloc 加基址，按 width 读；唯一例外：0x51 的槽 1 取地址不取值）；**0x8F/0x90** 立即数（值=addend，0x8F 支持 reloc）。
- 访问器：getter 表 0x752AE2 / setter 表 0x752E04，各 53 项：0=nil；1–4=dword0–3 的字节 0；5–8=dword0–3 的字节 1；9–20=dword4–15 的字节 0；21–36=dword0–15 低字；37–52=dword0–15 全字。
- 上下文（ctx = 槽块基址 0x7D98C0+n*0x64 之 +0x10）：ctx+0x00..0x1C = EAX、ECX、EDX、EBX、ESP、EBP、ESI、EDI（入口 thunk 0x757A34 由 pushal/pushfd 填入，出口回填）；ctx+0x20..0x2C = r8–r11 暂存（r10/r11 作字符串指令 ESI/EDI，r9–r11 由 0x5E/0x5F 保存）；**ctx+0x40 = 保存的 fs:[0]（SEH 链头）**（入口 0x7529A8 写入、出口 0x7529CC 还原），ctx+0x48/0x4C = TEB 栈界；**ctx+0x50 = EFLAGS 位图**。
- 标志（ctx+0x50，x86 EFLAGS 位）：CF=0x1、PF=0x4、AF=0x10、ZF=0x40、SF=0x80、DF=0x400、OF=0x800。算术/逻辑 handler 经 0x75358C(结果, 操作数, 操作数, mode) 按 record.target 掩码更新：低位 0x1/0x2/0x4/0x8/0x10/0x80 分别选择「计算 CF/PF/AF/ZF/SF/OF」；0x100–0x8000 依次「强制清」同序 8 标志；0x10000–0x800000 依次「强制置」。样本观测：ADD/SUB/CMP 掩码 0x9F，INC/DEC 0x9E，AND/OR/XOR 0x811A（清 CF/OF、算 SF/ZF/PF），CMP-before-branch 0x8（仅 ZF）。
- 槽写入 helper 0x7533EC 只写 0x8C/0x8D；0x8F/0x90 只读。
- 退出/让出：0x60、0x61、0x2B 非立即路径把值写入 [ebp-4] 后走 0x757985（SEH 收尾）→ 0x7579B2 返回宿主；0x231 在循环内直调并继续。

#### 操作码表（102 个可达值 + 0x233 枚举）

样本列 = `data/bsxx.dat` 程序表 33,987 条中的出现数（同一程序表；0x231/0x233 为 0）。

| 值 | handler RVA | 形态（操作数） | 语义 | 样本 | 证据 |
|---|---|---|---|---|---|
| 0x00 | 0x753B36（循环顶） | — | 原地重分派（不前进；halt/占位） | 2 | ❓ |
| 0x01 | 0x756D1B | 3 槽；v0=目的 | DEC：v0←v0−1，写回槽 0，按 target 置标志 | 262 | ✅ |
| 0x02 | 0x756C71 | 3 槽 | INC：v0←v0+1，写回，置标志 | 280 | ✅ |
| 0x03 | 0x753D87 | — | NOP：仅 `esi++` | 111 | ✅ |
| 0x04 | 0x753D8D | v0=低 32 位、v1=高 32 位、v2=计数 | SHLD：(v1:v0) 左移 (v2&0x1F) 位，低 32 位写槽 0，置标志（mode=1） | 0 | ✅ |
| 0x05 | 0x753E15 | 同上 | SHRD：64 位右移，低 32 位写槽 0，置标志 | 0 | ✅ |
| 0x06 | 0x753E9D | 3 槽 | BSWAP：v0 字节序反转（width=16 时结果 0，疑原厂空缺 ❓） | 0 | ✅ |
| 0x07 | 0x753EFF | v0=除数；被除数取隐式 AL/AX/EAX（+AH/DX/EDX） | IDIV：商→AX/EAX，余数→AH/DX；8/16 位 `idiv` 直接、32 位经 0x74D128 有符号 64÷64 | 4 | ✅（32 位符号细节 ❓） |
| 0x08 | 0x754098 | 同 0x07 | DIV（无符号）：8/16 位 `div`；32 位复用 0x74D128（dividend≥2^31 时可能偏离 x86 DIV ❓） | 1 | ✅ |
| 0x09 | 0x754239 | v0=乘数 | IMUL 一操作数：AL×v0→AX、AX×v0→DX:AX、EAX×v0→EDX:EAX；溢出置 CF/OF | 38 | ✅ |
| 0x0A | 0x7545D8 | v0=乘数 | MUL：同上，CF/OF=高半≠0 | 0 | ✅ |
| 0x0B | 0x754829 | 3 槽 | NEG：v0←0−v0，写回，置标志 | 2 | ✅ |
| 0x0C | 0x7548D0 | 3 槽 | NOT：v0←¬v0，写回，无标志 | 0 | ✅ |
| 0x0D | 0x754950 | args+8=0xF2/F3 时 REP | MOVSB：[ESI]→[EDI]，两指针按 DF 增减；REP 计数 ECX | 0 | ✅ |
| 0x0E | 0x754950 | 同上 | MOVSW | 5 | ✅ |
| 0x0F | 0x754950 | 同上（样本含 0xF3） | MOVSD | 23 | ✅ |
| 0x10 | 0x754950 | 同上 | STOSB：AL→[EDI]，EDI 按 DF 增减 | 0 | ✅ |
| 0x11 | 0x754950 | 同上 | STOSW | 0 | ✅ |
| 0x12 | 0x754950 | 同上 | STOSD | 0 | ✅ |
| 0x13 | 0x754950 | 同上 | LODSB：[ESI]→AL | 0 | ✅ |
| 0x14 | 0x754950 | 同上 | LODSW | 0 | ✅ |
| 0x15 | 0x754950 | 同上 | LODSD | 0 | ✅ |
| 0x16 | 0x754950 | 同上；F3 重复至 ZF=0、F2 重复至 ZF=1 | CMPSB：标志=[ESI]−[EDI] | 0 | ✅ |
| 0x17 | 0x754950 | 同上 | CMPSW | 0 | ✅ |
| 0x18 | 0x754950 | 同上 | CMPSD | 0 | ✅ |
| 0x19 | 0x754950 | 同上 | SCASB：标志=AL−[EDI] | 0 | ✅ |
| 0x1A | 0x754950 | 同上 | SCASW | 0 | ✅ |
| 0x1B | 0x754950 | 同上 | SCASD | 0 | ✅ |
| 0x1C | 0x754E2E | — | STC（置 CF=0x1） | 0 | ✅ |
| 0x1D | 0x754E46 | — | CLC | 0 | ✅ |
| 0x1E | 0x754E5E | — | STD（置 DF=0x400） | 0 | ✅ |
| 0x1F | 0x754E76 | — | CLD | 0 | ✅ |
| 0x20 | 0x754E8E | — | CDQ：EDX←sign(EAX)（0/−1） | 39 | ✅ |
| 0x21 | 0x754EB1 | — | CMC：CF←¬CF | 16 | ✅ |
| 0x22 | 0x754EDC | v0=值、v1=计数 | RCR：经 CF 循环右移 (v1&0xFF)%32 次，写回，置标志 | 0 | ✅ |
| 0x23 | 0x755167 | 同上 | RCL | 0 | ✅ |
| 0x24 | 0x7553DE | 同上 | SHL：逻辑左移，CF=末位出，置标志 | 0 | ✅ |
| 0x25 | 0x755657 | 同上 | SAR：算术右移（符号填充） | 1 | ✅ |
| 0x26 | 0x75592F | 同上 | ROL | 0 | ✅ |
| 0x27 | 0x755BF1 | 同上 | ROR | 0 | ✅ |
| 0x28 | 0x7553DE | 同上 | SHL（与 0x24 同 handler，别名） | 49 | ✅ |
| 0x29 | 0x755EB2 | 同上 | SHR：逻辑右移 | 18 | ✅ |
| 0x2A | 0x756136 | 跳转目标=槽 0.addend | LOOP：ECX−1，≠0 时跳转 | 0 | ✅ |
| 0x2B | 0x756153 | 槽 0 | 槽 0.kind=0x90 → 无条件跳转（esi=槽 0.addend）；否则以槽 0 值退出宿主 | 816 | ✅（非立即路径 ❓） |
| 0x2C | 0x7561D8 | 跳转目标=槽 0.addend | JZ（ZF） | 1123 | ✅ |
| 0x2D | 0x7561FA | 同上 | JNZ | 845 | ✅ |
| 0x2E | 0x75621C | 同上 | JS | 0 | ✅ |
| 0x2F | 0x75623E | 同上 | JNS | 2 | ✅ |
| 0x30 | 0x756260 | 同上 | JP | 0 | ✅ |
| 0x31 | 0x756282 | 同上 | JNP | 0 | ✅ |
| 0x32 | 0x7562A4 | 同上 | JO | 0 | ✅ |
| 0x33 | 0x7562C6 | 同上 | JNO | 0 | ✅ |
| 0x34 | 0x7562E8 | 同上 | JL（SF≠OF） | 121 | ✅ |
| 0x35 | 0x75631C | 同上 | JGE | 6 | ✅ |
| 0x36 | 0x756350 | 同上 | JLE（ZF 或 SF≠OF） | 66 | ✅ |
| 0x37 | 0x756398 | 同上 | JG | 14 | ✅ |
| 0x38 | 0x7563E0 | 同上 | JB（CF） | 36 | ✅ |
| 0x39 | 0x756402 | 同上 | JAE | 16 | ✅ |
| 0x3A | 0x756424 | 同上 | JBE（CF 或 ZF） | 39 | ✅ |
| 0x3B | 0x75645A | 同上 | JA（¬CF 且 ¬ZF） | 50 | ✅ |
| 0x3C | 0x756490 | v0=目的 | SETZ：槽 0←(ZF?1:0) | 11 | ✅ |
| 0x3D | 0x7564DE | 同上 | SETNZ | 9 | ✅ |
| 0x3E | 0x75652C | 同上 | SETS | 0 | ✅ |
| 0x3F | 0x75657A | 同上 | SETNS | 0 | ✅ |
| 0x40 | 0x7565C8 | 同上 | SETP | 0 | ✅ |
| 0x41 | 0x756616 | 同上 | SETNP | 0 | ✅ |
| 0x42 | 0x756664 | 同上 | SETO | 0 | ✅ |
| 0x43 | 0x7566B2 | 同上 | SETNO | 0 | ✅ |
| 0x44 | 0x756700 | 同上 | SETL | 0 | ✅ |
| 0x45 | 0x756760 | 同上 | SETGE | 0 | ✅ |
| 0x46 | 0x7567C0 | 同上 | SETLE | 0 | ✅ |
| 0x47 | 0x756834 | 同上 | SETG | 1 | ✅ |
| 0x48 | 0x7568A8 | 同上 | SETB（CF） | 0 | ✅ |
| 0x49 | 0x7568F6 | 同上 | SETAE | 0 | ✅ |
| 0x4A | 0x756944 | 同上 | SETBE | 0 | ✅ |
| 0x4B | 0x7569A6 | 同上 | SETA | 0 | ✅ |
| 0x4C | 0x756A08 | v0、v1 | ADC：v0←v0+v1+CF，写回，置标志 | 12 | ✅ |
| 0x4D | 0x756BCF | 同上 | ADD | 783 | ✅ |
| 0x4E | 0x756DC5 | 同上 | SBB：v0←v0−v1−CF | 23 | ✅ |
| 0x4F | 0x756F86 | 同上 | SUB | 76 | ✅ |
| 0x50 | 0x757028 | v0、v1 | CMP：只算 v0−v1 标志（target=0x9F/0x8），不写回 | 1251 | ✅ |
| 0x51 | 0x7570A0 | v0=目的、v1=左值槽 | LEA：槽 0←槽 1 的地址（0x8D 不取值） | 1831 | ✅ |
| 0x52 | 0x7570FA | args=0：v0←v1；args=0x4900：槽 0/槽 1 之一为 0x8D 地址 | MOV（args=0）；间接载入/存储（args=0x4900）：经 VM 数据段（0x752980/0x752984）按地址读写，地址 0 别名 ctx+0x40（SEH 链） | 12330 | ✅（段基址 ❓） |
| 0x53 | 0x757240 | v0=目的（宽 16/32）、v1=源（宽 8/16） | MOVZX 零扩展 | 89 | ✅ |
| 0x54 | 0x7572D1 | 同上 | MOVSX 符号扩展 | 14 | ✅ |
| 0x55 | 0x757360 | v0、v1 | XCHG：槽 0↔槽 1（双写） | 46 | ✅（命名 ❓） |
| 0x56 | 0x7573B4 | v0、v1 | XOR：写回，target=0x811A 类标志 | 1149 | ✅ |
| 0x57 | 0x757456 | 同上 | AND：写回，置标志 | 30 | ✅ |
| 0x58 | 0x7574F8 | 同上 | TEST：只算 AND 标志，不写回 | 869 | ✅ |
| 0x59 | 0x757570 | 同上 | OR：写回，置标志 | 24 | ✅ |
| 0x5A | 0x757612 | v0（按 width 8/16/32）；args=0x4900 → 压 ctx+0x40 | PUSH：ESP−width 后存值；0x49 形态压 SEH 链头 | 4220 | ✅ |
| 0x5B | 0x7576A1 | v0（目的）；args=0x4900 → 弹到 ctx+0x40 | POP：从 ESP 取值写槽 0；0x49 形态弹到 SEH 链头 | 2042 | ✅ |
| 0x5C | 0x757736 | — | PUSHF：压 ctx+0x50 | 18 | ✅ |
| 0x5D | 0x757751 | — | POPF：弹到 ctx+0x50 | 142 | ✅ |
| 0x5E | 0x75776C | — | PUSHSTATE：压 ESP、EBP、ESI、EDI、保存 SP、r9、r10、r11 | 9 | ✅ |
| 0x5F | 0x757820 | — | POPSTATE：逆序弹回并恢复 SP | 9 | ✅ |
| 0x60 | 0x7578D4 | 槽 0=目标、槽 1=参数指针 | CALLHOST：目标=（槽 0.kind=0x90 ? 槽 0 值+基址 : 槽 0 值）；把槽 1 值+基址压栈后以目标值退出宿主 | 3382 | ✅ |
| 0x61 | 0x757979 | 槽 0.addend | RET/YIELD：以槽 0.addend+基址退出宿主 | 974 | ✅（宿主契约 ❓） |
| 0x65 | 0x756193 | 跳转目标=槽 0.addend | JECXZ-16：CX=0 时跳转 | 0 | ✅ |
| 0x66 | 0x7561B6 | 同上 | JECXZ-32：ECX=0 时跳转 | 3 | ✅ |
| 0x231 | 0x753B4D | target@4、args@8 | NATIVECALL：target=[rec+4]+delta，args=&rec.args，返回值即下一条 esi | 0 | ✅ |
| 0x232 | 0x757935 | 槽 0=跳转目标、槽 1=参数 | PUSHARG+JMP：把槽 1 值+基址压栈，esi=槽 0.addend | 575 | ✅ |
| 0x233 | 无 | — | 无 handler：比较链落空回主循环原地重分派 | 0 | ✅ |

#### 与既有结论的差异（适配器须回写）

1. **0x5B 有 handler（0x7576A1）**：比较链 0x753CEA `cmp eax,0x5B; je` 实证；`vm.rs` 的 `DISPATCH` 以 (0x51,0x5A)+(0x5C,0x5F) 漏掉 0x5B → 现行实现会把 POP 记录误报成 `unknown BSXScript instruction 0x5b`。
2. **0x233 无 handler**：`sub eax,0x1CC; je 0x757935` 只覆盖 0x232，0x233 落回 0x753B36 原地重分派；E21-6「0x233 走比较链」不成立，`vm.rs` 的 (0x231,0x233) 区间过宽。样本程序表中 0x231/0x233 各 0 条。
3. **0x60 形态补齐**：slot0.kind=0x90 才加基址（否则按变量值），slot1 一律加基址后压栈；样本 slot0 kind=0x90/reloc=0、slot1 kind=0x8F/reloc=0。
4. 0x04/0x05 为 64 位对移位（SHLD/SHRD）而非未定义；0x51 为 LEA（解析器对 0x51 槽 1 特判「取地址不取值」，E21-7 未记）。
5. **勘误（2026-12-07，02.11b 实现回写）**：§02.10.5 的操作码表 0x5E/0x5F 行把 `PUSHSTATE/POPSTATE` 的压栈序写成 ctx 相对；handler `0x75776C`/`0x757820` 实证为 base 相对（base=ctx−0x10），序为 EAX/ECX/EDX/EBX/SP/EBP/ESI/EDI。实现按字节序落地，勘误同步 `docs/native-api/bishop.md`。

#### 未决（❓ 静态不可判；02.10b/02.10c 实现前必须解或红标 SATD）

- **脚本内存段基址**：0x752980/0x752984 经 FS 段读写（`mov eax, fs:[eax]` / `mov fs:[eax], edx`）；入口只把 fs:[0]/fs:[0x18] 读入 ctx+0x40…0x4C 并改 TEB 栈界，未在解释器内改 FS 选择子。段基址来源（LDT、TEB 偏置或启动期其他代码）静态未定；0x52（args=0x4900）与一切 0x8D 取值语义都依赖它。
- 槽字节 +0xE 无读路径（观测默认 0x20），语义未定。
- 0x00：唯一行为是原地重分派；2 条样本（一条为全零 bss 记录），未观察执行。
- 0x61：返回值落在 VM thunk/脚本区（样本 VA ≈0xCA6xxx），宿主续体契约未定。
- 0x2B 非立即路径样本 0 条，宿主语义未定。
- 0x55 双槽互写按 XCHG 命名，待行为验收。
- 0x06 width=16 返回 0（非 bswap16），疑原厂实现空缺。
- 0x07/0x08 的 32 位路径共用 0x74D128（有符号 64÷64），0x08 的 u32 语义在 dividend≥2^31 时可能偏离 x86 DIV。

#### 复跑（只读；脚本与输出在仓外）

```
python3 ~/.pc2android/analysis/bishop-unpack/opcodes-02-10/disasm_opcodes.py
# 重建 opcode-map.tsv（101 条表项；0x231 为内联特例单列）与 handlers/*.txt（86 个唯一 handler 反汇编）
python3 - <<'PY'
import hashlib
BASE=0x400000
for f in ['kkmp.final.bin','kkmp.unpacked.bin','kkmp.round100.unpacked.bin','kkmp.final.round22.bin']:
    d=open('/Users/pengweiye/.pc2android/analysis/bishop-unpack/'+f,'rb').read()
    seg=d[0x752A80-BASE:0x757A34-BASE]
    print(f, hashlib.sha256(seg).hexdigest()[:16])
PY
```

## 02.10.6 压缩码流 loader 展开（2026-12-07，只读静态取证）

**结论**：五个最小路径值（`boot` 0xd8c、`boot_end` 0xeab、`title` 0xefa、`opening` 0xf48、`L00_001` 0x37a97）是 `data/bsxx.dat` **标签索引的代码偏移**，相对代码基址 **0x100**（`@0x2C`=0x100、`@0x30`=0x169369），不是 0x400 ✅；「loader 展开」不是「紧凑流 → 0x48 记录」的转译，而是 BSXScript **单字节操作码字节码**的直接解码：全流 128,338 条指令、46 个不同操作码值、0 未知值、终址 = 块尾 0x169469 精确、2,010/2,010 标签偏移落在指令边界、每个标签首指令是 `0x38 <标签号>`（操作数 = 自身序号，恒等置换）✅。`op 0x60` 的 580 即时目标与 53 变量记录属于 exe 内**静态驻留的 0x48 字节记录程序**（`arr=[0x7D98A8]`）：210 份全尺寸转储中 204 份逐字节同一、6 份仅差两处已登记 `SCRIPT_PATCH` 单字节（0xCCAEB7/0xCF342F），最早 `kkmp.unpacked.bin` 已含全部记录 ⇒ 静态镜像内容；02-8-notes round122–125 口径（VM runner 0x70E9D0 由载荷入口 0xD915B7 调用、PlayDRM 表单/记录读写在其中）判其为 **Enigma 虚拟化启动程序**，与 bsxx.dat 字节码是两套 VM ✅ ⇒「展开 bsxx.dat 得 CALLHOST 到达集」链不成立，02.10b 的 `SATD-bishop-subset-arrival` 前提须重述（见「与既有结论的差异」）。

### 容器、描述符与标签表（✅ 字节级）

- 容器 `data/bsxx.dat` 4,573,162 B：签名 `BSXScript 3.3\0`（16 B）；`@0x2C` = 代码偏移 0x100、`@0x30` = 代码长 0x169369（代码块 `[0x100,0x169469)`）；`@0x34` = 0x90DE = 37,086（与 §02.7 文本串数一致 ⚠️ 语义按对位推断）；`@0x38` 起 14 组 (u32 offset, u32 size) 描述符逐项与实测表起点吻合：标签索引 (0x169470, 0x3ED0 = 2,010×8)、标签名 (0x16D340, 0xF934)、对象索引 (0x17CC80, 0x11C84 = 18,209×4)、对象名 (0x18E910, 0x75A6C)、0x204380–0x229E40 的变量/角色名/消息诸表（偏移列表与 UTF-16 块成对出现）；末组 size 0x2E73E6 超出文件尾 ❓（实际消息块 `0x229E40–EOF` 为 2,304,426 B）。`@0x10` = 0x400 的语义 ❓；`§02.7` 把它当代码起点的清点行以本节为准修正。
- 标签索引 2,010 × (u32 code_off, u32 name_off)；`name_off` 以 UTF-16 码元相对 0x16D340（名以 NUL 结尾、偶对齐）；`code_off` 相对代码基址 0x100。**基址判定**：以 0x100 为基址线性解码，2,010/2,010 标签偏移落在指令边界；以 0x400 为基址仅 73/2,010 ⇒ 基址 0x100 实证 ✅。
- 标签自证：2,010 个标签偏移处首字节均为 `0x38`，其 u32 = 该标签序号（identity 置换），即「标签 id ↔ 入口指令」可双向校验 ✅。五值对应标签号 2/3/4/5/6，文件偏移 = 0x100 + code_off：boot @0xe8c、boot_end @0xfab、title @0xffa、opening @0x1048、L00_001 @0x37b97。

### 指令编码与解码算法（长度 ✅；操作数语义部分 ❓）

单字节操作码 + 定长/变长操作数；长度表与独立开源实现 `crskycode/BSXScript_Tool` 的 `ExtractTextByOpcodeOrder`（3.0–3.3 签名同族）一致，仅作格式交叉、未取代码：

| op | 长度 | 已证操作数形态 |
|---|---|---|
| 0x00/0x01/0x02 | 1 | 控制流单字节（工具注：goto boot label / return）❓ |
| 0x03/0x07/0x08/0x09 | 5 | u32 标签号（全量 < 2,010，0 越界）✅ |
| 0x04/0x05/0x06 | 5 | u32 代码块相对偏移（0x04×778、0x06×1,410 全量落在指令边界；0x05 本数据 0 例）✅ |
| 0x0C–0x11、0x13–0x19、0x3A–0x3C | 18 | 表达式算子；操作数字段布局未证 ❓ |
| 0x12（mov） | 18 | 同 18 字节族；含对象/变量引用字段 ❓ |
| 0x1A/0x1B/0x1C/0x3D | 12 | 一元/赋值类；字段布局 ❓ |
| 0x1D（message） | 4×v2 + v1 + 6 | v2 = code[+1] ∈ {0,1,2}（37,000 条）；v2 > 1 时 v1 = 4×u32(code+10) |
| 0x1E–0x32 | 1 | UI/流程单字节族（工具注）❓ |
| 0x33 | 13 | ❓ |
| 0x34/0x36 | 5 | 操作数含 0xFFFFFFFF 哨兵（语义 ❓） |
| 0x38 | 5 | 标签标记：u32 = 自身标签号（2,010 条，identity）✅（执行语义 = 标记 ❓） |
| 0x35/0x37/0x39 | 1 | ❓ |
| 0x3E | 5 + 4×n | n = u32(code+1) ❓ |
| 0x3F–0x41 | 1 | ❓ |

- 全流解码：128,338 条指令、46 个操作码值（0x00、0x03、0x04、0x06、0x08–0x0A、0x0C–0x0E、0x10–0x15、0x17–0x19、0x1B–0x1F、0x21–0x23、0x26–0x28、0x2A–0x32、0x33–0x38、0x3F；0x01/0x02/0x05/0x07/0x0B/0x0F/0x16/0x1A/0x20/0x24/0x25/0x29/0x39–0x3E/0x40/0x41 未出现）、0 未知、终址精确 ✅。
- 标签图（0x03/0x07/0x08/0x09 边）：boot(2) → boot_end(3) 为唯一边入（0x08 03）；title(4)/opening(5) **0 处标签边引用**；opening(5) → L00_001(6)（0x09 06）；prologue(17) → main(18)（0x03 12），main 自环。⇒「boot→boot_end→title→首场景」不是静态标签链；title/opening 由引擎按入口选择（规则 ❓）。

### 与 0x48 记录 VM 的关系（✅ 两套 VM 判分）与 580+53 交叉

- 记录块 VA 0xCA43F7–0xD916EB（11,606 × 0x48 记录 + 33,987×4 偏移表 @0xD703DF）在 210 份全尺寸转储中 204 份逐字节同一、6 份仅差两处 `SCRIPT_PATCH` 单字节（0xCCAEB7/0xCF342F），最早 `kkmp.unpacked.bin` 已含 ⇒ 静态镜像内容，从无运行期「展开」步骤 ✅；217 份转储对 bsxx.dat 流前缀与名表 0 命中，与 `BSA OPEN=0` 一致（⚠️ 转储为定点快照）⇒ 本副本自然 run 从未执行 bsxx.dat 读取。
- 交叉数据（本门重算）：op 0x60 即时目标 580 个（min 0x5FF724、max 0x70C560，全部位于可执行节；样本 0x5FF724 `push ebx; test eax,eax; jle`、0x70C560 `push ebp; mov ebp,esp; add esp,0xfffffee8`）、变量目标记录 53 条 ✅。它们是保护壳 VM 的调用面，**不是**六单元/游戏脚本的 API 面；bsxx.dat 的宿主调用路径在可读数据中不存在（18 字节算子族的操作数字段布局未证，❓ 归 02.10e）。
- 六名复证：`ScrollBar`/`CHInfoWindow`/`territory`/`training`/`day_result`/`check_achievement` 与 `LoadExScript`/`OutputData`/`InputData` 在 bsxx.dat 的标签名/对象名/文本（ASCII + UTF-16LE）各 0 命中 ✅ ⇒ 六单元重写注册表路径不因本门改变。

### 与既有结论的差异（适配器须回写）

1. **代码基址 0x100（非 0x400）**：§02.7 的「代码 0x400–0x169369」来自 `@0x10`；实测 `@0x2C/@0x30` 与 2,010/2,010 标签边界检验一致为 0x100。
2. **不存在「紧凑流 → 0x48 记录」loader**：bsxx.dat 是单字节字节码；0x48 记录程序为 Enigma 虚拟化启动程序（静态驻留、跨转储同一）。§02.10.1/§02.10.5 的 102 值目录与 02.11a–c 实现照旧有效，但归属是保护壳 VM，不是 BSXScript。
3. **580+53 到达集重述**：`SATD-bishop-subset-arrival` 的阻断点不是「loader 展开」，而是 BSXX 执行语义/引擎入口选择（本门 ❓ 清单）；不再以 CALLHOST 行做六单元 API 分母（分母保持 638 行现状，状态不改）。
4. **标签 id → 入口映射规则（接口常数）**：`label_id i → code_off = label_index[i].0 → 文件 0x100+code_off`；加载时全表校验 `code[0x100+code_off] == 0x38 且 u32(+1) == i`，任一不符具名失败；标签号操作数（0x03/0x07/0x08/0x09/0x38）越界即失败；偏移操作数（0x04/0x05/0x06）不在指令边界即失败。脚本标签没有原生 VA 入口——「展开后原生入口」即上述标记指令位置。

### adopt 实现方案

- `script.rs`：在既有 `open_script_pack` 之上增 `BsxProgram`——容器头有界读（签名/版本/描述符）、标签表与名区、指令解码（长度表 + 0x1D/0x3E 变长 + 未知值拒绝 + 全表标签边界自检）。Bishop 专有格式，⊘ 入共享 crate（共享 crate 无此格式；Lua 四前端不覆盖 BSXScript，§技术要点判据沿用）。
- `bootstrap.rs`：`bsxx.dat` 只读挂载；启动序扩展为 `embed.bsa → boot.lua → LoadExScript → bsxx.dat 程序`；程序对象与标签映射交给 `Machine`。
- `vm.rs`/`system.rs`：BSXScript 执行器只落地已证形态（0x38 标记、0x03/0x07/0x08/0x09 标签边、0x04/0x05/0x06 边界偏移、长度表）；18 字节算子族与 0x1E–0x32 单字节族在操作数语义未证前逐 op 具名拒绝并登 SATD；`LoadExScript` 六名注册表与重写单元沿用 02.10c。

### 失败可见策略

签名/版本不符、描述符越出文件、代码块/标签表越界、标签号越界、标签偏移非指令边界、标签首指令非 0x38 或 id 不符、未知操作码（含块内偏移与字节值）、0x1D 变体 v2 ∉ {0,1,2}、0x3E 长度越界——全部具名失败；⊘ 部分解码冒充成功，⊘ 未知值跳 1 字节续走。

### 对 02.10c 视觉验收的解锁关系与验收重冻结

- 本门完成**解码层**；视觉验收（title/enter/first_line）还需要**执行层**：18 字节算子族操作数语义、0x1E–0x32 流程族、title/opening 的引擎入口选择、宿主分派。引擎解释器/派发表未在可读镜像定位（`BSXScript` 魔数、`bsxx.dat`/`bsxx` 串、长度表均 0 命中；疑在 PlayDRM 暗区 VA 0x852000–0xAF2000，❓）；adopt 路线以自实现解释器取代原引擎。后续阻断按层登记：解码/映射（本门冻结，02.10d）→ boot 路径到达集与执行语义（02.10e）→ 视觉验收叶。
- §02.10.3 重冻结建议：3/15 定义不变，视觉验收随 02.10d/02.10e 落地后的实施叶执行；02.10c 叶维持未勾，⊘ 以夹具锚代勾。

### 未决（❓ 清单）

1. 18 字节算子族（0x0C–0x11/0x13–0x19/0x3A–0x3C 与 0x12 mov）的操作数字段布局；0x1E–0x32 单字节族语义；0x33/0x3E/0x34/0x36 载荷与哨兵。
2. title(4)/opening(5) 的引擎入口选择规则（按名/固定 id/外部事件）。
3. 0x38 除标签标记外的执行语义（恰每标签一次、identity，未观察执行）。
4. `@0x10`=0x400 与末组描述符 size 0x2E73E6 的语义。
5. BSXX 解释器/派发表的 RVA（可读镜像未定位）。
6. 0x1D 变体 v2 的 3.3 语义细节（工具按 3.0 的 v2∈{0,1,2,3} 处理，本数据仅见 0/1/2）。

### 复跑（只读；游戏目录零写入）

```
python3 - <<'PY'
import struct, os
ROOT = os.path.expanduser('~/Downloads/黑教室/解压/黒の教室')
d = open(os.path.join(ROOT, 'data', 'bsxx.dat'), 'rb').read()
B, E = 0x100, 0x100 + 0x169369
LEN = {0x00:1,0x01:1,0x02:1,0x03:5,0x04:5,0x05:5,0x06:5,0x07:5,0x08:5,0x09:5,0x0A:1,0x0B:1,
       0x12:18,0x1A:12,0x1B:12,0x1C:12,0x33:13,0x34:5,0x35:1,0x36:5,0x37:1,0x38:5,0x39:1,0x3D:12,0x3E:5}
LEN.update({k:18 for k in (0x0C,0x0D,0x0E,0x0F,0x10,0x11,0x13,0x14,0x15,0x16,0x17,0x18,0x19,0x3A,0x3B,0x3C)})
u32 = lambda p: struct.unpack_from('<I', d, p)[0]
a, bounds, n, unk = B, set(), 0, 0
while a < E:
    bounds.add(a); op = d[a]
    if op == 0x1D:
        v2 = d[a+1]; v1 = 4*u32(a+10) if v2 > 1 else 0; step = v1 + 4*v2 + 6
    elif 0x1E <= op <= 0x32 or 0x3F <= op <= 0x41: step = 1
    elif op == 0x3E: step = 5 + 4*u32(a+1)
    elif op in LEN: step = LEN[op]
    else: unk += 1; step = 1
    a += step; n += 1
# 注：0x1E–0x32/0x3F–0x41 的 1 字节步长在 46 个实见值内与工具表一致
N = 2010
labels = [u32(0x169470 + 8*i) for i in range(N)]
print('instrs', n, 'unknown', unk, 'end', hex(a), a == E)
print('labels on boundary', sum(1 for L in labels if B+L in bounds), '/', N)
print('0x38 identity', sum(1 for i, L in enumerate(labels) if d[B+L] == 0x38 and u32(B+L+1) == i), '/', N)
PY
```

## 02.10.7 0x37 场景命令表（2026-12-08）

**结论**：`0x37` 的消费点不可读，且是「命令表与其名字注册表一并缺席」，不是「可读镜像内未查到」——三条独立证据见下。26 站点操作数形态已全量实测：恒为单参数、descriptor 2/3 名字 id；4 站为引擎入口名（`title`→`title`、`opening`→`op`、`staffroll`→`staffroll`、`map_main`→`custom map`），22 站为表达式名（`is animeted #result , 1`×7、`random bg`×7、`ActionType1`×7、`random #w,5`×1）。操作数不是脚本标签（`op`/`custom map` 在 2,010 标签表 0 命中），而是引擎侧名字注册表的键（`op`/`staffroll` 与 `data/movie/op.mpg`/`staffroll.mpg` 逐字同名 ✅；`title`/`custom map` 与 `data/bsxx.cfg` 的 `[title phase]`/`[custom map phase]` 对应 ⚠️）⇒ `0x37` 是按名触发引擎侧条目的调用。其效果模型不落地，具名拒绝保持；⊘ 以「开始场景」单一读法补全——22/26 站操作数为表达式名，该读法已被数据推翻。

### 站点全量（✅ 字节级；`data/bsxx.dat` 代码块 [0x100,0x169469)，128,338 指令全解码、终址精确）

| 站型 | 站点（文件偏移） | arg1（name id/文本） | 站后序列（实测） |
|---|---|---|---|
| 入口体 | 0x1047 `title` / 0x118f `opening` / 0x2555 `staffroll` / 0x514a `map_main` | n2 `title` / n3 `op` / n9 `staffroll` / n68 `custom map` | 下一 `0x38` marker ×2（title/staffroll）；`0x03 goto prologue(17)`（opening）；`0x11` 算子 + `0x06` 条件跳 + `0x03 goto`（map_main） |
| eyecatch 表达式 | 0x25e1, 0x2bb0, 0x2dd0, 0x2ff0, 0x3210, 0x3430, 0x3650 | n10 `is animeted #result , 1` | `0x10` 算子 + `0x06` 条件跳 |
| | 0x26b8 | n14 `random #w,5` | `0x11` 算子 + `0x06` 条件跳 |
| | 0x2623, 0x2bf2, 0x2e12, 0x3032, 0x3252, 0x3472, 0x3692 | n11 `random bg` | `0x27(1,3)` 帧等待 |
| | 0x2680, 0x2c4f, 0x2e6f, 0x308f, 0x32af, 0x34cf, 0x36ef | n12 `ActionType1` | `0x1e('eyecatch_bar',2)` |

（4+7+1+7+7 = 26 ✅。）补充实测：①每站前恰为连续 `0x12` dest kind 4 写，arg1 = descriptor 2/3 名字 id，0 越界；②「入口体以 0x37 收尾」仅 title/staffroll 成立（站后即下一 `0x38` marker）；opening 以 `goto prologue` 续、map_main 以 18 字节算子 + 条件跳续——`docs/native-api/bishop.md` §Compact command mapping 的「entry bodies end on it」按此精确化（不改该节历史）；③descriptor 2/3 共 18,209 名，仅 4 名含空格/`#`：n10/n11/n14 与 n68 `custom map`；`0x37` 是唯一消费 n10–n14 的操作码（命令参数面内；n10–n14 中 `0x1e` 只消费 n13 `eyecatch_bar`×7）。

### 可读性判定（✅ 缺席；❓ 藏匿点不可再分）

1. **引擎字符串整体缺席**（210 份 `kkmp.*.bin` 转储逐份实测）：`bsxx`、`BSXScript`、`.bsa`、`movie`、`.mpg`、`BSXS`（u32 立即数）各 0 命中；canonical 镜像（`kkmp.final.bin`，12,447,744 B，VA 0x400000–0xFDF000）对 ASCII/UTF-16 的 `title`/`opening`/`title phase`/`custom map`/`staffroll` 各 0。载入/派发代码必须命名其文件与容器 ⇒ 不在可读字节中。
2. **可读派发表普查**（`FF 24 [85|8D|95|9D|B5|BD]` 字节型 + 表项落可读代码校验）：133 处、123 张 ≥5 项。族已定性：record VM 三表 0x753B90(58)/0x753C96(21)/0x753D08(10)（0x1D 记录=CLC vs 流=message，opcode 空间不同 ✅）；0x6C 簇（0x6C1DD7/0x6C2111/0x6C23E3 等站，界 0xFF/0x24/0x4F）= TRegExpr p-code 类机（同簇类名 `TRegExpr` 0x6C62A7、`TRegExpr(comp)` 消息 0x6C66B8 起，归属 ⚠️）；0x6ECFDB(0x41) 族 = 非脚本派发（handler 置数值状态码，同簇 0x137–0x1ae；默认径查 `[ebp-0x9c]==5 ∧ [ebp-0x98]==2`；结构判定 ✅，保护侧归属 ⚠️）——唯一 0x00–0x41 界表不是引擎命令表；无任何表 handler 表现为「读名字→查名字表」。
3. **暗区边界**（canonical 镜像页级）：0x86F000–0x9AF000、0x9B0000–0xAF2000 全零（≈2.9 MB；0x9AF000 单页仅两段 trampoline：0x9AF158 `mov eax,[esp+4]; ret 4`、0x9AF18A `xor eax,eax; ret 4`）。round130/148 在 0x86F000 起有少量页内容（区段零页率约 71%），引擎字符串仍 0 命中。
4. **运行时生成无证据**：可读代码未见向这些地址构造或解码表的路径。

⇒ 命令表确不可读。可读区内的「最小可用替代」不是引擎入口直连——title/opening 的引擎启动函数在可读代码节不可定位（名字常量 0 命中 + 无相关派发），入口与表一并缺席；唯一可直连的入口面是适配器的标签名 seam（`Machine::entry`/`enter`，`SATD-bishop-subset-arrival`）。⊘ 以猜名映射伪造直连。

### adopt 实现方案（具名停止，不造语义）

- `vm.rs`：`0x37` 保持具名拒绝；消息从通用 compact-command 拒绝特化为本节冻结形态——opcode `0x37`、实测 arg1（name id + 文本）、当前标签名（pc 可映回标签）、原因「场景/表达式名注册表不在可读镜像（SATD-bishop-bsx-semantics）」；pc 不前进（02.10f）。
- 入口语义：`title`/`opening` 等入口的选择维持按**标签名**的适配器 seam；⊘ 以 `0x37` 操作数驱动入口（操作数不是标签；`op`/`custom map` 无标签可入）。
- 交付证据：4 个入口体站点的 (label, arg1 名) 对经拒绝消息与既有 `bishop_bsx_boot_reaches=title:0xf47:0x37` 可复核；不新增状态结构（无第二消费方）。
- 解锁条件：仅当 ①owner 提供可通过 PlayDRM 的授权数据取得原厂运行追踪，或 ②外部发行版/文档给出命令表时，才为 `0x37` 立效果实现叶；§02.10.4 选项②优先不变。

### 失败可见

拒绝路径不变：未证/未知命令具名失败、pc 不前进（α⁻ 顺延）；`0x37` 消息必须含操作数（name id + 文本）与标签名（02.10f 测试锚钉住）；⊘ 返回 nil/空场景/静默跳过，⊘ 部分实现冒充完整（ADR 0105）。

### 与 02.10c 视觉验收的关系

零售 boot 停在 `title:0xf47:0x37`；title 帧取决于 `0x37` 的引擎效果（场景启动），本门后仍不可达 ⇒ 02.10c 维持未勾、3/15 与 05.12 证据链不变。`Machine::entry`/`enter` 只证明按名选中 `title`/`opening` 并执行其 `0x38` marker，⊘ 冒充 title 帧或首句。

### 未决（❓）

1. `0x37` 的效果模型（场景名与表达式名两种用途在引擎内如何分流）。
2. PlayDRM 暗区内命令表/名字注册表的结构（若存在）。
3. `op`/`staffroll` 与 movie 同名的语义（是否即影片播放请求）。
4. 站后 18 字节算子的操作数与 `0x37` 结果的值流关系。

### 复跑（只读；脚本内联，游戏目录零写入）

```
python3 - <<'PY'
# 26 站点全量：输出 sites 26 与每站 label/arg1；名字表空格/# 清单 4 项
import struct, os, bisect
d = open(os.path.expanduser('~/Downloads/黑教室/解压/黒の教室/data/bsxx.dat'), 'rb').read()
u = lambda p: struct.unpack_from('<I', d, p)[0]
B, E = 0x100, 0x169469
step = {op: 1 for op in (0x00, 0x01, 0x02, 0x0A, 0x0B, 0x35, 0x37, 0x39)}
step.update({op: 5 for op in (0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x34, 0x36, 0x38)})
step.update({op: 12 for op in (0x1A, 0x1B, 0x1C, 0x3D)})
step.update({op: 18 for op in list(range(0x0C, 0x1A)) + [0x3A, 0x3B, 0x3C]})
step[0x33] = 13
ins, a = [], B
while a < E:
    op = d[a]
    if op == 0x1D: s = 4 * d[a+1] + (4 * u(a+10) if d[a+1] > 1 else 0) + 6
    elif 0x1E <= op <= 0x32 or 0x3F <= op <= 0x41: s = 1
    elif op == 0x3E: s = 5 + 4 * u(a+1)
    else: s = step[op]
    ins.append((a, op)); a += s
assert a == E
def name_at(base, off):
    p = base + 2 * off
    while d[p:p+2] != b'\x00\x00': p += 2
    return d[base + 2*off:p].decode('utf-16le')
objs = [name_at(0x18E910, u(0x17CC80 + 4*i)) for i in range(18209)]
lab = sorted((u(0x169470 + 8*i), name_at(0x16D340, u(0x169470 + 8*i + 4))) for i in range(2010))
starts = [x[0] for x in lab]
def label(a): return lab[bisect.bisect_right(starts, a - B) - 1][1]
def arg1(i):
    j, regs = i - 1, {}
    while j >= 0:
        aa, oop = ins[j]
        if oop == 0x12 and d[aa+6] == 4 and 1 <= u(aa+8) <= 4:
            regs[u(aa+8)] = (d[aa+12], u(aa+14)); j -= 1; continue
        break
    return regs.get(1)
sites = [(a, label(a), arg1(i)) for i, (a, op) in enumerate(ins) if op == 0x37]
print('sites', len(sites))
for a, l, v in sites: print(f'{a:#07x} {l:16s} n{v[1]} {objs[v[1]]!r}')
print('expr-like names', [(i, n) for i, n in enumerate(objs) if ' ' in n or '#' in n])
PY
```

```
python3 - <<'PY'
# 210 份转储引擎字符串缺席 + canonical 零区 + 跳表普查（133 处/123 张）
import os, re, struct
D = os.path.expanduser('~/.pc2android/analysis/bishop-unpack')
pats = [b'bsxx', b'BSXScript', b'.bsa', b'movie', b'.mpg', b'BSXS']
hits = {p: 0 for p in pats}; n = 0
for f in sorted(x for x in os.listdir(D) if x.startswith('kkmp.') and x.endswith('.bin')):
    d = open(os.path.join(D, f), 'rb').read(); n += 1
    for p in pats: hits[p] += p in d
print('dumps', n, 'string hits', hits)
d = open(os.path.join(D, 'kkmp.final.bin'), 'rb').read(); B = 0x400000
def zero(lo, hi): return all(not any(d[x-B:x-B+0x1000]) for x in range(lo, hi, 0x1000))
print('zero', zero(0x86F000, 0x9AF000), zero(0x9B0000, 0xAF2000))
def code(va): return (0x401000<=va<0x562000) or (0x5FD000<=va<0x7DDA00) or (0x7E0000<=va<0x86F000) or (0x9AF000<=va<0x9B0000)
sites = tables = 0
for m in re.finditer(rb'\xff\x24[\x85\x8d\x95\x9d\xb5\xbd]', d):
    sites += 1; t = struct.unpack_from('<I', d, m.start() + 3)[0]; k = 0
    while True:
        a = t - B
        if a < 0 or a + 4 > len(d) or not code(struct.unpack_from('<I', d, a)[0]): break
        k += 1; t += 4
    tables += k >= 5
print('jmp sites', sites, 'validated tables>=5', tables)
PY
```

## 02.10.8 引擎入口与标题场景重写（owner 裁定 2026-12-08）

**裁定与依据**：02.10.7 已冻结 `0x37` 的命令表与名字注册表一并不可读（≈2.9 MB 全零暗区、210 份转储零命中；title/opening 的引擎启动函数在可读代码节不可定位），视觉验收无法以还原语义达成。owner 2026-12-08（ORCHESTRATION W5-D28J 取向回执 / W5-EV13 排期）在「(a) 按现状收」与「(b) 再扩引擎入口/标题场景重写」间选 **(b) 扩重写：自写引擎入口与标题场景**。**重写不是还原**：零售标题 UI 的布局、顺序、文案、输入与全部行为都在不可读引擎侧，任何「还原」声明不成立；重写后的 UI 由本移植定义，crate README、`docs/native-api/bishop.md`、`docs/validation/bishop.md` 三处须写明 `rewritten title scene — not a restoration`。已落能力（bsxx 字节码全解 128,338 指令/46 值、`0x1E`/`0x27`/`0x35` 声明映射、六单元注册表、锚 `bishop_bsx_boot_reaches=title:0xf47:0x37`）不变；本门不新增共享 crate 依赖（沿用 `HostServices::publish_image_resource`、`InputFrame`、`Command::PutVisual`、`TextRun` 既有公面，共享 crate 零改动）。

### 02.10.8.1 重写范围（0x37 入口体 → 适配器自有场景管理器）

`0x37` 语义按站点分域：**入口体 4 站**（`title`@0xf47、`opening`@0x118f、`staffroll`@0x2555、`map_main`@0x514a，§02.10.7 站点表）在重写语义下落到适配器自有的场景管理器；其余 22 站（eyecatch 表达式名）维持 02.10f 的具名停止。交接键 = **当前标签名**（机器执行中的 `current_label`），操作数（name id + 文本）照抄进交接记录但 ⊘ 驱动入口——02.10.7「入口按标签名 seam」原样延续；`0x37` 的引擎效果仍不可读，交接是声明映射（`SATD-bishop-entry-rewrite`），不是观察结果。本节即 02.10.7 对入口体 4 站的替代冻结；§02.10.7 节文不改（历史）。

| 入口体站 | 站点形态（✅ §02.10.7） | 场景管理器动作 | 依据 |
|---|---|---|---|
| `title` | 体以 `0x37` 收尾，站后即下一标签 `opening` 的 `0x38` marker | 挂起机器（pc 不前进）→ Title 场景 | 终站形态：续行会落入异体 |
| `opening` | 站后 `0x03 goto prologue(17)` | 记录具名跳过 → `advance_past_handoff`（pc+1）→ 续行；当前执行层先在 `0x10cf` 的 `0x11` 算子具名停止，跳过规则待到达 | 续行形态 |
| `staffroll` | 体以 `0x37` 收尾 | 具名 `Open`（片尾场景不在最小重写；不续行） | 终站形态 |
| `map_main` | 站后 18 字节算子 + 条件跳 | 具名 `Open` | 续行形态且效果未知 |

**进入游戏的最小切换**：「开始」→ `Machine::enter("prologue")`。依据：`opening` 终条 `0x03 goto prologue`；`prologue` 体先 `0x09 init_variable(0)`/`0x09 init_position(1)`（两体各为 160/32 条 `0x12` + `0x0A`，全部已实现 ✅）再 `0x03 goto main(18)`（「新游戏初始化」按调用序与标签名推断 ⚠️）。`opening` 不作开始路径：其体在 `0x10cf` 的 `0x11` 算子（未解码）先于 `0x37` 具名停止 ✅。`main` 首条 `0x1B`@0x121c（12 字节一元/赋值族，未解码）是 Game 场景的第一个具名停点。

**与六单元 `LoadExScript` 注册表的关系**：标题交接发生在 boot 链之后（六次 `LoadExScript` 全部成功才到 title 体）；场景管理器不计入 `Units`、不加注册表项、不改 `boot_chain`/`units()`——注册表是脚本侧 API 面，场景管理器是引擎入口侧控制器，两者只在「boot 成功后」相遇；boot 失败则无标题场景（失败链不变）。

### 02.10.8.2 实现设计

模块与冻结签名（接口常数，实现须逐字一致）：

```rust
// entry.rs —— 入口交接与场景状态机
pub enum EntryKind { Title, Opening, Staffroll, MapMain }
pub struct EntryHandoff { pub label: String, pub kind: EntryKind, pub name_id: u32, pub name: String, pub pc: usize }
pub enum Scene { Boot, Title, Game, Blocked { message: String } }
pub struct SceneManager { /* scene, menu, handoff 日志, diagnostics */ }
impl SceneManager {
    pub fn on_handoff(&mut self, machine: &mut Machine, handoff: EntryHandoff) -> Result<()>;
    pub fn start_game(&mut self, machine: &mut Machine) -> Result<()>;          // machine.enter("prologue")
    pub fn note_game_stop(&mut self, message: String) -> Result<()>;            // Game → Blocked，绘制诊断
    pub fn scene(&self) -> &Scene;
}
// vm.rs —— 交接 seam（0x37 入口体）
impl Machine {
    pub fn take_entry_handoff(&mut self) -> Option<EntryHandoff>;
    pub fn suspended(&self) -> bool;
    pub fn advance_past_handoff(&mut self) -> Result<()>;   // opening 跳过：清挂起、pc = handoff.pc + 1
}
// title_scene.rs —— 标题菜单
pub const MENU: [MenuItem; 6];
pub struct MenuItem { pub asset: &'static str, pub caption: &'static str, pub action: MenuAction, pub status: ItemStatus }
pub enum MenuAction { Start, Load, Config, Museum, Opening, Quit }
impl TitleMenu { pub fn tick(&mut self, client: ClientId, input: InputFrame, host: &mut dyn HostServices) -> Result<TitleEvent>; }
```

**菜单模型与数据来源**（以可读资产/名字能支撑者为限，✅ 本门只读实测）：

| # | 资产条目（`Graphics.bsa`） | 文案（适配器定义） | 行为 | 状态 |
|---|---|---|---|---|
| 1 | `system/title/title_menu_start.bsg` | 开始 | `start_game` → Game 场景（`prologue`） | 实现 |
| 2 | `system/title/title_menu_load.bsg` | 读取 | 可见具名诊断（`SATD-bishop-save`：`OutputData`/`InputData` 无契约、无存储面） | 禁用（不可达） |
| 3 | `system/title/title_menu_config.bsg` | 设置 | 具名诊断（引擎配置 UI 不可读；`system_config_ex.layout` 是配置/博物馆布局文本，非标题） | 禁用 |
| 4 | `system/title/title_menu_museum.bsg` | 博物馆 | 具名诊断（博物馆引擎未解码；`bgv_layout`/`museum_buex_layout` 仅布局文本） | 禁用 |
| 5 | `system/title/title_menu_opening.bsg` | 开场 | 具名诊断（`data/movie/op.mpg` 存在 ✅，影片播放映射未立；⊘ 以 0x37 跳过规则冒充观影） | 禁用 |
| 6 | `system/title/title_menu_quit.bsg` | 退出 | 具名诊断（窗口/会话关闭归宿主；`VmAdapter::request_close` 是宿主→VM 方向） | 禁用 |

- **项集证据**：六件 `title_menu_*.bsg` 均在 `Graphics.bsa` 索引中（10,894–14,923 B，`BSS-Graphics` 头 ✅）；顺序按归档索引出现序（可复算）。`define.bsa` 37 条目全为 layout/anim/eyecatch 文本、**无图像** ✅——标题背景不以 define.bsa 为源（修正任务前提）。`bsxx.dat` 文本池 37,086 串对「开始/读取/设置/退出/开场/标题/博物馆/开始游戏」精确匹配 0 ✅——菜单文案不以脚本文本冒充，属适配器字符串表（09 覆盖层 seam）。
- **绘制**：背景 `system/title/title_base.bsg`（1,597,080 B）经 `decode_bsg`(+`composition_parts`) → `HostServices::publish_image_resource` → 共享 `Visual::Sprite`（画布 `CANVAS`）；菜单六项 = 共享 `Visual::Text`（`TextRun` + `SIMPLE_TEXT_LAYOUT`，字体交宿主解析）；选中态 = 高亮色 + 前置游标字符（两态可见差值）。`title_hit.bsg` 命中面语义未证 ⚠️，指针不消费；按钮图不绘制——09 域翻译面判据是三处**可达文本面（不是位图）**，菜单文案必须走文本面，按钮图仅作项集证据（SATD 注记）。
- **输入**：共享 `buttons::{UP,DOWN,ENTER,ESCAPE}`：方向循环移动光标、确认激活、取消复位光标并清除诊断行。boot.lua 仅存 `KEY_A=0x41`/`KEY_B=0x42`/`KEY_WU=0x3c`/`KEY_WD=0x3e`（原文 ✅），原生键位表其余不可读 ⇒ 映射为适配器定义（`SATD-bishop-title-scene`）。
- **场景状态机**：Boot →（title 交接）Title →（确认开始）Game →（VM 错误）Blocked{message}（诊断文本经共享 text 绘制 + `diagnostics` 字段；会话存活，⊘ 杀会话亦 ⊘ 静默）。Title 场景吃输入、机器挂起不步进；Game 场景全输入交给 `machine.step`。
- **失败可见**：资产/条目缺失 = 装饰性诊断（文字菜单继续，README 引擎行为基准「缺失/不可解码的装饰性资源记一次诊断」）；BSG 解码失败同；禁用项选择 = 可见具名诊断（含 SATD 键），场景不变；未知场景/未知项 = 具名错误；⊘ 静默空面板、⊘ 返回 nil。

### 02.10.8.3 验收映射（README 2026-12-08「验收与证据」新口径）

`skills/pc2android/README.md` 2026-12-08 三面 + 游玩深度替代旧 15 项（ORCHESTRATION S14/E12）。本门支撑面：

| 面 | 支撑 | 证据/依赖 |
|---|---|---|
| 控制面 | ✅ 标题菜单内：方向（光标移动/高亮）、确认（开始→场景切换；禁用项→可见具名诊断）、取消（光标复位+诊断清除）；键面 = 共享 `InputFrame` | 行为锚（crate 公面）；设备轮截图归 05/交付流程（C8） |
| 菜单面 | ◐ 载体 = 重写标题菜单；完成一项 = 「开始」。存/读具名不可达（`SATD-bishop-save`）；设置/博物馆/开场/退出具名不可达（引擎侧 UI/影片未入最小）；游戏内菜单（快存/快读/回溯/自动/跳过/设置/回标题/选项/翻页）在最小重写中不存在——逐项「不可达+原因」记 `menu.md`/`delivery-steps.tsv` | 行为锚 + 验收记录 |
| 翻译面 | ⛔ 不单独支撑：标题/菜单文案 = 适配器字符串表（中文直书）；正式三处抽样待 09 域覆盖层（workbook→override→运行时挂载）到位后复验；场景内文本呈现依赖执行层（`0x1D` 消息显示未达）；缺字属共享字体面 | 09 域产出 |
| 游玩深度 | ◐ 标题→游戏场景切换实现（标题视觉撤除、`prologue`→`main` 执行）；「跨一个场景」正向证据被 `main` `0x1B`@0x121c 阻断（`L00_001` 于 `0x2C`、`opening` 于 `0x10cf` 同样具名停止）——登记下一执行层叶，⊘ 冒充 | 场景切换锚 + 具名停点 |

**依赖 09 域的产出**：①共享覆盖契约（workbook→override→运行时挂载）与覆盖层 seam；②Bishop 抽取/回写面（文本池 37,086 串 UTF-16LE 偏移表已解，§02.10.6；标题/菜单字符串表经同一 seam 纳入覆盖）；③字体覆盖与缺字诊断（三处抽样的中文渲染完整判据）；④三处抽样点定位与证据格式（与 README 翻译面一致）。

### 02.10.8.4 风险与 02.10c 重冻结

- **还原边界**：项集来自可读资产名 ✅，但布局/顺序/文案/交互/行为均移植定义；文档三处写死 `not a restoration`；评审按「重写」口径核，⊘ 以原版截图对比判还原度。
- **猜测 UI**（owner 已知风险，W5-D28J 选项 (b) 明示）：若后续取得 PlayDRM 授权运行/原厂追踪（选项②），重写场景让位原体（§02.10.4 优先级不变）；`SATD-bishop-entry-rewrite`/`SATD-bishop-title-scene` 记全部定义项。
- **02.10f 收窄**：入口体 4 站改交接、非入口 22 站保持具名停止；02.10f 负锚 `bishop_bsx_scene_command_stops_by_name` 改钉非入口站（锚名不变）；两处历史证据测试（`bishop_bsx_boot_reaches_title`、`bishop_bsx_title_reaches_the_single_byte_stop`）断言从「0x37 拒绝」重冻结为「0x37 交接」，证据串 `title:0xf47:0x37` 不变——显式记录，⊘ 悄悄改绿（✗R29 不改锚名）。
- **游玩深度未达**：`main` 0x1B / `L00_001` 0x2C 具名停点；⊘ 以标题→游戏切换冒充「跨一个场景」；D11 保持红、05.12 不勾。
- **资产成本/字体**：`title_base` 1.6 MB 解码一次（共享图片资源；首帧成本与显存按共享预算）；字体缺字、文案覆盖属 09/字体面。
- **与 02.10c 的关系（勘误，不改写历史）**：§02.10.3 的 title/enter/first_line（3/15）以还原语义度量，本门起由三面口径取代；02.10c 叶维持未勾、行文不改；其正锚 `bishop_rewritten_units_reach_title_frame` 按其 fixture 语义继续有效（不代表零售标题帧）；05.12 与 `tests/test_delivery_path.py` 15 项旧口径由 05 域 Ω 回填（S14），本域不代改。

### 02.10.8.5 叶与写面

- **02.10g**：`entry.rs` + `vm.rs` 交接 seam + `adapter.rs` 路由；重冻结两处证据测试；`SATD-bishop-entry-rewrite`；测试 `bishop_entry_bodies_hand_off_by_label`/`bishop_map_main_entry_is_open`。
- **02.10h**：`title_scene.rs` 六项菜单/绘制/输入 + Game 场景（`prologue`→`main` 停点诊断）+ 三处 `not a restoration` 声明；`SATD-bishop-title-scene`；测试 `bishop_title_menu_maps_readable_items_to_scenes`/`bishop_title_start_enters_game_scene`/`bishop_title_menu_unreachable_item_is_named`。

### 复跑（只读；游戏目录零写入）

```
python3 - <<'PY'
# 标题资产名、入口体指令序列、文本池文案精确匹配
import struct, os
root = os.path.expanduser('~/Downloads/黑教室/解压/黒の教室/data')
def entries(p):
    d = open(p,'rb').read(); cnt = struct.unpack_from('<h', d, 10)[0]; io = struct.unpack_from('<I', d, 12)[0]; base = io + cnt*12
    dirs=[]; out=[]
    for i in range(cnt):
        noff = struct.unpack_from('<i', d, io+i*12)[0]; off = struct.unpack_from('<I', d, io+i*12+4)[0]; size = struct.unpack_from('<I', d, io+i*12+8)[0]
        q = base+noff; e = d.index(b'\x00', q); name = d[q:e].decode('cp932','replace')
        if name.startswith('>'): dirs.append(name[1:])
        elif name.startswith('<'): dirs and dirs.pop()
        else: out.append(('/'.join(dirs+[name]), off, size))
    return out
print('define.bsa images:', [n for n,_,_ in entries(os.path.join(root,'define.bsa')) if n.lower().endswith(('.bsg','.gsa'))])
print('Graphics title:', [n for n,_,_ in entries(os.path.join(root,'Graphics.bsa')) if '/title/' in n])
d = open(os.path.join(root,'bsxx.dat'),'rb').read(); B=0x100
u = lambda p: struct.unpack_from('<I', d, p)[0]
step = {op:1 for op in (0,1,2,0x0A,0x0B,0x1E,0x1F,0x20,0x21,0x22,0x23,0x24,0x25,0x26,0x27,0x28,0x29,0x2A,0x2B,0x2C,0x2D,0x2E,0x2F,0x30,0x31,0x32,0x35,0x37,0x39,0x3F,0x40,0x41)}
step.update({op:5 for op in (3,4,5,6,7,8,9,0x34,0x36,0x38)})
step.update({op:12 for op in (0x1A,0x1B,0x1C,0x3D)})
step.update({op:18 for op in list(range(0x0C,0x1A))+[0x3A,0x3B,0x3C]}); step[0x33]=13
def ops(off, want):
    a=B+off; out=[]
    for _ in range(want):
        op=d[a]
        if op==0x1D: s=4*d[a+1]+(4*u(a+10) if d[a+1]>1 else 0)+6
        elif 0x1E<=op<=0x32 or 0x3F<=op<=0x41: s=1
        elif op==0x3E: s=5+4*u(a+1)
        else: s=step[op]
        out.append(f'0x{a:06x}:{op:02x}'); a+=s
    return out
for lid, name in ((5,'opening'),(17,'prologue'),(18,'main'),(6,'L00_001')):
    print(name, ops(u(0x169470+8*lid), 14))
nb=0x205AC0; base=0x229E40
def s(off):
    q=base+off; e=q
    while d[e:e+2]!=b'\x00\x00': e+=2
    return d[q:e].decode('utf-16le','replace')
texts=[s(u(nb+4*i)) for i in range(37086)]
print('text pool exact', {w: sum(t==w for t in texts) for w in ['开始','读取','设置','退出','开场','标题','博物馆','开始游戏']})
PY
```

## 02.10.9 Game 场景执行层重写（owner 裁定 2026-12-08）

**裁定与依据**：`main` 的首条 `0x1B`@0x111c（文件 0x121c）与 `morning`/`map`/`night`
选择所依赖的 18 字节算子族均无 handler 可读（§02.10.8 游玩深度未达）。owner 2026-12-08
裁定 **Bishop 迁移必须完成，必要时彻底逆向/重写——执行层重写已授权**。本门把「未读算子的
适配器定义语义」限定在 **Game 场景执行层**：boot/title/entry 的严格 VM 面不变（未读算子
仍具名拒绝），Game 场景内的未读算子按本节冻结的语义表执行，每个定义动作记一次诊断
（同一站点只记一次）。

**边界：重写不是还原。** `rewritten game-scene execution — not a restoration`。零售执行
语义（`0x1B` 的真实效果、五个比较算子的方向、命令表）在不可读引擎侧；本节给出的是适配器
定义语义，由测试钉住，⊘ 呈现为观察结果。crate README、`docs/native-api/bishop.md`、
`docs/validation/bishop.md` 三处写死同一句。

### 02.10.9.1 范围与开关

- 开关：`Machine::begin_game_execution()`（幂等）。`SceneManager::start_game`（开始 →
  `prologue`）与 `begin_declared_game_text`（Blocked 确认面的旧路径）调用之。开关前
  （Boot/Title/strict VM 测试）语义表不生效，全部未读算子维持具名拒绝。
- 范围仅 Game 场景推进所需算子；boot/title/opening 的既有冻结断言不改。
- 交接/场景状态机（§02.10.8）不变；本节只替换「Game 场景里未读算子如何处理」。

### 02.10.9.2 逐算子语义表（定义语义，v1——**已被 §02.10.9.6 真语义取代，保留为历史**）

语料邻接锁定比较面：全部 1,410 个 `0x05/0x06` 跳转的前驱恰为 `0x0C/0x0D/0x0E/0x10/0x11`
（5 个值）；其余 18 字节算子（`0x13–0x19`/`0x3A–0x3C`）之后是 `0x12` mov / 其他算子，
不喂跳转，是值类算子而非条件。方向（大小关系）不可读，下表是适配器定义：

| 算子 | 形态 | 定义语义 | 依据/备注 |
|---|---|---|---|
| `0x1B` | 12 字节一元，dest kind 3 | **计时变量推进**：目标脚本变量整数 +1；同一站点只记一次诊断 | `main` 头与 `map_begin` 尾的循环节均为 `0x1B #time`；本门裁定的计时变量语义 |
| `0x11` | 18 字节，dest 变量/源整数 | **等于**：置待决条件 `var == literal` | 与 `0x10` 在 `#day` vs 1 上成互补对（morning 先 `0x10` 后 `0x11`）；语料 1,127 站 |
| `0x10` | 同上 | **不等于** | 同上互补对；语料 105 站（104 站对 0） |
| `0x0C` | 同上 | **大于等于** | `#*.progres vs 11` 阈值型；`main` 的 `#time >= 6` 触发 night；语料 50 站 |
| `0x0D` | 同上 | **大于** | `main` 的 `#time > 7`（night 前置 7，返回后 `#time` 归 0，map 分支不进入）；语料 126 站 |
| `0x0E` | 同上 | **小于等于** | 仅 2 站，均 `#day <= 41`（末日检查） |
| `0x05`/`0x06` | 5 字节偏移 | **条件跳转**：`0x05` 条件真跳、`0x06` 条件假跳；消费并清空待决条件 | 外部工具名 `true/false jump`（0x05 无站点）；无待决条件即具名拒绝（⊘ 猜方向） |
| `0x1A`/`0x1C`/`0x3D` | 12 字节一元 | 仍具名拒绝 | 0x1A=`neg`、0x3D=`not` 仅外部命名；0x1C 无站 |
| 其余 18 字节算子（`0x13–0x19`/`0x3A–0x3C`） | 18 字节 | **记录型 no-op**：清空待决条件，记一次诊断；变量不写 | 结果模型不可读；不造算术 |
| 紧凑命令（`0x1F–0x32`/`0x37` 非入口站/`0x3F–0x41`） | 1 字节 + 前置实参写 | **记录型 no-op**：记一次诊断（含实测实参数），不推进任何资源 | 命令表不可读；`0x1E/0x27/0x35` 保持 §02.10.6 声明映射 |
| `0x00–0x02`/`0x07`/`0x0B`/`0x33`/`0x34`/`0x36`/`0x39`/`0x3E` | 各种 | 仍具名拒绝 | 控制字节/载荷/无站形态；负锚钉住 |

**未写变量**：变量在比较/推进时未写 → 具名拒绝（不把 unset 当 0；缺失与零值等价未经实证）。
**条件泄漏**：值类算子/命令/消息执行后清空待决条件；跳转无待决条件 → 具名拒绝。

### 02.10.9.6 真语义落定（2026-12-09，运行时内存取证）

owner 授权动态取证后，Wine（Rosetta）运行破解副本至标题，lldb 单次附着全量区段 dump
（807 段/159 MB）在进程内存中命中明文 `BSXScript 3.3`（@`0x57E0020`，code@`0x57E0120`，
128,338 指令/2010 标签——与本仓 census 一致）。真实现：`CScript::Fetch`@`0x44A090`、
opcode 表@`0x44AB14`、命令表@`0x40F4E0`/`0x40F570`、原生 API 名表@`0x5783D0`（26 项，
含 `LoadExScript`/`ScenarioLabelJump`）。证据：`~/.pc2android/analysis/bishop-unpack/02-10-report.md`
与 `bsx-runtime-opcodes.tsv`。

**真语义（取代 v1 表）：**

| 算子 | 真语义 | 与 v1 差异 |
|---|---|---|
| `0x1B` / `0x1C` | `++var[slot]` / `--var[slot]`（slot1=#time 实证） | 0x1B 一致；0x1C 由拒绝变 `--` |
| `0x0C` | `>` | **v1 写 ≥，错** |
| `0x0D` | `<` | **v1 写 >，错** |
| `0x0E` | `>=` | **v1 写 ≤，错** |
| `0x0F` | `<=` | v1 未列（留 no-op） |
| `0x10` / `0x11` | `!=` / `==` | 一致 |
| `0x05` / `0x06` | temp[0] 真跳 / 假跳 | 一致 |
| `0x13–0x19`/`0x3A–0x3C` | `or/and/add/sub/mul/div/mod/xor/shl/sar` | **v1 记录型 no-op，错** |
| `#day=-1` 哨兵 | 支持「未写 ≠ 0」 | v1 一致 |

实现与锚按本表重冻结；命令表仅到 opcode→handler/vtable 级（运行时无逐命令名表），
紧凑命令维持既有声明/具名约定。取证边界：产物仅在 `~/.pc2android/analysis/bishop-unpack/`。

### 02.10.9.3 真实语义优先规则

并行探针（`bishop-unpack-probe`）若给出 `0x1B` 真语义或比较方向：**同表换实现**——
`Machine` 的语义表是唯一替换点；替换后锚名与断言面不变（跨段弧/诊断/负锚只依赖「表存在且
被记录」，不依赖具体方向）。真语义条目在表中标注 `observed` 并删除对应定义声明；本节历史
行不改写（增补勘误行）。

### 02.10.9.4 验收映射（游玩面 = 跨一场景）

| 面 | 支撑 | 证据/依赖 |
|---|---|---|
| 游玩深度 | ✅ 标题→开始→`prologue`→`main`→`morning`→`L07_001`（7 行原文）→返回→下一剧情段 `L01_022` 首行；每站定义动作有诊断 | 门控锚 `bishop_retail_game_flow_crosses_a_scene`（只读零售副本）+ 合成锚 `bishop_game_execution_advances_the_main_loop`、`bishop_game_execution_defines_unread_operators` |
| 负锚 | ✅ 语义表外的算子仍具名拒绝（会话转 Blocked） | `bishop_game_execution_unknown_operator_fails_by_name`；既有 `bishop_bsx_unproven_operator_fails_by_name`（strict 面不变） |
| 最远停点 | ⚠️ 定义语义跑到 `pc 0x11c3: comparison 0x11 reads script variable 10 '#w', which holds True, not an integer` 具名停（值型拒绝：bool 不当整数）；`map` 分支经 `#time > 7` 不进入（地图面仍是 §02.10.8 的 `map_main` Open） | 门控输出原文（`retail_game_flow=lines:8 notes:72`；勘误 2026-12-09：§02.10.9.4 原预言 `#idea` 未写比较与实测不符，冻结语义表不变） |

**不改锚名**：`bishop_title_start_enters_game_scene`、`bishop_message_line_reaches_shared_text`、
`bishop_game_scene_first_line_reaches_shared_text` 的断言从「0x1B 具名停」重冻结为
「0x1B 定义推进 + 其后未知算子具名停」；锚名与证据串不变，显式记录（✗R29）。

### 02.10.9.5 风险与写面

- **定义语义不是还原**：比较方向/`0x1B` 效果/命令表均在不可读侧；三处 `not a restoration`
  声明为交付门槛；评审按重写口径核。
- **未写变量停点**：`#idea` 等变量由未执行的夜段写入；不定义 unset=0（缺失/零值等价无实证）。
- **写面**：`crates/crysirror-bishop/`（`vm.rs` 语义表+开关、`entry.rs` 开关调用、
  `adapter.rs` 诊断、`SATD.md` 新键 `SATD-bishop-game-execution`、README 声明）、
  `docs/native-api/bishop.md`、`docs/validation/bishop.md`、测试；共享 crate 零改动。

## 02.10.10 存档面重写（owner 裁定 2026-12-09）

**裁定与依据**：`SATD-bishop-save` 记录 `OutputData`/`InputData` 无原生契约、会话无存储面，
§02.10.8 的标题「读取」因此是具名禁用项。02.10.9 的执行层跨段实证
（`bishop_retail_game_flow_crosses_a_scene`，`retail_game_flow=lines:8 notes:72`）之后，owner
2026-12-09 裁定 **Bishop 迁移必须完成，存档不再以「不可达」豁免**；存档面按执行层重写的同一
原则落地：**适配器定义会话存档**。本节三处文档（crate README、`docs/native-api/bishop.md`、
`docs/validation/bishop.md`）写死同一句 `rewritten save — not a restoration`。原生容器
（`save/common.dat`、`save/no000`…`no026`）的字段布局仍不在可读数据中
（`SATD-bishop-save-body`），本节不声称还原它，也不改动 `save.rs` 既有原生信封的读取/回写
策略。

### 02.10.10.1 范围与存储

- **会话状态（快照 schema v1）**：VM 脚本变量表（样本 168 项，按当前程序的实际项数校验）＋
  实参寄存器 1–4、引擎寄存器、返回栈、待决条件、Game 执行开关、已开始文本标志、当前显示行
  （index/variant/说话人/文本/pc）与等待标志 ＋ 当前 `pc` 与当前标签（id＋名）＋ 标题选择
  （标题菜单光标）。字段与 `Machine::session_state`/`restore_session_state` 一一对应。
- **存储**：应用私有存储 = 宿主 `state_dir` 的 `Mount::Save` 根；适配器目录
  `bishop/rewrite/no000`…`no026`。原生 `save/no###` 不写、不改、不覆盖；游戏目录只读。
- **写入**：共享 `ClientStorage::write_atomic`（临时文件＋fsync＋rename 的事务提交，见
  `crysirror-runtime` 实现），失败不改旧档；不新增私有文件写路径。
- **可保存场景**：仅 Game（含定义语义执行中的停点）。Boot/Title/Blocked 的保存具名拒绝
  （标题选择随快照携带，标题场景本身不含游戏进度）；标题「读取」只列/载入 Game 快照。

### 02.10.10.2 格式（适配器定义，版本化，fail-closed）

```
magic 8 B "BSXSAVE1" | schema u32 LE (=1) | payload_len u32 LE | checksum u32 LE | payload
```

- `payload` 为 `serde_json` 的 `SessionSnapshot`（`deny_unknown_fields`）；`checksum` 为
  payload 的 FNV-1a 32。
- **fail-closed**：magic 不符、schema 不等于 1、长度不符、校验和不符、payload 非本快照、
  变量项数与当前程序不符、`pc`/返回地址不是指令边界、标签 id 与名不符、字段集合越界——
  一律具名拒绝（含 `Bishop rewritten save` 与 `SATD-bishop-save`），且**先校验后落状态**，
  失败不改会话。损坏档不静默跳过（列出首槽后载入时可见失败）；无档具名诊断，不静默。
- `SNAPSHOT_SCHEMA`（=1，原为预留标识）自本节起即该格式的 schema；`VmAdapter::snapshot`/
  `restore` 的拒绝不变（共享 Lua 无状态序列化，`SATD-bishop-snapshot`）——**存档面不是 VM
  快照**。

### 02.10.10.3 菜单与脚本面接入

- **标题「读取」**：`MENU[1].status = Implemented`。确认后有档则列出首槽（诊断行给出槽位，
  再次确认载入、取消返回）；无档则可见具名诊断。载入 = 变量表/pc/标签/显示行恢复到快照点，
  场景切 Game 并撤除标题层；失败（损坏/无档）留在 Title 并绘制具名诊断，会话存活。
- **脚本面**：`boot.lua` 的 `StoreCommonData`/`RestoreCommonData` 经 `OutputData`/`InputData`
  绑定映射到同一存储：首参 = 槽位（整数或十进制串，0–26；helper 的 `_out`/`_in` 由适配器
  定义为槽位），次参须为脚本数据表（内容不解释、不落盘）。调用经共享 Lua 执行
  `boot.lua` 自己的 helper；绑定只记录请求，适配器在机器 tick 边界消费并做写/读与场景应用。
  启动脚本顶层直接调用（会话未 boot）或槽位/参数形态不符 → 具名拒绝。⊘ 以原生流格式冒充、
  ⊘ 静默忽略。
- **不新增游戏内菜单**：最小面 = 标题「读取」＋脚本面映射（owner 最小口径）。

### 02.10.10.4 真格式优先规则

若将来取得原生存档语义（授权运行，或 PlayDRM 解包恢复字段布局），**原生容器优先**：
`SATD-bishop-save-body` 的关闭路径改为实现原生字段读写，标题「读取」改列原生槽，本节
`BSXSAVE1` 让位（保留只读迁移或退役）。本节历史不改写，只增勘误行。

### 02.10.10.5 验收与写面

| 锚 | 内容 |
|---|---|
| `bishop_rewritten_save_round_trip_restores_variables_and_position` | 保存 → 新 `Machine`/新 `BishopVm` → 载入 → 变量表、pc、标签、场景一致 |
| `bishop_title_load_item_lists_and_loads_the_first_slot` | 标题「读取」可达：列首槽 → 确认 → Game＋恢复＋标题层撤除 |
| `bishop_rewritten_save_absent_is_named` | 无档：具名诊断/错误，场景与状态不变 |
| `bishop_rewritten_save_corrupt_is_refused_by_name` | 截断/坏 magic/坏校验/坏 schema/变量数不符：具名拒绝，状态不变 |
| `bishop_rewritten_save_script_binding_maps_to_store` | helper→`OutputData`/`InputData`→存储；启动顶层调用具名拒绝 |

- 验证命令：`BISHOP_CENSUS_GAME=~/Downloads/黑教室/解压/黒の教室 cargo test -p crysirror-bishop --release`
  （整 crate 绿；新测 10×）。
- 写面：`crates/crysirror-bishop/`（`save.rs` 格式与存储、`vm.rs` 会话快照与脚本绑定、
  `entry.rs` 场景恢复、`title_scene.rs` 读取项、`adapter.rs` 存/读入口与诊断、`SATD.md` 键
  修订）、`docs/native-api/bishop.md`、`docs/validation/bishop.md`、crate README；共享 crate
  零改动；主仓只加本节。

## 三锚（冻结）

- Ω 口径（2026-12-05，r2 处置）：过滤/文件目标运行一律核对 `test result: ok. N passed`（N≥1）；空转绿不算；文档型叶以具名断言命令为锚；流程性 MUST 为显式不可测裁决。
- α⁺（正锚）：`bishop_boot_lua_runs_on_shared_lua_vm`、`bishop_bsa_entry_identity_is_path_scoped`、`bishop_bsa_reopen_is_consistent`、`bishop_bsa_v3_index_reads_tail_entry`、`bishop_bsg_decode_is_deterministic`、`bishop_bsg_decodes_all_color_and_compression_modes`、`bishop_bss_composition_splits_into_layer_spans`、`bishop_dialect_comes_from_profile_constant`、`bishop_factory_create_is_repeatable`、`bishop_factory_registers_bishop_engine`、`bishop_gsa_decodes_bgr24_and_bgra32`、`bishop_machine_reboot_reaches_same_boot_state`、`bishop_native_call_dispatches_listed_api`、`bishop_native_inventory_has_unique_ids`、`bishop_open_api_is_registered_in_satd`、`bishop_platform_matrix_uses_four_states`、`bishop_readme_records_adopt_mode_and_profile`、`bishop_opcode_map_covers_basics`、`bishop_arithmetic_flags_follow_x86`、`bishop_call_and_misc_forms_are_frozen`、`bishop_record_decode_is_stable`、`bishop_slot_resolution_is_stable`、`bishop_dispatch_table_is_stable`、`bishop_opcode_catalog_grades_all_dispatch_ranges`、`bishop_native_subset_maps_to_shared_capabilities`、`bishop_rewritten_units_reach_title_frame`、`bishop_bsx_program_maps_labels_to_marker_entries`、`bishop_bsx_boot_path_reaches_title_entries`、`bishop_bsx_scene_command_operands_are_measured`、`bishop_entry_bodies_hand_off_by_label`、`bishop_title_menu_maps_readable_items_to_scenes`、`bishop_title_start_enters_game_scene` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- α⁻（负锚）：`bishop_bsa_index_read_is_bounded`、`bishop_bsa_rejects_truncated_index`、`bishop_budget_exhaustion_yields`、`bishop_invalid_config_is_rejected`、`bishop_inventory_has_no_partial_rows`、`bishop_unknown_archive_profile_rejected`、`bishop_unknown_bsg_mode_fails_visibly`、`bishop_unlisted_native_call_fails_with_name`、`bishop_unsupported_bsx_profile_fails`、`bishop_unknown_opcode_is_refused`、`bishop_flag_mask_selects_updates`、`bishop_undispatched_opcode_is_refused`、`bishop_opcode_undecoded_effect_fails_by_name`、`bishop_native_subset_gap_fails_by_name`、`bishop_rewritten_units_unknown_entry_fails_by_name`、`bishop_bsx_unlisted_opcode_fails_by_name`、`bishop_bsx_unproven_operator_fails_by_name`、`bishop_bsx_scene_command_stops_by_name`、`bishop_map_main_entry_is_open`、`bishop_title_menu_unreachable_item_is_named` —— 验证：各叶行命令（逐名核对 `test NAME ... ok`）
- αᶜ（消费者锚）：`vm.rs`/`bootstrap.rs` 经 FormatRegistry/DecoderRegistry/crysirror_lua::Lua 消费 BsaArchive、decode_bsg、Machine；本域 PR 自含宿主注册（`crysirror-launch/src/core.rs` 调 `crysirror_bishop::adapter::register`）；共享 crate 零改动 —— 验证：cd /tmp/crysirror-bishop && grep -n "FormatRegistry\|DecoderRegistry\|crysirror_lua::" crates/crysirror-bishop/src/vm.rs crates/crysirror-bishop/src/bootstrap.rs && grep -n "crysirror_bishop::adapter::register" crates/crysirror-launch/src/core.rs && git -C /tmp/crysirror-bishop rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-bishop diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)"
