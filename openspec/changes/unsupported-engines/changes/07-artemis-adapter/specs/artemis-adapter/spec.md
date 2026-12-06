# artemis-adapter Specification

## ADDED Requirements

### Requirement: `pf8` 归档读取与 pad 自恢复 [C51]

`mount` MUST 挂载游戏根下 `root.pfs` 与全部 `root.pfs.NNN`（按编号升序，后卷覆盖前卷同名条目），条目体 MUST 按目录记录的存储偏移读取，MUST NOT 累积游走；目录校验失败 MUST 指出卷名与条目名，MUST NOT 返回部分条目。 锚：`test_pfs_later_volume_overrides_earlier_name`、`test_pfs_corrupt_directory_fails_with_entry_name`、`test_pfs_header_mismatch_fails_visibly`（07.2）。

每卷的 20 字节 XOR pad MUST 由该卷索引字节的 SHA-1 派生（输入 = 文件 `[7, 7 + u32@3)`），MUST NOT 硬编码任何一卷的 pad 常量，MUST NOT 以卷内存在已知明文条目为前提。 锚：`test_pfs_synthetic_volume_derives_pad_from_sha1_index`（合成卷：pad 由索引 SHA-1 给出，再以 PNG IEND 已知明文反推，两者相等）；αᶜ `pads_sha1_verified=4`（真实四卷解密后签名成立）。

#### Scenario: 合成卷的 pad 由索引派生并与已知明文一致

- Given 一个手工合成的 `pf8` 卷：索引字节含 count 与记录，条目体为明文与 `SHA-1(索引)` 循环异或
- When 执行 `mount` 后读取该条目
- Then 返回的字节与明文逐字节相等，且以条目尾部 IEND 已知明文反推的 pad 与派生值相等

#### Scenario: 后卷覆盖前卷同名条目

- Given 两个合成卷 `root.pfs` 与 `root.pfs.002`，含同名条目而内容不同
- When 执行 `mount` 后读取该名
- Then 返回 `.002` 卷的内容，目录中该名只出现一次

#### Scenario: 目录越界与头不符可见失败

- Given 一个条目 offset + size 超出卷末的卷，以及一个 `u32@3` 与记录末端不符的卷
- When 执行 `mount`
- Then 两者皆返回错误，错误信息含卷名与条目名（或头字段原因），MUST NOT 返回截断内容

### Requirement: 脚本三形态加载 [C52]

`.ast`/`.lua`/`.ipt` MUST 作为 Lua 5.1 源码原样交共享 `crysirror-lua` 以 `Dialect::Lua51` 编译执行，适配器 MUST NOT 改写其字节或自行解析 Lua 语法；超出 5.1 方言的语法 MUST 被共享编译器拒绝，MUST NOT 静默换方言。 锚：`test_script_lua_sources_compile_on_shared_lua51`、`test_script_rejects_lua51_foreign_syntax`（07.3）。

`.iet` MUST 解析为标签流（`*label`、`[tag]`/`[tag key="value"]`/裸词属性、`[lua] … [/lua]` 块、`//` 注释），`.asb` MUST 按容器语法（`ASB\0\0` 头、type 0 命令 / type 1 标签、i32 长度 + UTF-8 + NUL 字符串）解析为同一标签流；未知条目类型、尾部剩余字节、字符串长度不符、未知扩展名 MUST 可见失败并指出条目名。 锚：`test_script_parses_iet_labels_tags_and_lua_blocks`、`test_script_parses_asb_commands_and_labels`、`test_script_unknown_container_fails_with_name`（07.3）。

#### Scenario: 三种 Lua 源扩展名经共享 Lua 构造表

- Given 手工合成的 `.ast`（`ast = { … }`）、`.lua`（`function f() … end`）与 `.ipt`（`ipt = { … }`）源码
- When 经共享 `crysirror-lua` 以 `Dialect::Lua51` 编译并执行
- Then Lua 全局表中存在 `ast`/`ipt` 表与函数 `f`，输入字节未被改写

#### Scenario: 5.1 域外语法被拒

- Given 一段含 `goto` 的源码
- When 以 `Dialect::Lua51` 编译
- Then 共享编译器返回错误，适配器不改用其他方言

#### Scenario: `.asb` 完整解析与残尾拒绝

- Given 一个手工合成的 `.asb`：两个标签、一个命令带两个属性；另一个在末尾多出 3 个字节
- When 执行 `parse`
- Then 前者得到 3 项且消费至末字节，后者返回错误并指出尾部剩余

### Requirement: Lua 复用，不引入第二套解释器 [C53]

适配器 MUST NOT 引入第二套 Lua 解释器或私有的 Lua 语法解析：`crates/crysirror-artemis/Cargo.toml` MUST 依赖 `crysirror-lua`，MUST NOT 依赖 `mlua`/`rlua`/`hlua`/`piccolo`/`lua` 等解释器 crate；共享 crate（含 `crysirror-lua`）MUST 零改动。 锚：07.3/07.7 命令内建 `grep -q '^crysirror-lua' crates/crysirror-artemis/Cargo.toml && ! grep -nE '^(mlua|rlua|hlua|piccolo|lua|lua53|lua51|tealr)\s*=' crates/crysirror-artemis/Cargo.toml`；零改动断言 `git rev-parse --verify -q upstream/main && test -z "$(git diff --name-only upstream/main..HEAD -- … crates/crysirror-lua …)"`（07.2/07.4/07.5/07.6/07.7 命令内建，含 `upstream/main` 存在性前置校验）。

游戏框架自带的 `tags.*` 处理器 MUST 原样运行于共享 Lua，适配器只提供 tag 分派点，MUST NOT 以 Rust 重写这些处理器。 锚：`test_vm_handled_tags_dispatch_to_host_services`（07.5：Lua 侧 `tags.<名>` 处理器被调用后向 `HostServices` 发出请求）。

#### Scenario: `CLua` 方法经共享 `Host` 到达 Rust

- Given 已注册的使用面方法集合与共享 Lua 实例
- When Lua 脚本调用 `e:now()`
- Then 调用经 `Host::call` 到达 Rust 实现，返回值回到 Lua 栈，全程无第二解释器

#### Scenario: 共享 crate 零改动

- Given 本域全部变更
- When 执行零改动断言（路径集含 `crates/crysirror-lua`）
- Then 输出为空

### Requirement: 绑定面清单（使用面 + 未知分母显式） [C54]

`docs/native-api/artemis.md` MUST 维护绑定面清单：`CLua` 方法与 tag 的**使用面**（真实语料实际调用的集合）逐条标注 `Handled` 或 `Open`，每条含来源证据；**全集** MUST 显式标注「未知分母」，MUST NOT 以静态下界（146 名 tag 目录、44 名方法表、112 名 `tags.*`）冒充全集。 锚：`test_vm_inventory_covers_used_surface_with_open_rows`（07.5）；`grep -q '未知分母' docs/native-api/artemis.md`（07.5 命令内建）。

使用面 MUST 由只读清点器从真实语料得出（746 个源码脚本 + 3 个 `.asb`），清点规则 MUST 与合成语料测试共用同一实现；清点器 MUST 在环境变量未设时报错而非静默跳过。 锚：`test_bindings_census_reports_used_surface`（07.4，含未设 `ARTEMIS_CENSUS_GAME` 的具名错误断言）；αᶜ `clua_used=`、`tags_defined=` 行（07.7）。

#### Scenario: 使用面每条有唯一归属

- Given 清点器产出的使用面集合
- When 执行清单一致性测试
- Then 每个使用面条目在清单中有唯一状态（Handled 或 Open），无遗漏、无重复

#### Scenario: 全集保持未知

- Given 146/44/112 三个静态下界
- When 阅读 `docs/native-api/artemis.md`
- Then 分母节写明「未知分母」及其原因（luabind 运行期注册、`macroadd`/`macrodel`）

### Requirement: 未知调用可见失败 [C55]

已知集（使用面 ∪ 44 名静态表）内未实现的 `CLua` 方法被调用时 MUST 可见失败并含方法名；未知 tag（不在原生目录 ∪ `tags` 定义 ∪ 宏表）MUST 可见失败并含来源文件与项序号；标为 Open 的契约 MUST NOT 进入正常分派。MUST NOT 静默跳过或记为 no-op。 锚：`test_bindings_unimplemented_known_clua_method_fails_visibly`、`test_bindings_unlisted_tag_fails_visibly`、`test_vm_unhandled_clua_call_fails_visibly`、`test_vm_unknown_tag_fails_with_source_location`、`test_vm_open_contract_fails_visibly`（07.4/07.5）。

#### Scenario: 未实现的已知方法调用失败

- Given 一个在使用面内但标为 Open 的 `CLua` 方法
- When Lua 脚本调用它
- Then 返回 `Unsupported` 并含方法名，VM 状态不变

#### Scenario: 未知 tag 携来源失败

- Given 一个标签流中的 tag 不属于任何已知名空间
- When 执行 `Machine::step`
- Then 返回错误，错误信息含来源文件名、label 与项序号，MUST NOT 被当作 no-op 跳过

### Requirement: 原生契约到共享服务的映射与无头启动 [C56]

图像、文本、图层与音频机制 MUST 只经 `HostServices` 共享 API 调用；适配器内 MUST NOT 存在第二套渲染器、混音器或解码器；视频帧、自定义着色器、网络与外部进程类 tag MUST 显式 unsupported，MUST NOT 打开网络或外部进程。 锚：`test_vm_handled_tags_dispatch_to_host_services`、`test_vm_open_contract_fails_visibly`（07.5）。

`Machine::boot` MUST 读取 pack 内 `system.ini` 与启动脚本并推进到首个等待，以 `VmYield` 返回。 锚：`test_machine_reaches_first_wait_from_synthetic_boot`（07.4）；αᶜ `boot_first_wait=`（07.7，真实 `first.iet`）。

#### Scenario: 合成 boot 到首个等待

- Given 一个手工合成的 `pf8` 卷：`system.ini`、仿 `first.iet` 结构的启动脚本（`[lua]` 块 + `[calllua]` 链 + `[wt]`）与合成 `init.lua`
- When 以记录型 `HostServices` 替身执行 `Machine::boot` 后 `step`
- Then `step` 返回 `VmYield::WaitUntil` 或 `WaitForInput`，已执行项含 `[calllua]` 且停于首个 `[wt]`

#### Scenario: 已处理 tag 经共享服务下发

- Given 图层创建与音频播放两条 tag
- When 以记录型 `HostServices` 替身执行
- Then 观察到对应的共享图层/音频请求各一次，替身之外无任何绘制或混音副作用

### Requirement: 宿主注册与适配器 [C57]

`register` MUST 向 `AdapterRegistry` 注册 engine id `artemis` 的工厂，`Config::validate` MUST 拒绝无效配置；宿主注册行 MUST 自含于本域 PR（launch 的 core 模块 `register` 调用与 `Config::validate` 分支、detect 模块声明与分支、`detect/artemis.rs` 探测、launch 与根 `Cargo.toml` 依赖行）。 锚：`test_register_adds_artemis_factory_to_registry`、`test_invalid_config_is_rejected`（07.6）；07.6 命令内建 `grep -n "crysirror_artemis::adapter::register" crates/crysirror-launch/src/core.rs`、`grep -q 'artemis' crates/crysirror-launch/src/detect.rs` 与 `cargo check --release -p crysirror-launch` 输出判据。

`docs/native-api/README.md` 的索引行 MUST 与 `artemis.md` 同步在场（手工同步——Ω 裁决 2026-12-05 晚：`tools/native_api_inventory.py` 在 upstream 基线即失败（`CMVS no-effect routes disagree with the recorded x64 dispatcher`），`--check` 不可作门禁，本域 ⊘ 改该工具）；锚：07.6 命令内 `grep -q '\[artemis\](artemis.md)' docs/native-api/README.md`。【不可测裁决·Ω 2026-12-05 口径 c：流程条款，执行靠派发白名单与 Ω 复验】

#### Scenario: 注册后可创建 VM

- Given 一个已 `register` 的 `AdapterRegistry` 与合法 `Config`
- When 创建适配器
- Then 得到 `engine_id()` 为 `artemis` 的 VM，重复创建结果一致

#### Scenario: 无效配置被拒

- Given `boot` 为空或 `canvas` 越界的 `Config`
- When 执行 `validate`
- Then 返回错误并指出字段

### Requirement: crate README 记录 adopt 模式与 ABI profile [C58]

`crates/crysirror-artemis/README.md` MUST 记录：模式 `adopt`、入口点、ABI profile 标识、挂载、可写命名空间、编码策略、剩余限制与平台矩阵（每格区分 not connected / source implemented / release compiled / behavior observed）。 锚：`test_readme_records_adopt_mode_and_profile`（07.6）。

#### Scenario: README 含必需节

- Given 已写入的 crate README
- When 执行结构断言测试
- Then README 含 `adopt`、profile 标识、挂载、可写命名空间、编码策略、限制与平台矩阵七项

### Requirement: 证据三类分列 [C59]

`docs/native-api/artemis.md` 与 `docs/validation/artemis.md` MUST 把「源码已实现」「release 已编译」「行为已观察」三类证据分列陈述并带日期；未被样本游戏触达的清单条目 MUST 保持显式标注，MUST NOT 以编译通过代替行为验证。【此子句为不可测裁决·Ω 2026-12-05：诚实性条款，由 Ω 复验与独立审者核对】 锚：07.6 命令内建 `grep -q '^## 实现' docs/validation/artemis.md && grep -q '^## 编译' … && grep -q '^## 行为' …` 与日期断言；`test_validation_doc_separates_evidence_classes`。

#### Scenario: 未触达条目不以编译代替行为

- Given 某个 Open 契约在源码中存在分支但本游戏未触达
- When 阅读验证记录
- Then 该条目标注为「源码已实现 / 未观察行为」，MUST NOT 标注为行为已观察

### Requirement: 真实数据只读且不入仓 [C60]

清点工具 MUST 只读访问真实游戏目录，MUST 在 `ARTEMIS_CENSUS_GAME` 未设时报错而非静默跳过；任何游戏数据、字体、存档 MUST NOT 入仓，测试 fixture MUST 为手工合成字节。 锚：07.2 命令内建 `! git ls-files crates/crysirror-artemis | grep -qiE '\.(pfs|ogg|ogv|png|ast|lua|ipt|iet|asb|ttf|mp4)$'`；αᶜ 只读证明两段式（路径清单前后 cmp + 无更新于标记，07.7）；`test_bindings_census_reports_used_surface` 的环境变量断言。

#### Scenario: 环境变量未设即报错

- Given 未设置 `ARTEMIS_CENSUS_GAME`
- When 调用清点入口
- Then 返回错误且文本含变量名 `ARTEMIS_CENSUS_GAME`，MUST NOT 输出空报告

#### Scenario: 真实目录分母与实测一致

- Given `ARTEMIS_CENSUS_GAME` 指向游戏根
- When 执行清点示例
- Then 报告 4 卷、13,003 唯一名、292 覆盖、4/4 pad 签名成立、3 个 `.asb` 解析，且游戏目录文件清单与时间戳不变

### Requirement: 参考出处与许可声明 [C61]

移植自 GARbro `ArcFormats/Artemis/ArcPFS.cs`（commit `b09ee4570ccb1daf6ac56710ee8934dc0b8baeb0`）与 VNTranslationTools `ArtemisAsbScript.cs`（commit `36fbe909d02f2e9bb187443e03e2df595f56bfec`）的读取规则 MUST 在对应源文件头部保留 MIT 声明与来源 commit，许可全文 MUST 留于源文件同目录的 `src/pfs.LICENSE`/`src/script.LICENSE`，`SOURCE_NOTES.md` MUST 记录两处出处、commit 与 pad = SHA-1(索引) 的实证。 锚：07.2 命令内建 `test -s crates/crysirror-artemis/src/pfs.LICENSE`；07.3 命令内建 `test -s crates/crysirror-artemis/src/script.LICENSE`；07.6 命令内建对 `SOURCE_NOTES.md` 两个 commit 的 `grep`。

#### Scenario: 出处可追溯

- Given 本域全部变更
- When 阅读 `pfs.rs`/`script.rs` 头部、两个 LICENSE 文件与 `SOURCE_NOTES.md`
- Then 能定位到两份参考源的确切 commit 与许可类型 MIT
