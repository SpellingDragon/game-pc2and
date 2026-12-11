# Verification round-2: unsupported-engines（契约与验收锚）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，仅读文件与运行只读命令）
scope: 包络 r2 的不变量 Ⅲ/Ⅳ/Ⅴ
inputs: acceptance/verification/envelope-r2.md（全文）, changes/02-bishop-adapter/tasks.md（全文）, changes/03-aoi-adapter/tasks.md（全文）, changes/02-bishop-adapter/specs/bishop-adapter/spec.md（grep MUST 行与标题）, changes/03-aoi-adapter/specs/aoi-adapter/spec.md（grep MUST 行与标题）, /Users/pengweiye/Documents/codes/crysirror/docs/ENGINE_ONBOARDING.md（L61–131）；未读 design.md/proposal.md/acceptance tsv/tests/test_engine_onboarding.py/一级 tasks.md（三条不变量不涉及）
not-given: 未获得 Ω 的自审结论与 r1 审者的任何产出；未被告知预期 verdict
envelope: acceptance/verification/envelope-r2.md

commands:
- bash $V sub openspec/changes/unsupported-engines/changes/02-bishop-adapter → exit 0
- bash $V sub openspec/changes/unsupported-engines/changes/03-aoi-adapter → exit 0
- grep -cE "MUST" …/02-bishop-adapter/specs/bishop-adapter/spec.md → 9 行, exit 0
- grep -cE "MUST" …/03-aoi-adapter/specs/aoi-adapter/spec.md → 15 行, exit 0

## Invariant checks
### Ⅲ FAIL（映射依据＝tasks.md 的「—— 验证：」命令文本与具名测试名；两 crate 与 docs/native-api/*.md 均未落地，`ls` exit 1，故未读测试体）。B＝02-bishop-adapter/specs/bishop-adapter/spec.md；A＝03-aoi-adapter/specs/aoi-adapter/spec.md。已有锚者不列。
- B:7「索引 MUST 以有界读取…MUST NOT 整文件读入」「条目身份 MUST 按路径分配」——02.2 三测名（v3 尾条目/截断索引/reopen）无一涉及；02.1 grep 亦不涉。
- B:29「`decode_gsa` MUST 覆盖 BGR24 与 BGRA32 两型」「`BSS-Composition` MUST 可拆分为逐层可解码的区间」——02.3 三测名全为 bsg；02.6 layout 无具名测试。
- B:51「方言 MUST 取自 profile 常数」「预算耗尽 MUST 返回让出而非无限执行」——02.4 三测名无方言/预算项。
- B:73「证据不可得时 MUST 逐项标明「推断」并…写明「分母未知」」「未实现者 MUST…登记于 `SATD.md`，MUST NOT 以 `Partial` 状态进入派发」——02.1 验证仅 `grep -q 'BSXScript 3.3'`；02.5 验证仅跑 unlisted 一测，无 SATD.md/Partial 锚。
- B:95「未知归档 profile…MUST 以具名错误失败」——02.2 无 profile 拒绝具名测试（仅 truncated index）。
- B:105「GSA 分部叠加与图层合成 MUST 走共享合成能力」「共享公面存在缺口时 MUST 先按 ADR 0105 登记…MUST NOT 在本域内修改共享 crate 公面」——αᶜ grep 只证消费，无零改动/登记锚。
- B:121「`crates/crysirror-bishop/README.md` MUST 在实现开始前写定 adopt 模式…平台矩阵每格 MUST 取…四态之一」——02.6 验证为 factory 注册测试，无 README 锚（对照 aoi 有 test_readme_records_adopt_mode_and_profile）。
- B:131「实现、编译、行为三类证据 MUST 分开陈述…MUST NOT 以编译通过、单测通过或注册成功声称样本游戏行为已验证」——tasks.md 全文无对应命令/测试。
- B:147「02.1 探针 MUST 只做静态分析；证伪…MUST 停下并回报」——流程性约束，无 exit 0 锚（02.1 验证不检此项；是否豁免流程句请 Ω 裁决，本审按字面列出）。
- A:19「Then 返回错误并指出归档名与条目名，MUST NOT 返回截断内容」——03.2 唯一具名测试为正向 test_mount_archives_lists_all_vfs_entries；α⁻ 的 test_corrupt_box_index_rejected 属 BOX8。
- A:39/A:57「未知的 IPH 子类型 MUST 可见失败」「MUST NOT 返回空图像」——03.3 唯一具名测试为正向 test_load_image_decodes_iph_to_surface；α⁻ 未列此项。
- A:61「`open_audio` MUST 经共享 `aoi/aog` 去除 44 字节…MUST NOT 在适配器内实现音频解码」——tasks.md 无任何具名测试/命令涉 open_audio/AOG。
- A:105「通用图像、文本、合成与音频机制 MUST 只经 `HostServices` 共享 API 调用…共享 crate 的 API 与实现 MUST 零改动」——03.5 验证为 inventory 测试；αᶜ 为 census 运行；无零改动/无第二套实现锚。
- A:131/A:137「…MUST 把「源码已实现」「release 已编译」「行为已观察」三类证据分列陈述」「MUST NOT 以编译通过代替行为验证」——tasks.md 无对应命令/测试。
- A:141/A:147「MUST 在环境变量未设时报错而非静默跳过」「进程以非零退出并提示设置该变量」——无具名测试；αᶜ 只跑正向真实目录。
### Ⅳ FAIL（仅 bishop 02.1 一叶；其余 11 叶齐）
- 编号：02.1–02.6、03.1–03.6 全在。动词开头：02.1「清点」、其余「产出」。关键约束与「—— 验证：」：12 叶全含。
- 02.1 验证命令＝`cd …/crysirror && test -s docs/native-api/bishop.md && grep -q 'BSXScript 3.3' …`——可 exit 0 判定，但**未点名任何测试**（文档型叶，锚为文件存在＋内容 grep；是否算「点名」请 Ω 裁决，本审按包络字面记缺）。
- 02.2–02.6：每叶点名一个精确 Rust 测试名（bishop_bsa_v3_index_reads_tail_entry 等），`&&` 链可 exit 0 判定。
- 03.1–03.6：每叶点名一个精确 Rust 测试名（test_census_reads_synthetic_vfs_and_box 等），PASS。
### Ⅴ PASS（对照 docs/ENGINE_ONBOARDING.md L61–131；五项逐核，无缺项）
- 全量清单含未知分母（源 L86–93、L115）：B:73（API 全量含未触达者；证据不可得标「推断」并写「分母未知」）✓；A:77（含 no-op/已实现/未支持/未知分母）✓。
- 每个 syscall 完整原生契约后才进正常派发（源 L95–96）：B:73 ✓；A:77＋A:95 ✓。
- 能力提取到共享 API、⊘ 私有（源 L81–83）：B:105 ✓；A:105 ✓。
- crate README 记录模式与 ABI profile：B:121（adopt 模式＋profile 表＋四态平台矩阵）✓；A:121 ✓。
- 未知操作码可见失败（源 L92、L119–121）：B:93–95（未列入 API/未知脚本块/归档 profile/图片模式具名失败）✓；A:85–89（携 PC 字节偏移，MUST NOT 当作 no-op）✓。
- 注：bishop spec 无「操作码清单」字样——其脚本运行于共享 `crysirror_lua`（B:51），指令集归共享前端；按「操作码/syscall」择一适用判覆盖，归属未明写处入 Observations。

frontier: 3 条
- Ⅲ｜02-bishop-adapter/specs/bishop-adapter/spec.md:7｜最小反例：「索引 MUST 以有界读取…MUST NOT 整文件读入」——tasks.md 全部验证命令与 10 个具名测试名无一指向有界读；同类合并 B:29/51/73/95/105/121/131/147（明细见 Ⅲ）。缺锚即 blocker（✗R36）。
- Ⅲ｜03-aoi-adapter/specs/aoi-adapter/spec.md:61｜最小反例：「`open_audio` MUST 经共享 `aoi/aog`…」——tasks.md 无任何具名测试或命令涉 open_audio/AOG；同类合并 A:19/39/57/105/131/137/141/147。缺锚即 blocker（✗R36）。
- Ⅳ｜02-bishop-adapter/tasks.md:3｜最小反例：02.1 验证为 `test -s … && grep -q …`，未点名测试（包络 Ⅳ 字面要求）；文档型叶是否豁免待 Ω 裁决，裁决前按缺计。

## Observations
- cargo test 过滤语义：`cargo test -p X --release <名>` 在该测试名不存在时仍 exit 0（推断，未实测——两 crate 未落地）；12 叶验证命令均可「空转绿」。建议 apply 阶段验收加 `-- --exact` 或断言 `1 passed`，并在 closure 检查锚名存在。归属：closure 检查/apply 验收口径（Ω、r1）。
- bishop 每叶列 3 个具名测试而验证命令只跑 1 个；α⁻ 行列 5 个负锚只验证 1 个（aoi α⁻ 三条全跑）。bishop_bsg_decode_is_deterministic、bishop_invalid_config_is_rejected 等不在任何命令中。归属：02 域 tasks.md（Ω）。
- aoi 全部验证命令无 `cd <crysirror>` 前缀，exit 取决于 cwd（bishop 有前缀）。归属：03 域 tasks.md（Ω）。
- aoi αᶜ 硬编码 `$HOME/Downloads/巢作龙/解压` 真实游戏目录，他机必红。归属：03 域（Ω），宜标注本机专用或补合成 fixture 路径。
- bishop spec 未明写「操作码清单归属共享 crysirror_lua」；ENGINE_ONBOARDING L86 要求 opcode IDs/subselectors 清单，建议 B:51/B:73 补一句指向 crysirror-lua profile 文档。归属：02 域 spec（Ω）。
- 流程性 MUST（B:147 静态分析/停下回报；03.1「分母超限停在 ◉」）本质无 exit 0 锚；若 Ω 裁决豁免，宜在 R36 口径明写「流程句不要求锚」，否则每轮复现。归属：openspec-multilevel-planning 规则（Ω）。

verdict: 不放行——Ⅲ 两域合计 14 组 MUST 句无验证锚（含 README、证据分列、零改动三项硬要求无锚）；Ⅳ 02.1 未点名测试；Ⅴ 通过。
