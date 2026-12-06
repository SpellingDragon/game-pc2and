# bishop-adapter Specification

## ADDED Requirements

### Requirement: BSA 归档读取 [C1]

`BsaArchive` MUST 以共享 `ArchiveFormat`/`Archive` 契约提供只读随机访问；索引 MUST 以有界读取（头、索引项、名区）获取，MUST NOT 整文件读入；条目身份 MUST 按路径分配；头、索引或名区任一段校验失败时 MUST 整体失败，MUST NOT 产出部分条目。 锚：`bishop_bsa_index_read_is_bounded`、`bishop_bsa_entry_identity_is_path_scoped`（tests/archive.rs）。

#### Scenario: 文件尾索引

- Given 一个 `BSArc` version 3 归档，索引项为 12 字节形制且位于文件尾
- When 经 `BsaFormat::read_index` 读取
- Then 返回的条目路径与位移逐项等于写入值，读取总字节数不超过头、索引项与名区之和

#### Scenario: 多名共指同一位移

- Given 索引中三个条目名指向同一位移与长度
- When 打开归档并逐名读取
- Then 三个路径各得独立条目 id，读出的字节相同

#### Scenario: 索引截断

- Given 名区在声明长度内截断，或索引位移超出文件长度
- When 打开归档
- Then 返回具名错误，条目表为空

### Requirement: BSG 与 GSA 图片解码 [C2]

`decode_bsg` MUST 覆盖色模 0/1/2 与压缩 0/1/2 的全部九种组合并返回左上原点的共享 `ImageSurface`；`decode_gsa` MUST 覆盖 BGR24 与 BGRA32 两型；`BSS-Composition` MUST 可拆分为逐层可解码的区间；解码器 MUST 经共享 `DecoderRegistry` 注册且 MUST 可脱离 VM 调用；未知色模、未知压缩或越界数据 MUST 具名失败，MUST NOT 返回空图。 锚：`bishop_gsa_decodes_bgr24_and_bgra32`、`bishop_bss_composition_splits_into_layer_spans`（tests/image.rs）。

#### Scenario: 九种色模与压缩组合

- Given 测试内构造的九个合法 BSG（各覆盖一种色模与压缩组合）
- When 逐个 `decode_bsg`
- Then 每个返回宽高与像素等于构造值，输出行序为左上原点

#### Scenario: 未知模式

- Given 色模字节为 3 或压缩字节为 3 的 BSG
- When `decode_bsg`
- Then 返回含「unsupported BSG」与具体数值的错误

#### Scenario: 重复注册

- Given 已调用一次 `register_decoders` 的 `DecoderRegistry`
- When 再次调用 `register_decoders`
- Then 返回共享注册表的「duplicate image decoder」错误，不被吞没

### Requirement: 脚本容器与共享 Lua VM [C3]

`open_script_pack` MUST 只接受 `BSXScript 3.3` 头，其他版本 MUST 具名拒绝；脚本 MUST 运行于共享 `crysirror_lua`，方言 MUST 取自 profile 常数；适配器 MUST NOT 带入第二套 Lua 解释器；`Machine::step` MUST 受指令预算约束，预算耗尽 MUST 返回让出而非无限执行。 锚：`bishop_dialect_comes_from_profile_constant`、`bishop_budget_exhaustion_yields`、`bishop_unsupported_bsx_profile_fails`（tests/vm.rs）。

#### Scenario: boot.lua 启动

- Given 测试内构造的归档（含调用 `LoadExScript` 的 `boot.lua` 源码）与空的脚本包
- When 构造 `Machine` 并执行首步
- Then `LoadExScript` 以参数名到达原生绑定层，脚本在共享解释器上运行

#### Scenario: 非 3.3 容器

- Given 头为 `BSXScript 3.2\0` 的字节流
- When `open_script_pack`
- Then 返回「unsupported BSXScript profile 3.2」

#### Scenario: 预算耗尽

- Given 一段无限循环脚本
- When 以有限预算 `step`
- Then 在预算内返回让出，不阻塞调用方

### Requirement: 原生 syscall 全量清单 [C4]

`API` MUST 列出所支持 profile 的全部原生 Lua API（全局函数、类方法、常量），含样本游戏未触达者；分母 MUST 来自完整的原生注册表证据，证据不可得时 MUST 逐项标明「推断」并在 `docs/native-api/bishop.md` 写明「分母未知」；每个 API MUST 在其完整原生契约（参数形态、返回、等待、失败分支）实现之后方可接入正常派发；未实现者 MUST 标 `Open`、具名失败并登记于 `SATD.md`，MUST NOT 以 `Partial` 状态进入派发。 锚：`bishop_inventory_has_no_partial_rows`（tests/system.rs）与 02.1 文档断言 `grep -qE '分母未知|分母完整' docs/native-api/bishop.md && ! grep -q 'Partial' docs/native-api/bishop.md`。

#### Scenario: 未列入的调用

- Given `API` 中不存在 id `global:NotNative`，或该 id 状态为 `Open`
- When `call_native` 以该 id 调用
- Then 返回含该 id 的错误，不修改 VM 状态

#### Scenario: 清单唯一性

- Given `API` 全表
- When 校验
- Then id 两两不同，`OriginalNoop` 条目均带原生证据出处

#### Scenario: 分母未知时的陈述

- Given 原生注册表证据不可得
- When 撰写 `docs/native-api/bishop.md`
- Then Evidence 节写明分母未知与推断依据，不给出完整性百分比

### Requirement: 未知操作可见失败 [C5]

未列入的原生 API、`Open` 条目、未知脚本块格式、未知归档 profile 与未知图片模式 MUST 以具名错误失败，错误 MUST 指明条目路径、块名或操作名；适配器 MUST NOT 以返回 nil、空图、空条目或跳过的方式静默成功。 锚：`bishop_unknown_archive_profile_rejected`（tests/archive.rs）、`bishop_unknown_bsg_mode_fails_visibly`、`bishop_unlisted_native_call_fails_with_name`。

#### Scenario: 未知脚本块格式

- Given 脚本包中一个既非源码亦非共享加载器可识别字节码的块
- When 加载该块
- Then 返回含块名与检测格式的错误，VM 状态不变

### Requirement: 能力提取到共享 API [C6]

图像、文字、合成、UI、特效、音频、影像与脚本执行 MUST 经共享 CrySirror 服务完成；适配器 MUST NOT 私有实现可复用的通用机制；GSA 分部叠加与图层合成 MUST 走共享合成能力；共享公面存在缺口时 MUST 先按 ADR 0105 登记并停待裁决，MUST NOT 在本域内修改共享 crate 公面。 锚：共享 crate 零改动 `git rev-parse --verify -q upstream/main && test -z "$(git diff --name-only upstream/main..HEAD -- crates/crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc})"`（02.2、02.6 与 αᶜ 命令内建，含 `upstream/main` 存在性前置校验）。

#### Scenario: Ogg 音频走共享解码

- Given 归档内一个 `.ogg` 条目被脚本请求播放
- When 适配器处理播放请求
- Then 解码与混音由共享 `crysirror_audio` 执行，适配器内无 Vorbis 解码代码

#### Scenario: 共享缺口停点

- Given 02.1 证实脚本格式不为 `crysirror_lua` 四种前端覆盖
- When 域代理准备实现
- Then 停在 ◉，登记 ADR 0105 并回报 Ω，不改共享 crate、不私写解释器

### Requirement: crate README 记录模式与 profile [C7]

`crates/crysirror-bishop/README.md` MUST 在实现开始前写定 adopt 模式，并随实现保持：profile 表、模块入口、挂载顺序、可写命名空间、编码策略、平台矩阵与剩余缺口；平台矩阵每格 MUST 取 not connected / source implemented / release compiled / behavior observed 四态之一。 锚：`bishop_readme_records_adopt_mode_and_profile`、`bishop_platform_matrix_uses_four_states`（tests/adapter.rs）与 02.1 断言 `grep -qi 'adopt' crates/crysirror-bishop/README.md`。

#### Scenario: README 字段齐全

- Given crate `README.md`
- When 校验
- Then 含「Mode: `adopt`」、profile 表、入口、挂载、可写命名空间、编码策略、平台矩阵、剩余缺口八项，且无未填格

### Requirement: 行为验证与编译验证分开陈述 [C8]

实现、编译、行为三类证据 MUST 分开陈述；行为证据 MUST 绑定命令、日期与被测二进制身份；未执行或未观察者 MUST 写明「未观察」；MUST NOT 以编译通过、单测通过或注册成功声称样本游戏行为已验证【此子句为不可测裁决·Ω 2026-12-05：诚实性条款，由 Ω 复验与独立审者核对；同句其余子句锚见句尾】；本域对样本的行为观察限于 crate 公面直接驱动，到标题画面的端到端行为由 05 域症状锚承担，本域 MUST NOT 代为声明。 锚：02.6 断言 `grep -q '^## 实现' docs/validation/bishop.md && grep -q '^## 编译' … && grep -q '^## 行为' …`；三类证据分列由 Ω 复验逐条核对「未观察」标注。

#### Scenario: 证据分列

- Given crate `README.md` 的证据节
- When 校验
- Then 实现、编译、行为三栏各自独立，行为栏每行含命令、日期与二进制摘要，缺失处写「未观察」

#### Scenario: 测试绿不等于行为

- Given `cargo test -p crysirror-bishop --release` 通过而样本游戏未经运行观察
- When 撰写证据节
- Then 行为栏为「未观察」，不得写「已验证」

### Requirement: 探针证伪即停 [C9]

02.1 探针 MUST 只做静态分析；证伪（容器无法在合理成本内解码）或规模超出单次变更可承受时 MUST 停下并回报候选处置，MUST NOT 自行缩减 adopt 契约范围或转入执行原厂程序的动态分析。 【不可测裁决·Ω 2026-12-05】流程条款：无 exit 0 锚，执行靠派发白名单（⊘ 执行原始二进制）与 Ω 复验；对应 orchestration spec「静态分析边界」「降级回报不变量」。

#### Scenario: 规模超限

- Given 02.1 清点出的原生 API 总量超出单次变更可承受规模
- When 域代理整理回报
- Then 停在 ◉，列出「归档层 PR 先行 / VM 层后续变更」等待裁，不写实现
