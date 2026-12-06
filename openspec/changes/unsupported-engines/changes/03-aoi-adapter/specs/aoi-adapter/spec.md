# aoi-adapter Specification

## ADDED Requirements

### Requirement: VFS 归档读取 [C10]

适配器 MUST 经共享 `crysirror-formats-arc` 的 `aoi/vfs` 挂载游戏根下全部 `*.vfs`，MUST NOT 在 `crysirror-aoi` 内重写 VFS 索引解析；挂载结果 MUST 覆盖根下每一个 `*.vfs` 文件，条目数 MUST 等于各归档头声明的条目数之和。

#### Scenario: 挂载巢作龙的 19 个归档

- Given 游戏根下有 19 个 `*.vfs`，共 10,599 个条目
- When 执行 `mount_archives`
- Then 19 个归档全部挂载，条目总数为 10,599，`.box` 条目体被交给 BOX 层

#### Scenario: 截断的 VFS 条目可见失败

- Given 一个 `*.vfs` 的条目偏移加长度超出文件末尾
- When 执行 `mount_archives`
- Then 返回错误并指出归档名与条目名，MUST NOT 返回截断内容 锚：`test_truncated_vfs_entry_reports_names`。

### Requirement: BOX8 脚本归档与 XOR 变换 [C11]

`BoxArchive::parse` MUST 解析 `AOIBOX8\0` 头与 24 字节索引条目；`BoxArchive::open` MUST 对条目体做 XOR `0x5F` 变换，解密结果首部 MUST 为 `AOIEV8`；非 `OX8\0` 版本 MUST 可见失败。 锚：`test_corrupt_box_index_rejected` 与 `test_box8_script_decrypts_to_aoiev8_header`（合成 fixture：XOR 0x5F 解密后首部为 `AOIEV8` 且与明文逐字节相等；03.2）。

#### Scenario: 打开脚本条目得到 AOIEV8 载荷

- Given 一个手工合成的 BOX8 归档，含一个条目，其体为 `AOIEV8` 载荷与 `0x5F` 异或后的字节
- When 执行 `BoxArchive::parse` 后 `open` 该条目
- Then 返回的字节首部为 `AOIEV8`，与原载荷逐字节相等

#### Scenario: 版本域外与越界索引被拒

- Given 头部版本为 `OX6\0` 的 BOX，以及 count 声明超出实际索引长度的 BOX
- When 执行 `BoxArchive::parse`
- Then 两者皆返回错误，错误信息含版本或越界原因

### Requirement: 图片解码（IPH 与 AGF） [C12]

`load_image` MUST 经共享 `aoi/iph` 与 `aoi/agf` 解码为 `ImageSurface`，MUST NOT 在适配器内实现像素解码算法；未知的 IPH 子类型 MUST 可见失败。 锚：`test_unknown_iph_subtype_fails_visibly`。

#### Scenario: IPH 解码为图像表面

- Given 一个手工合成的 IPH（`RIFF` + `IPH\0` + 0x38 处 `bmp `），宽 2 高 2，未压缩 Bgr555 像素
- When 执行 `load_image`
- Then 返回宽 2 高 2 的 `ImageSurface`，像素值与写入一致

#### Scenario: AGF 路径由合成 fixture 守边界

- Given 一个手工合成的 AGF（`AGF\0`，命令 1 字面量与命令 2 重复）
- When 执行 `load_image`
- Then 返回与字面量展开结果一致的 `ImageSurface`

#### Scenario: 未知 IPH 子类型可见失败

- Given 一个 RIFF 容器，偏移 8 为 `IPH\0`，偏移 0x38 不是 `bmp `
- When 执行 `load_image`
- Then 返回错误并指出未知子类型，MUST NOT 返回空图像 锚：`test_unknown_iph_subtype_fails_visibly`（断言返回 Err 而非空表面）。

### Requirement: 音频解码（AOG） [C13]

`open_audio` MUST 经共享 `aoi/aog` 去除 44 字节 `AoiOgg` 头得到 Ogg Vorbis，`.ogg` 与 `.wav` MUST 直通；MUST NOT 在适配器内实现音频解码。 锚：`test_open_audio_strips_aog_header_via_shared_decoder` 与 03.3 断言 `! grep -rlE 'symphonia::|lewton|vorbis::|ogg::' crates/crysirror-aoi/src`。

#### Scenario: AOG 去头得到 Ogg Vorbis

- Given 一个手工合成的 AOG：`AoiOgg\0\0` 开头的 44 字节头，其后为 `OggS` 字节
- When 执行 `open_audio`
- Then 返回的音频 codec 为 Vorbis，数据自 `OggS` 起，长度等于原长减 44

#### Scenario: WAV 与 OGG 直通

- Given 一个标准 RIFF WAVE 字节与一个标准 Ogg 字节
- When 执行 `open_audio`
- Then 两者数据与输入逐字节相等，codec 分别为 PCM 与 Vorbis

### Requirement: 脚本 VM 与 syscall 全量清单（adopt 契约） [C14]

`Machine` MUST 实现 `AOIEV8` 的指令解码、原生值、分支与等待语义，并经 `VmAdapter::step` 返回 `VmYield`；`docs/native-api/aoi.md` MUST 维护每个支持 profile 的操作码与 syscall 全量清单（含原样保留的 no-op、已实现、未支持路径与未知分母）；每个 syscall MUST 在完整原生契约覆盖后方进入正常分派。 锚：`test_machine_reaches_first_wait_from_synthetic_script`、`test_unknown_opcode_fails_with_pc`（03.4）；`test_syscall_inventory_covers_all_profile_entries`、`test_unimplemented_syscall_fails_visibly`（03.5）。

#### Scenario: 合成脚本推进到首个等待

- Given 一个手工合成的 `AOIEV8` 载荷：两条图像请求指令后跟一条输入等待指令
- When 以记录型 `HostServices` 替身执行 `Machine::step`
- Then 两条图像请求被记录，`step` 返回 `VmYield::WaitForInput`，PC 停在等待指令之后

#### Scenario: 未知操作码携 PC 可见失败

- Given 一个 `AOIEV8` 载荷，其中一条指令的操作码不在清单内
- When 执行 `Machine::step`
- Then 返回错误，错误信息含该操作码与 PC 字节偏移，MUST NOT 被当作 no-op 跳过

#### Scenario: 未覆盖的 syscall 可见失败

- Given 清单中一条标为 open 的 syscall 被脚本调用
- When 执行 `Machine::step`
- Then 返回 `Unsupported` 并含 syscall 名，MUST NOT 进入正常分派

#### Scenario: 清单覆盖 profile 内全部分母

- Given `docs/native-api/aoi.md` 声明的 profile 操作码分母与 `syscalls` 清单
- When 执行清单一致性测试
- Then 每个分母条目在清单中有唯一归属（已实现、原样 no-op 或显式 unsupported），无遗漏、无重复

### Requirement: 能力提取到共享 API [C15]

通用图像、文本、合成与音频机制 MUST 只经 `HostServices` 共享 API 调用；适配器内 MUST NOT 存在第二套渲染器、混音器或解码器；共享 crate 的 API 与实现 MUST 零改动。 锚：共享 crate 零改动 `git rev-parse --verify -q upstream/main && test -z "$(git diff --name-only upstream/main..HEAD -- crates/crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc})"`（03.2、03.5 与 αᶜ 命令内建，含 `upstream/main` 存在性前置校验；03.3 另内建「无自有解码器」断言）。

#### Scenario: syscall 经共享服务下发请求

- Given 背景切换与语音播放两条 syscall
- When 以记录型 `HostServices` 替身执行
- Then 观察到 `begin_canvas_image` 与音频资源请求各一次，替身之外无任何绘制或混音副作用

#### Scenario: 共享 crate 零改动

- Given 本域全部变更
- When 执行 `git rev-parse --verify -q upstream/main && test -z "$(git diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-lua crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-video crates/crysirror-formats-arc)"`
- Then 输出为空

### Requirement: crate README 记录 adopt 模式与 ABI profile [C16]

`crates/crysirror-aoi/README.md` MUST 记录：模式 `adopt`、入口点、ABI profile 标识、挂载、可写命名空间、编码策略、剩余限制与平台矩阵（每格区分 not connected / source implemented / release compiled / behavior observed）。 锚：`test_readme_records_adopt_mode_and_profile`（03.6）。

#### Scenario: README 含必需节

- Given 已写入的 crate README
- When 执行结构断言测试
- Then README 含 `adopt`、profile 标识、挂载、可写命名空间、编码策略、限制与平台矩阵七项

### Requirement: 行为验证与编译验证分开陈述 [C17]

`docs/native-api/aoi.md` 与 `docs/validation/aoi.md` MUST 把「源码已实现」「release 已编译」「行为已观察」三类证据分列陈述；未被样本游戏触达的清单条目 MUST 保持显式标注，MUST NOT 以编译通过代替行为验证【此子句为不可测裁决·Ω 2026-12-05：诚实性条款，由 Ω 复验与独立审者核对】。 锚：03.6 断言 `grep -q '^## 实现' docs/validation/aoi.md && grep -q '^## 编译' … && grep -q '^## 行为' …` 与 `test_validation_doc_separates_evidence_classes`；「未被样本游戏触达的清单条目 MUST 保持显式标注」锚：`test_syscall_inventory_covers_all_profile_entries`（清单逐条含状态与触达标注，03.5）。

#### Scenario: 未触达条目不以编译代替行为

- Given AGF 解码路径在本游戏中无文件触达
- When 阅读验证记录
- Then 该条目标注为「源码已实现（共享）、合成 fixture 已验证、本游戏未触达」，MUST NOT 标注为行为已观察 锚：同上；行为证据绑定由 Ω 复验逐条核对「未观察」标注。

### Requirement: 真实数据清点只读且不入仓 [C18]

清点工具 MUST 只读访问真实游戏目录，MUST 在环境变量未设时报错而非静默跳过；任何游戏数据 MUST NOT 入仓，测试 fixture MUST 为手工合成字节。 锚：`test_census_requires_game_dir_env`。

#### Scenario: 环境变量未设即报错

- Given 未设置 `AOI_CENSUS_GAME`
- When 执行清点示例
- Then 进程以非零退出并提示设置该变量，MUST NOT 输出空报告 锚：`test_census_requires_game_dir_env`（断言错误文本含变量名 `AOI_CENSUS_GAME`）。

#### Scenario: 真实目录分母与实测一致

- Given `AOI_CENSUS_GAME` 指向巢作龙游戏根
- When 执行清点示例
- Then 报告 19 个归档、10,599 条目、40 个 BOX、352 个脚本，且游戏目录文件哈希不变 锚：αᶜ 命令核对 census 输出 `vfs_archives=19`、`vfs_entries=10599`、`box_scripts=352`，并以标记文件证明运行后游戏目录零写入。
