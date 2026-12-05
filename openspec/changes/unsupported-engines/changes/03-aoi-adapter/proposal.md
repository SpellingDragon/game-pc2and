# Proposal: 03-aoi-adapter（CrySirror 新增 `crysirror-aoi` adopt 适配器：Aoi/AGS 引擎归档、图片音频与事件脚本 VM）

## 边界与依赖

- 依赖：D2 冻结的接口常数（crate 名 `crysirror-aoi`、engine id `aoi`）；CrySirror 仓既有共享能力，只消费、零改动——`crysirror-formats-arc` 已实现的四个格式 id `aoi/vfs`、`aoi/iph`、`aoi/agf`、`aoi/aog`；`crysirror-core::vm::VmAdapter` 与 `VmYield`；`crysirror-runtime::AdapterRegistry`/`VmFactory`；`crysirror-core::service::HostServices` 能力面。实现依赖：无（归档与音频有 GARbro 格式参考，脚本层无前人）。
- 被依赖方：05-integration（消费 crate 名与 `crysirror_aoi::adapter::register`；fork `main` 集成与两份上游 PR 的时序由 05.2/05.3 承担）。
- 接口面：`crysirror_aoi::{census::census, archive::{mount_archives, BoxArchive}, media::{load_image, open_audio}, vm::Machine, syscalls, adapter::register}`。与一级 D2 初稿的偏差已由 Ω 裁决并入 D2（2026-12-05）：(a) `archive::VfsArchive`、`image::decode_agf`、`audio::AogDecoder` 不新建——共享层 `crysirror-formats-arc` 已有 `aoi/{vfs,iph,agf,aog}`，重建即第二真相；(b) 宿主注册自含于本域 PR：`crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/aoi.rs}`（对齐上游先例 `883f732e`），`crates/crysirror-mobile/src/lib.rs` 内无注册行；(c) 根 `Cargo.toml` 的 `[workspace] members` 与 `[workspace.dependencies]` 各一行属本域 T（PR 级共享面，与另一域（`crysirror-bishop`）的相邻行冲突由 Ω 顺序 rebase 消解）；`docs/NATIVE_ADAPTERS.md` 的 Aoi 段、`docs/native-api/README.md` 索引行、`docs/validation/aoi.md`（行为证据的规范位置；README 只留契约与模式声明）同属本域；`Cargo.lock` 随构建闭包变更。
- 禁止事项：不改另一域（`crysirror-bishop`）的 crate 与注册行；不改共享 crate（`crysirror-{core,runtime,text}`，以及 `crysirror-formats-arc`、`crysirror-resource`、`crysirror-image`、`crysirror-audio`、`crysirror-video`）的 API 与实现，确需扩展先提 ADR 0105 交 Ω 裁决；不执行原始 `Dragon.exe`/`*.dll`（静态检查为默认）；不分发任何游戏数据、DLL、字体（fixture 一律手工合成字节）；不把 adopt 契约缩小到样本游戏触达的子集（✗R29）；不回退 Integrated 模式；不做翻译（翻译待两适配器合入后另立变更）；不改 game-pc2and 仓。

## 现状事实（2026-12-05 实测 ⊢，只读静态检查；✅ 实测确认 / ⚠️ 提及未确认 / ❓ 推断）

- 游戏根 `~/Downloads/巢作龙/解压/` ✅：`Dragon.exe`（323,584 B，PE32 x86，节 `.text/.rdata/.data/.rsrc`，导入 `Ags.dll`/`AoiLib.dll`/`adm41.dll`）、`Dragon.OLD`（323,584 B）、`AGS.dll`（200,704 B）、`AoiLib.dll`、`AoiOgg.dll`、`adm41.dll`、`ipf33.dll`、`ovd10.dll`、`sdw40.dll`。
- ✅ 归档实为 **19 个 `*.vfs`**（任务书记 10 个；531,528,773 B 是 19 个之总和）：ani(300 条目)/box(40)/chip(514)/etc(206)/ev(250)/link(438)/map(444)/obj(25)/se(186)/st(358)/voiceA–G(各 1000)/voiceH(815)/wav(23)，共 **10,599 条目**。19/19 头为 `VF` + 版本 `0x0101` + 条目步长 32 字节，文件表明文 SJIS。
- ✅ 条目类型直方图：`.iph` 2,071、`.aog` 7,815、`.ogg` 23、`.wav` 186、`.box` 40、`.obj` 25、`.ln` 219、`.pt` 219、无扩展名空条目 1。
- ✅ `.box`：头 `AOIBOX8\0`（40/40 为 `OX8\0` 版本）+ count u32 + 8 字节零；索引自 0x10 起，条目 24 字节（名 16 B + off u32 + size u32）。内含 **352 个 `.txt`**，共 1,191,614 B。条目体为 XOR 单字节密文，密钥 `0x5F`——解密后 352/352 首部为 `AOIEV8`（密钥由首部六字节反推，六字节同钥自证）。
- ✅ `.iph` 为 RIFF 容器（`RIFF` + size + `IPH\0` + `fmt `），2,071/2,071 于偏移 0x38 为 `bmp `。`.aog` 为 `AoiOgg\0\0` + 44 字节头 + `OggS`（voiceA 1000/1000），首包为 Vorbis identification header。`.wav` 为标准 PCM RIFF，`.ogg` 为标准 Vorbis。
- ✅ `.obj` 为 u32 数据表（首字节 `ff ff ff ff f6 ff ff ff`），非文本；`.ln`/`.pt` 为 ≤75 B 二进制小表。`dragon.sav` 为**目录**（`dragon.dat` 233 B、`dragon.red` 1,548 B）。`staff.dat`（36,082,058 B）与 `dragon.avi`/`dragon2.avi`/`dragon3.avi` 为 AVI，视频 fourcc `iv50`（Indeo 5）。
- ✅ `Dragon.exe` 字符串：`AOIBOX8`、`AOIEV8`、`AgsDebugWindowPrintf`、`AoiMessageBox`、`AoiGameSystemEx`、`AgsEx.ini`。`AGS.dll` 导出：`GetVersion`、`_AoiDXVersionGet@0`、`_AoiOsVersionGet@8`。
- ✅ 共享层现状（CrySirror @ `1e3e0699`）：`crates/crysirror-formats-arc/src/legacy/e.rs` 已有 `aoi/vfs`（probe `VF`，版本 0x100/0x101/0x200，条目步长 ≥27，v1 名为 19 字节 SJIS——本游戏 32 字节步长落其内，后 5 字节 `unpacked u32 + packed u8` 被忽略，本游戏实测 packed 标志为 0）；`src/images_c.rs` 已有 `aoi/agf`（`AGF\0`）与 `aoi/iph`（probe 要求偏移 8 为 `IPH\0` 且 0x38 为 `bmp `——与本游戏 2,071/2,071 一致，解码为 16 位 Bgr555 或行 RLE）；`src/files.rs` 已有 `aoi/aog`（`AoiOgg` 头去 44 字节 → ogg）。**无 `aoi/box`。**
- ✅ 前人（GARbro `morkt/GARbro`，MIT，一手源已读）：`ArcFormats/Aoi/ArcVFS.cs` Tag `VFS/AOI`，v1 条目布局（名 0x13、off +0x13、size +0x17、unpacked +0x1B、packed +0x1F）与实测及共享实现三方一致；`ArcBOX.cs` Tag `BOX`，版本密钥表仅 {4,5,6,7,10,12}，**无版本 8**，其 v6+ 索引布局（自 0x10 起，24 字节条目）与实测一致。VNTranslationTools `Scripts/` 无 Aoi。
- ⚠️ 剧本台词位置未确认：352 个解密脚本内 SJIS 双字节串为 0，ASCII 串全为 `.iph` 资源名引用（`ev906a0.iph`、`ta05a03.iph`…）；`Dragon.exe` 无 UTF-16 假名；`AGS.dll`(50)/`AoiOgg.dll`(27)/`AoiLib.dll`(9) 含 UTF-16 平假名串（系统消息）。本域不做翻译，此项只作消息 syscall 清单的输入，由 03.1 清点。
- ❓ 操作码总量未知：`AOIEV8` 载荷呈 `AOIEV8\0\0` + u32 + u32(0x10) + 指令流，指令单元见 `0a XX XX 00 …`、`26/27 80 XX 00` 等定长形态；分母由 03.1 清点。
- ✅ 共享视频能力无 Indeo 5 解码器（`crysirror-codec-{amv,emote,mpeg,omv,theora,wmv}`）。
- ✅ 适配器注册链：`crates/crysirror-launch/src/core.rs` 逐适配器 `register(&mut registry)`（willplus 在第 54 行）+ `crates/crysirror-launch/Cargo.toml` 依赖行 + 根 `Cargo.toml` `members` 与 `[workspace.dependencies]`。`VmAdapter` 定义于 `crates/crysirror-core/src/vm.rs`，`VmFactory`/`AdapterRegistry` 于 `crates/crysirror-runtime/src/runtime.rs`。native-api 表生成器为 `tools/native_api_inventory.py`。真实数据门控惯例：环境变量未设即报错（`crysirror-exhibit` 的 `corpus_census.rs`），清点工具以 `examples/*_census.rs` 形态存在（`crysirror-willplus/examples/ws2_census.rs`）。

## 目标

1. 清点分母（S1/S2）：03.1 产出可复跑的只读清点报告——归档条目类型、脚本格式、操作码分母（未知则显式写「未知」）、消息文本来源。
2. 归档可达（S3/S4）：19 个 `*.vfs` 与 40 个 BOX 可挂载读取；VFS 复用共享实现、零重复；BOX8 索引与 XOR 变换为新增。
3. 图片音频可达（S4）：IPH/AGF/AOG/WAV/OGG 经共享解码进入共享图像与音频能力，适配器内无私有解码算法。
4. 事件脚本 VM 与 syscall 全量清单（S4）：每个支持的 profile 内，操作码与 syscall 各具完整原生契约后方可进入正常分派；未知操作码携 PC 可见失败。
5. 能力提取（S4）：通用图像、文本、合成、音频机制只经共享 API；适配器仅留原生语义、资源、等待与存档策略。
6. 文档与出处（S4/S6）：crate README 记录 adopt 模式与 ABI profile；`docs/native-api/aoi.md` 把编译验证与行为验证分开陈述；SOURCE_NOTES 记出处与证据；变更可作独立 PR 上游。

## 非目标

- 翻译与文本回写（一级 Non-Goals：仅 01 域做翻译）。
- Indeo 5（`iv50`）视频帧解码：登记为共享能力缺口，本域只实现视频 syscall 的控制流契约并使其显式失败。
- Integrated 模式；既有适配器语义；他域文件。
