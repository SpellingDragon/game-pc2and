# srpgstudio-adapter Specification

## ADDED Requirements

### Requirement: `SDTS` 记录库读取（明文区） [C39]

适配器 MUST 解析 `SDTS` v1 头与记录库 `store := u32 count, count × {u32 name_len, UTF-16LE 名+NUL, u32 data_len, data}`，逐条走到下一库首 MUST 精确对齐；魔数非 `SDTS` 或版本非 1 MUST 具名失败。 锚：`srpg_sdts_walks_store_to_exact_end`、`srpg_sdts_bad_magic_or_version_rejected`（06.2）。

#### Scenario: 走库精确对齐

- Given 一个手工合成的 `SDTS` 文件：头 + 两条记录的库 + 一条记录的库
- When 执行 `read_store` 两次
- Then 两库各自走到末尾，第二库首偏移等于第一库末尾，记录名与写入一致

#### Scenario: 魔数或版本域外被拒

- Given 魔数为 `SDTQ` 的文件与版本为 2 的文件
- When 执行 `read_header`
- Then 两者皆返回错误并指出魔数或版本，MUST NOT 返回部分头 锚：`srpg_sdts_bad_magic_or_version_rejected`。

### Requirement: `SDTS` 分记录加密的三态处置 [C40]

每条记录 MUST 归入三态之一：明文区（`Plain`）、可解（`Encrypted` 且密钥派生已恢复）、证伪停点（派生不可静态恢复）；`read_record` MUST 只在解密成功时返回明文，证伪或未恢复时 MUST 返回具名错误 `sdts: bulk transform …`，MUST NOT 把密文当明文返回、MUST NOT 静默跳过。 锚：`srpg_sdts_reads_store_and_decrypts_record`、`srpg_sdts_falsified_key_reports_named_error`、`srpg_sdts_reopen_is_consistent`（06.2）。

#### Scenario: 合成密文解密为已知明文

- Given 测试按恢复算法加密已知明文生成的记录与对应 `KeySchedule`
- When 执行 `read_record`
- Then 返回字节与原明文逐字节相等 锚：`srpg_sdts_reads_store_and_decrypts_record`。

#### Scenario: 证伪停点具名失败

- Given 一条 `Encrypted` 记录与「证伪」状态的派生结果
- When 执行 `read_record`
- Then 返回具名错误并含 `falsified`，MUST NOT 返回密文字节 锚：`srpg_sdts_falsified_key_reports_named_error`。

#### Scenario: 重复读取一致

- Given 同一记录读取两次
- When 执行 `read_record`
- Then 两次结果逐字节相等 锚：`srpg_sdts_reopen_is_consistent`。

### Requirement: `SRTS` 媒体池与 `SDAT` [C41]

`Srts::parse` MUST 解析 `SRTS` v10 头与索引，`open_resource` MUST 按索引定位资源；索引语义未证字段 MUST 在 `docs/native-api/srpgstudio.md` 标 open；越界/截断 MUST 具名失败。`read_sdat` MUST 解析 `SDAT` + u32 版本 + 16 B 体并原样透传，魔数不符 MUST 具名失败。PNG/JPEG/Ogg 解码 MUST 经共享 `crysirror-image`/`crysirror-audio`，适配器内 MUST NOT 实现解码算法。 锚：`srpg_rts_index_locates_synthetic_resource`、`srpg_rts_decodes_png_via_shared_decoder`、`srpg_sdat_reads_digest_field`、`srpg_rts_truncated_index_rejected`（06.3）与 06.3 断言 `! grep -rlE '(^|[^_a-z])(symphonia|lewton|vorbis|ogg|png|jpeg_decoder|zune_jpeg|image)::' crates/crysirror-srpgstudio/src`。

#### Scenario: 索引定位合成资源

- Given 一个手工合成的 `SRTS`：头、表指针与两条资源（PNG 魔数与 `OggS`）
- When 执行 `parse` 后对两条执行 `open_resource`
- Then 返回的字节与写入一致，`MediaKind` 分别为 `Png` 与 `Ogg`

#### Scenario: 截断索引被拒

- Given 表指针超出文件长度的 `SRTS`
- When 执行 `parse`
- Then 返回错误并指出越界字段 锚：`srpg_rts_truncated_index_rejected`。

#### Scenario: PNG 经共享解码器成表面

- Given 一个手工合成的 2×2 PNG 资源
- When 执行共享解码
- Then 得到宽 2 高 2 的 `ImageSurface`，适配器源码内无解码器引用 锚：`srpg_rts_decodes_png_via_shared_decoder`。

### Requirement: JS 宿主复用共享 Boa 运行时 [C42]

适配器 MUST 在工作区钉死的 Boa（`boa_engine = "=0.20.0"`）上求值 255 个脚本单元，MUST NOT 引入第二套 JS 解释器；脚本源 MUST 自 UTF-16LE 原样解码并按库内定义序求值；预置 `sys_*`、`defineObject` 与 `root` MUST 先于游戏单元。 锚：`srpg_js_single_interpreter_only`、`srpg_js_loads_all_script_units_in_definition_order`、`srpg_js_reboot_reaches_same_global_state`（06.4）。

#### Scenario: 单元按定义序求值

- Given 一个手工合成库含三个脚本单元，各自追加全局计数
- When 执行 `load_store`
- Then `LoadReport.evaluated` 为 3，全局计数顺序与库内顺序一致 锚：`srpg_js_loads_all_script_units_in_definition_order`。

#### Scenario: 仅一套解释器

- Given 本域全部变更
- When 执行 `srpg_js_single_interpreter_only` 与 06.4 断言 `test "$(grep -c '^name = "boa_engine"' Cargo.lock)" = 1 && ! grep -qiE 'quickjs|rquickjs|v8|hermes|duktape|deno_core|jscript' crates/crysirror-srpgstudio/Cargo.toml`
- Then 工作区仅一版 `boa_engine`，适配器清单无其他 JS 引擎

#### Scenario: 重建到达同一全局状态

- Given 同一库与配置重建 `Js` 两次
- When 执行 `load_store`
- Then 两次的全局可枚举名集合相等 锚：`srpg_js_reboot_reaches_same_global_state`。

### Requirement: `root.*` 全量清单含未知分母 [C43]

`host_api::ROOT_MEMBERS` MUST 为 `MyScriptLib`/`IRootItem` 的每个声明成员维护一行（本游戏触达的 98 成员为下界（Ω 更正 2026-12-05：探针原计 101，其中 3 个匹配仅在注释文本，实际触达 98））；typelib `FUNCDESC` 总数未静态闭合前，清单 MUST 显式写 `denominator: unknown`；`HOOKS` MUST 列出 27 个 `ScriptCall_*`。 锚：`srpg_host_inventory_has_unique_ids`、`srpg_inventory_has_no_partial_rows`、`srpg_evidence_classes_are_listed_per_member`（06.5）。

#### Scenario: 清单覆盖触达成员且无重复

- Given 06.1 探针清点的 98 个 `root.*` 成员名（Ω 更正：3 个注释匹配不计）
- When 执行清单一致性测试
- Then 每个成员名在 `ROOT_MEMBERS` 中有唯一归属（`Handled`/`Open`/`OriginalNoop`），无遗漏、无重复 锚：`srpg_host_inventory_has_unique_ids`。

#### Scenario: 分母未知显式写出

- Given typelib `FUNCDESC` 总数尚未静态闭合
- When 阅读 `docs/native-api/srpgstudio.md` 的分母行
- Then 写有 `分母未知` 与下界 98，MUST NOT 写成全集 锚：06.5 断言 `grep -qE '分母未知|分母完整' docs/native-api/srpgstudio.md`。

### Requirement: 宿主 API 语义的三类证据分列 [C44]

每个 `root.*` 成员与 `ScriptCall_*` 钩子 MUST 逐条标注三类证据之一或多类——「文档承诺」（SRPG Studio 官方脚本文档）、「静态」（typelib `FUNCDESC`、脚本调用点、`.text` 调用形态的 RVA）、「推断」；文档承诺 MUST NOT 单独作为实现依据，静态证据未覆盖处 MUST 标 `Open`。 锚：`srpg_evidence_classes_are_listed_per_member`、`srpg_root_call_dispatches_listed_member`、`srpg_hook_call_round_trips_variants`（06.5）。

#### Scenario: 成员经 HostServices 作答

- Given `ROOT_MEMBERS` 中一条 `Handled` 成员
- When 以记录型 `HostServices` 替身执行 `call_root`
- Then 观察到对应共享服务请求一次，替身之外无副作用 锚：`srpg_root_call_dispatches_listed_member`。

#### Scenario: 钩子参数往返

- Given 27 个 `ScriptCall_*` 之一的参数形态（`IDispatch`/VARIANT 等价值）
- When 执行 `call_hook`
- Then 脚本侧收到的值与返回值与 Rust 侧逐项相等 锚：`srpg_hook_call_round_trips_variants`。

### Requirement: 未知调用可见失败 [C45]

未列入清单或标 `Open` 的 `root.*` 成员、`ScriptCall_*` 与事件命令类被调用时 MUST 具名失败并含调用名，MUST NOT 返回 `undefined`/空对象，MUST NOT 以返回错误的空回调冒充实现。 锚：`srpg_unlisted_root_member_fails_with_name`、`srpg_js_unknown_root_member_fails_visibly`、`srpg_js_root_minimal_set_answers_through_host_services`（06.4/06.5）。

#### Scenario: 未列入成员具名失败

- Given 脚本调用 `root.notARealMember()`
- When 执行 `call_root`
- Then 返回错误并含 `notARealMember`，不进入正常分派 锚：`srpg_unlisted_root_member_fails_with_name`。

#### Scenario: 最小集经宿主作答

- Given `root.*` 最小集（255 单元顶层触达的成员）
- When 脚本在顶层调用其中一员
- Then 经 `HostServices` 返回配置值而非占位值 锚：`srpg_js_root_minimal_set_answers_through_host_services`。

### Requirement: 静态分析边界与证伪停点 [C46]

本域 MUST 仅以静态读取 `game.exe` 与数据文件字节恢复密钥派生与索引语义；MUST NOT 执行、加载或仿真原始 EXE/DLL；密钥不可静态恢复时 MUST 写 `bulk:falsified` 并停在 ◉ 等 Ω 裁，MUST NOT 自行缩小 adopt 范围或转入动态分析【不可测裁决·流程与诚实性条款，执行靠派发白名单与 Ω 复验】。

#### Scenario: 证伪即停

- Given 静态分析判定密钥派生依赖运行期独有材料
- When 回收 06.2
- Then `docs/native-api/srpgstudio.md` 含 `bulk:falsified`，06.3–06.6 未启动【不可测裁决：由 Ω 复验台账与提交记录】。

### Requirement: 能力提取到共享 API [C47]

图像、文本、合成与音频机制 MUST 只经 `HostServices` 共享 API；共享 crate（含 `crysirror-script-js`）的 API 与实现 MUST 零改动；`crysirror-script-js` 公面不足时 MUST 记 ADR 0105 交 Ω 裁而非本域自改。 锚：共享 crate 零改动 `git rev-parse --verify -q upstream/main && test -z "$(git diff --name-only upstream/main..HEAD -- crates/crysirror-{core,runtime,text,lua,resource,image,audio,video,formats-arc,script-js})"`（06.2、06.4、06.5、06.6 与 αᶜ 命令内建）。

#### Scenario: 共享 crate 零改动

- Given 本域全部变更
- When 执行零改动断言
- Then 输出为空，`crysirror-script-js` 在断言面内

### Requirement: crate README 记录 adopt 模式与 ABI profile [C48]

`crates/crysirror-srpgstudio/README.md` MUST 记录：模式 `adopt`、入口点、ABI profile 标识（`srpg-exe-1.316`/`srpg-dts-v1`/`srpg-rts-v10`/`srpg-sdat-v0`/`srpg-script-store-v1`/`srpg-js-host`）、挂载、可写命名空间、编码策略、剩余限制与平台矩阵（每格区分 not connected / source implemented / release compiled / behavior observed）。 锚：`srpg_readme_records_adopt_mode_and_profile`（06.6）。

#### Scenario: README 含必需节

- Given 已写入的 crate README
- When 执行结构断言测试
- Then README 含 `adopt`、profile 标识、挂载、可写命名空间、编码策略、限制与平台矩阵七项

### Requirement: 行为验证、编译验证与实现证据分列 [C49]

`docs/native-api/srpgstudio.md` 与 `docs/validation/srpgstudio.md` MUST 把「源码已实现」「release 已编译」「行为已观察」三类证据分列陈述；行为证据 MUST 绑定命令与日期；未被样本游戏触达的清单条目 MUST 保持显式标注，MUST NOT 以编译通过代替行为验证【此子句为不可测裁决·诚实性条款，由 Ω 复验与独立审者核对】。 锚：06.6 断言 `grep -q '^## 实现' docs/validation/srpgstudio.md && grep -q '^## 编译' … && grep -q '^## 行为' … && grep -qE '20[0-9]{2}-[0-9]{2}-[0-9]{2}' docs/validation/srpgstudio.md` 与 `srpg_validation_doc_separates_evidence_classes`；宿主注册与索引行锚：06.6 断言 `grep -n "crysirror_srpgstudio::adapter::register" crates/crysirror-launch/src/core.rs && grep -n "srpgstudio::detect(dir, &names, &name)" crates/crysirror-launch/src/detect.rs && grep -qE '^\| SRPG Studio .*\[srpgstudio\]\(srpgstudio\.md\)' docs/native-api/README.md && grep -q '^## SRPG Studio' docs/NATIVE_ADAPTERS.md`。

#### Scenario: 未触达条目不以编译代替行为

- Given 样本游戏未触达的 `root.*` 声明成员
- When 阅读验证记录
- Then 该条目标注「源码已实现（或 Open）、合成 fixture 已验证、本游戏未触达」，MUST NOT 标注为行为已观察 锚：同上（06.6 文档断言与 `srpg_validation_doc_separates_evidence_classes`）；行为证据绑定由 Ω 复验逐条核对「未观察」标注。

### Requirement: 真实数据只读且不入仓 [C50]

清点工具 MUST 只读访问真实游戏目录，MUST 在 `SRPG_CENSUS_GAME` 未设时报错而非静默跳过；任何游戏数据、字体或 typelib 提取物 MUST NOT 入仓，测试 fixture MUST 为手工合成字节。 锚：`srpg_census_requires_game_dir_env`（06.2）与 06.2 断言 `! git -C /tmp/crysirror-dts ls-files crates/crysirror-srpgstudio | grep -qiE '\.(dts|rts|dat|evs|png|jpe?g|ogg|mp3|exe|dll|tlb)$'`。

#### Scenario: 环境变量未设即报错

- Given 未设置 `SRPG_CENSUS_GAME`
- When 执行 `census::require_game_dir`
- Then 返回错误且文本含变量名 `SRPG_CENSUS_GAME` 锚：`srpg_census_requires_game_dir_env`。

#### Scenario: 真实目录分母与实测一致且零写入

- Given `SRPG_CENSUS_GAME` 指向新说魔法少女游戏根
- When 执行清点示例
- Then 报告 274 条存储区记录、255 脚本单元、1,308 PNG、157 条 Ogg 音频流（文件内 1,424 个 `OggS` 页签名，非流数）、98 `root.*` 成员（Ω 更正：探针原计 101，其中 3 个匹配仅在注释）、27 钩子，且游戏目录文件清单前后一致 锚：αᶜ 命令核对 `sdts_store_records=274`、`sdts_js_units=255`、`rts_png=1308`、`rts_ogg=157`、`js_root_members_code=98`（原文命中 101，含 3 个注释名）、`js_hooks=27`，并以标记文件证明运行后游戏目录零写入。
