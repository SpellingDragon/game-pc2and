# prison-adapter Specification

## ADDED Requirements

### Requirement: 引擎识别 [C62]

`crysirror-launch/src/detect/prison.rs::detect` MUST 在 `system/system.dat` ∧ `pic/*.tad` ∧ `Shaders/*.hlsl` ∧ 无归档容器全部成立时读取 `game.exe` 并校验 SHA-256，等于 profile `prison-i386-2026-06` 摘要方返回 `Plan`；布局全部成立而摘要不符 MUST 以含摘要的错误可见失败，MUST NOT 返回 `Ok(None)` 把该目录让给别的引擎或落到未知；布局不全 MUST 返回 `Ok(None)`；识别 MUST NOT 依赖可执行文件名或目录名 锚：`test_detect_rejects_foreign_build_digest`（08.10；合成目录树 + 摘要不符的合成 exe 字节 → 断言错误文本含 `unsupported Prison build`）。pc2and 侧的粗判据（`has('system/system.dat') ∧ has_any('pic/*.tad')`）归 05.1 接线，本域只为其判据真源【不可测裁决·跨仓消费者，由 Ω 于 05 回收时核对】。

#### Scenario: 布局与摘要皆符

- Given 一个安装目录：`system/system.dat` 1,044 B、`pic/black.tad` 等 `.tad`、`Shaders/VertexShader.hlsl`，`game.exe` 摘要为 `9c5f86d6…4bd5da67`
- When 执行 `detect`
- Then 返回 `Plan{engine:"Prison", project.adapter:"prison"}`，config 含 profile、可执行文件名与画布

#### Scenario: 布局相符但构建不同

- Given 同一布局，`game.exe` 字节经改动使摘要变化
- When 执行 `detect`
- Then 返回错误，文本含 `unsupported Prison build` 与该摘要 锚：`test_detect_rejects_foreign_build_digest`。

#### Scenario: 布局不全

- Given 只有 `pic/*.tad` 而无 `system/system.dat`
- When 执行 `detect`
- Then 返回 `Ok(None)`

### Requirement: `.tad` 解码 [C63]

`image::decode_tad` MUST 解析 `<Num> q<size_1> … q<size_Num> q` 文本头与串联 PNG，校验 `头长 + Σsize == 文件长` 与每段 PNG 签名，并在整容器校验通过后才发布任一段；头部分词失败、长度不符、签名不符、索引越界 MUST 各自具名失败（与原生 `[LoadTex2S]`/`[SetTex2S]` 自述错误一一对应）；像素解码 MUST 经共享 `crysirror_image::decode_standard`，MUST NOT 在适配器内实现像素解码 锚：`test_tad_decodes_all_png_segments`、`test_tad_rejects_header_length_mismatch`、`test_tad_rejects_non_png_segment`、`test_tad_redecode_is_deterministic`（08.2；合成 PNG 字节手工构造）与 08.2 断言 `! grep -rlE 'png::|symphonia::|lewton|hound::' crates/crysirror-prison/src`。

#### Scenario: 三段容器全部解出

- Given 一个手工合成的 `.tad`：头 `3 q<n1> q<n2> q<n3> q`，其后三个 2×2 PNG
- When 执行 `decode_tad`
- Then 返回三帧 `ImageSurface`，各 2×2，像素与写入一致

#### Scenario: 头长与文件长不符

- Given 头声明两段，但文件尾部多出一个字节
- When 执行 `decode_tad`
- Then 返回错误并指出长度不符，MUST NOT 返回部分帧 锚：`test_tad_rejects_header_length_mismatch`。

#### Scenario: 段内容非 PNG

- Given 某段的字节不以 PNG 签名开头
- When 执行 `decode_tad`
- Then 返回错误并指出段索引，对应原生 `[SetTex2S] PNG sig mismatch.` 锚：`test_tad_rejects_non_png_segment`。

### Requirement: 文本表（运行期重建、不入仓） [C64]

适配器 MUST 在运行期以 `text::verify_pool_identity` 校验用户安装的 `game.exe` 摘要后，由 `text::scan_pool` 扫描 `.rdata` + `.trstr` 的 NUL 结尾 UTF-16LE 段建立 `TextTable`，并以 RVA 派生的稳定 id 引用段；摘要不符 MUST 具名失败 锚：`test_verify_pool_identity_rejects_other_digest`、`test_scan_pool_builds_table_from_synthetic_utf16`、`test_scan_pool_rescan_is_deterministic`（08.3）。仓内 MUST NOT 含任何游戏文本或其派生数据文件（exe 内嵌字符串池、`.trstr` 汉化段、二进制、反汇编），`src/` 与 `tests/` MUST NOT 内嵌假名文本，测试 MUST 用合成 UTF-16 字节 锚：`test_sources_embed_no_game_text` 与 08.3 断言 `! git ls-files crates/crysirror-prison | grep -qiE '\.(exe|tad|wav|hlsl|dat|bin|ron)$'`；CJK 短摘录只许出现在 `docs/` 的证据表达中【不可测裁决·评审条款，由 Ω 复验】。提取工具 `examples/prison_extract.rs` MUST 以环境变量 `PRISON_GAME_DIR` 取真实目录，未设即报错而非静默跳过 锚：`test_extract_requires_game_dir_env`（断言错误文本含变量名 `PRISON_GAME_DIR`）。

#### Scenario: 合成池重建

- Given 一个手工合成的 PE 字节串：`.rdata` 内三段 UTF-16LE（含一个 `%d` 格式串）、`.trstr` 内一段
- When 执行 `scan_pool`
- Then 表含四段，id 由 RVA 派生且稳定，格式类别被记录

#### Scenario: 摘要不符

- Given `game.exe` 字节的 SHA-256 不等于 profile 摘要
- When 执行 `verify_pool_identity`
- Then 返回错误并含该摘要，MUST NOT 继续扫描 锚：`test_verify_pool_identity_rejects_other_digest`。

#### Scenario: 真实目录分母与实测一致

- Given `PRISON_GAME_DIR` 指向 cabi 游戏根
- When 执行 `prison_extract`
- Then 输出 `exe_sha256=9c5f86d6…4bd5da67`、`pool_segments=3642`、`pool_chars=51997`、`tad_files=210`、`tad_segments=7727`、`system_slots=261`，且游戏目录零写入 锚：αᶜ 命令（路径清单前后 `cmp` + 标记文件证明）。

### Requirement: 存档读写保真 [C65]

`SystemTable::parse` MUST 只接受恰好 1,044 字节（261 × 小端 u32），`bytes()` MUST 逐位原样回写，未命名槽 MUST NOT 被归零、钳制或重排；截断或超长输入 MUST 具名失败 锚：`test_system_table_roundtrips_261_slots`、`test_system_table_rejects_truncated_blob`（08.4）。移植侧状态 MUST 以版本化快照（`SaveBlob`，`snapshot_schema`）承载并只写 `Mount::Save`（`HostServices::storage` + `write_atomic`，每槽一份 + 自动存档槽），MUST NOT 写回安装目录；写入 MUST 按 blob 原子，部分读失败时前一状态保持活跃 锚：`test_snapshot_restore_resumes_same_state`、`test_snapshot_reopen_is_consistent`（08.4）；「不写回安装目录」由 αᶜ 只读证明复核。原生导入/导出 MUST 只对 `system.dat` 字节提供；原版 `save.dat` 导入 MUST 返回具名 `Open`（记录布局 `0xc4beca8` 未命名），MUST NOT 以猜测布局读取 锚：`prison_save_dat_unnamed_fields_stay_named_open`（断言错误含 `Open` 与该 RVA）。

#### Scenario: 261 槽往返

- Given 1,044 字节、值域 {0,1} 的合成 `system.dat`
- When 执行 `parse` 后 `bytes()`
- Then 输出与输入逐字节相等，读槽 5 得 1

#### Scenario: 截断拒绝

- Given 1,040 字节（缺一槽）
- When 执行 `SystemTable::parse`
- Then 返回错误并指出长度 锚：`test_system_table_rejects_truncated_blob`。

#### Scenario: 原版 save.dat 导入为具名 Open

- Given 65,016 字节的合成 `save.dat`
- When 执行 `import_original_save`
- Then 导入按 `0xFDF8` 长度具名校验并字节保真落客户端 Save 挂载；未证字段区间以 `Open:` 标注并在 `SATD-prison-save-import` 携带 `0xc4beca8` 证据 锚：`prison_save_dat_unnamed_fields_stay_named_open`。

### Requirement: 原生行为的 RVA 证据与具名 Open [C66]

`rules::BEHAVIOURS` MUST 登记探针模块 × 行为清单的每一行（名称、RVA 锚、规模、状态 ∈ {Implemented, Open}），并作为 `docs/native-api/prison.md` §4 的唯一真源，二者由测试逐行核对 锚：`test_behaviour_inventory_covers_all_profile_rows`（08.10）。状态为 `Open` 的行为（检查流程 `0x10000a`/`0xf1bd`/`0x10f10`/`0x11430`/`0x11c93`、记录字段语义余量、逐场景对话排序 `0x42c9f`/`0x10000a`/`0x1baa0`/`0xf1bd`/`0x421d5`、原版 `save.dat` 导入）被触达时 MUST 返回含 RVA 与行为名的具名失败，MUST NOT 当作 no-op 跳过 锚：`test_open_behaviour_fails_with_rva`（08.8.1）、`test_unknown_draw_behaviour_fails_with_rva`（08.6）、`test_story_unknown_scene_fails_with_rva`（08.9）、`test_unknown_key_mapping_fails_visibly`（08.5）。已实现的规则行为 MUST 与 RVA 处的静态证据一致：日计数上限 60（`0x3C`）的自动存档期限（Ω 更正 2026-12-05：计划期「60 秒」系误读——`0x3C` 驱动日计数/周标记/日 36 门，全文无秒级计时器；冻结测试名 `..._at_60s` 仅作锚名保留）（`0x27cfb`）、160 字节记录步长与 `-0x2C` 冷却（`0x27ce8`）、单价与持有数量（`0x19520`/`0x1baa0`/`0x1a720`/`0x1dfc5`）、信赖度阈值 100（`0x28984`） 锚：`test_day_loop_advances_and_autosaves_at_60s`、`test_record_layout_stride_is_160_bytes`、`test_economy_purchase_applies_unit_price`、`test_purchase_beyond_funds_is_rejected`、`test_trust_threshold_gates_at_100`（08.8.1–08.8.3）。概率判定 MUST 在同一会话种子下重放确定（原生 `srand` 以 `GetTickCount` 播种 @ `0x41017`，移植改以会话种子） 锚：`test_rand_roll_is_reproducible_from_seed`、`test_rules_batch_a_replay_is_deterministic`、`test_rules_batch_b_replay_is_deterministic`、`test_rules_batch_c_replay_is_deterministic`、`test_story_replay_is_deterministic`。`Open` 行的 ADR 0105 登记 MUST 在 08.10 同一提交内完成【不可测裁决·流程条款，由 Ω 复验】。

#### Scenario: Open 行被触达

- Given `BEHAVIOURS` 中「检查流程」为 `Open`
- When 游戏状态路由到该行为
- Then 返回 `Unsupported`，文本含行为名与 `0x10000a`，状态不变 锚：`test_open_behaviour_fails_with_rva`。

#### Scenario: 清单与文档逐行一致

- Given `rules::BEHAVIOURS` 与 `docs/native-api/prison.md` §4 的行为表
- When 执行一致性测试
- Then 每行在两侧各出现一次，无遗漏、无重复 锚：`test_behaviour_inventory_covers_all_profile_rows`。

### Requirement: 共享能力映射 [C67]

D3D11 精灵合成 MUST 经共享图像资源 + `Command::PutVisual`/`RemoveVisual` → `HostServices::submit`；D2D/DWrite 文本 MUST 经共享 `layout(&TextRun)` 与 `font_library`；XAudio2/WAV MUST 经共享 `crysirror_audio::decoder` 与 `Command::PlayAudio`/`StopAudio`；窗口、输入、设备、计时 MUST 归 `crysirror-host`（一次被准入 `step` ≡ 一次 `WM_TIMER`）；适配器内 MUST NOT 存在第二套像素解码、音频解码、混音、着色器或字形光栅化 锚：`test_scene_submits_sprites_through_shared_commands`、`test_scene_frame_is_deterministic`（08.6）、`test_wav_plays_through_shared_channel`、`test_corrupt_wav_fails_visibly`、`test_audio_trigger_is_repeatable`（08.7）、`test_machine_advances_one_tick_per_admitted_frame`、`test_machine_reboot_reaches_same_boot_state`（08.5）、`test_story_formats_day_header_through_shared_layout`（08.9），以及 08.2/08.6/08.7/08.10 内建的「无自有解码器」grep 与共享 crate 零改动断言。两个原生 HLSL 的替代 MUST 为：像素着色器 `color * Texture.Sample` → 乘色精灵；顶点着色器 2D 直通、无投影；热度着色（原生已被覆盖）不复刻 锚：`test_scene_submits_sprites_through_shared_commands`（断言乘色进入 `VisualNode`）。共享 crate 的 API 与实现 MUST 零改动 锚：`git -C /tmp/crysirror-prison rev-parse --verify -q upstream/main && test -z "$(git -C /tmp/crysirror-prison diff --name-only upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-resource crates/crysirror-image crates/crysirror-audio crates/crysirror-scene crates/crysirror-wgpu crates/crysirror-shaders crates/crysirror-io crates/crysirror-host crates/crysirror-formats-arc)"`（08.2/08.6/08.10 与 αᶜ 命令内建，含 `upstream/main` 存在性前置校验）。

#### Scenario: 精灵经共享命令提交

- Given 一帧已发布的 `.tad` 图像与乘色
- When 以记录型 `HostServices` 替身执行一帧
- Then 观察到一条 `PutVisual`，其 `VisualNode` 引用该图像并携乘色；替身之外无绘制副作用

#### Scenario: 共享 crate 零改动

- Given 本域全部变更
- When 执行上述 `git diff` 断言
- Then 输出为空

### Requirement: README 记录形态 [C68]

`crates/crysirror-prison/README.md` MUST 记录：模式 `logic port`（adopt 边界、无 VM）、`prison` 为保留标识而非身份声明（引擎身份 = Prison，非 NekoPack）、入口点、profile `prison-i386-2026-06` 与二进制摘要、挂载、可写命名空间、编码策略、剩余限制（含 `Open` 行与原版 `save.dat` 导入留开）、平台矩阵（每格区分 not connected / source implemented / release compiled / behavior observed） 锚：`test_readme_records_logic_port_mode_and_profile`（08.10）。本域 PR MUST 自含 launch 注册行、根 `Cargo.toml` 两行、`docs/native-api/README.md` 索引行、`docs/NATIVE_ADAPTERS.md` Prison 段与 `docs/validation/prison.md` 锚：08.10 断言 `grep -n "crysirror_prison::adapter::register" crates/crysirror-launch/src/core.rs` 与 `cargo check --release -p crysirror-launch` 输出含 `Finished`；`test_register_adds_prison_factory_to_registry`、`test_factory_recreates_equivalent_vm`。

#### Scenario: README 含必需节

- Given 已写入的 crate README
- When 执行结构断言测试
- Then README 含 `logic port`、profile 标识、摘要、挂载、可写命名空间、编码策略、限制与平台矩阵

### Requirement: 证据三类分列 [C69]

`docs/native-api/prison.md` 与 `docs/validation/prison.md` MUST 把「源码已实现」「release 已编译」「行为已观察」三类证据分列陈述并带日期；未被样本游戏触达的行为行 MUST 保持显式标注，MUST NOT 以编译通过代替行为验证，MUST NOT 把静态 RVA 证据写成已观察行为 锚：03 域同款文档断言 `grep -q '^## 实现' docs/validation/prison.md && grep -q '^## 编译' … && grep -q '^## 行为' …` + 日期正则（08.10）与 `test_validation_doc_separates_evidence_classes`；「未被触达的行 MUST 保持显式标注」锚：`test_behaviour_inventory_covers_all_profile_rows`（清单逐行含状态与触达标注）；「MUST NOT 把静态证据写成已观察行为」为诚实性条款【不可测裁决·Ω 2026-12-05，由 Ω 复验与独立审者核对】。

#### Scenario: 未触达行不以编译代替行为

- Given 检查流程在样本中未被移植触达（`Open`）
- When 阅读验证记录
- Then 该行标注为「静态 RVA 证据已记、源码未实现、行为未观察」，MUST NOT 标注为行为已观察 锚：`test_validation_doc_separates_evidence_classes`。
