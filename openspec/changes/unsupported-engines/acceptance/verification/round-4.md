# Verification round-4: unsupported-engines（契约与验收锚复审）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，未读其它轮次报告）
scope: 包络 r4 的不变量 Ⅲ′/Ⅳ′/Ⅴ′
inputs: envelope-r4.md；02/03 各自 specs 下各 capability 的 spec.md（MUST 行）、tasks.md（全文）、design.md（仅锚名抽取）；一级 ORCHESTRATION.md L11（凭据条目）；crysirror docs/ENGINE_ONBOARDING.md L44–132；closure.tsv 仅做锚名计数
not-given: 未获得 Ω 的自审结论与其它审者结论；未被告知预期 verdict
envelope: acceptance/verification/envelope-r4.md

commands:
- bash validate.sh sub changes/02-bishop-adapter → exit 0
- bash validate.sh sub changes/03-aoi-adapter → exit 0
- grep -cE "MUST" 02 spec.md → 9，exit 0
- grep -cE "MUST" 03 spec.md → 15，exit 0
- 探针1（Ⅳ′/Ⅴ′-3）：缺 upstream/main 的仓内 test -z "$(git diff --name-only upstream/main..HEAD -- docs)" → exit 0（底层 git diff exit 128）
- 探针1b：git -C crysirror rev-parse --verify -q upstream/main → exit 0（该检出内引用存在）
- 探针2（Ⅳ′）：rustc --test 临时二进制 `--exact a_exists missing_named_test` → exit 0，输出 `test result: ok. 1 passed`；`--exact missing_named_test` → exit 0（0 passed）
- spec→tasks 锚名逐个 grep -c（02：13 名；03：5 名）→ 全部 ≥1，exit 0
- 叶行逐行判据脚本（02 六叶 / 03 六叶）→ cd=1、验证=1、Rust 叶 ok=1 zero=1，exit 0

## Invariant checks
### Ⅲ′ PASS
- bishop：MUST 行 7/29/51/73/95/105/121/131/147 共 9 行，逐行有锚。具名测试 13 个在 tasks.md 全部出现（L4/L5/L6/L7/L8/L13/L14）；文档断言在 tasks L3（`分母未知`、`! grep 'Partial'`、`grep -qi adopt`）与 L8（三类证据三标题）；共享 crate 零改动命令在 tasks L4/L8/L15。L147 为【不可测裁决】，条款内容=只做静态分析/停下回报/不自缩范围，属流程条款，与 ENGINE_ONBOARDING L128–131 相符。
- aoi：MUST 行 7/19/23/39/57/61/77/89/95/105/121/131/137/141/147 共 15 行，逐行有锚。无尾注 6 行的锚：L7→tasks L4 `test_mount_archives_lists_all_vfs_entries`；L23→tasks L14 `test_corrupt_box_index_rejected`（+L3 `test_census_reads_synthetic_vfs_and_box`）；L77→tasks L6 `test_machine_reaches_first_wait_from_synthetic_script`、L7 `test_syscall_inventory_covers_all_profile_entries`；L89→tasks L14 `test_unknown_opcode_fails_with_pc`；L95→tasks L14 `test_unimplemented_syscall_fails_visibly`；L121→tasks L8 `test_readme_records_adopt_mode_and_profile`。aoi spec 内「不可测裁决」0 处；tasks L3 的裁决标注仅用于流程条款「分母超限即停」。
- 缺锚清单：空。不可测裁决误用：无。

### Ⅳ′ PASS
- 02 六叶（tasks L3–L8）与 03 六叶（tasks L3–L8）均含 `cd /tmp/crysirror-<engine>`；Rust 叶 11 条（02.2–02.6、03.1–03.6）均含 `grep -q 'test result: ok'` 与 `! grep -q ' 0 passed'`。
- 02.1（tasks L3）为具名断言命令：`test -s` + `grep -q 'BSXScript 3.3'` + `分母未知` + `crysirror-lua` + `! grep 'Partial'` + `grep -qi adopt README`，可 exit 0 判定。
- 03 过滤形态为 `--exact <多名>`；02 为文件目标 `--test <file>`。

### Ⅴ′ PASS
1. 清单含未知分母：02 tasks L3 `grep -q '分母未知' docs/native-api/bishop.md`；03 tasks L7 `test_syscall_inventory_covers_all_profile_entries`（03.1 正文「未知项显式写未知」，无 grep）。
2. 完整契约后进派发：02 tasks L3 `! grep -q 'Partial'`、L7 `bishop_inventory_has_no_partial_rows`/`bishop_open_api_is_registered_in_satd`；03 tasks L7 `test_syscall_inventory_covers_all_profile_entries`、L14 `test_unimplemented_syscall_fails_visibly`。
3. 能力入共享 API 且零改动断言：02 tasks L4/L8/L15 `test -z "$(git diff --name-only upstream/main..HEAD -- crates/crysirror-{core,…,formats-arc})"`，消费者锚 L15（FormatRegistry/DecoderRegistry/crysirror_lua::）；03 tasks L4/L7/L15 同命令，消费者锚 L15（adapter::register、无自有解码器 grep）。
4. README 记录模式：02 tasks L3 `grep -qi 'adopt'`、L8 `bishop_readme_records_adopt_mode_and_profile`/`bishop_platform_matrix_uses_four_states`；03 tasks L8 `test_readme_records_adopt_mode_and_profile`。
5. 未知操作可见失败：02 tasks L4 `bishop_unknown_archive_profile_rejected`、L5 `bishop_unknown_bsg_mode_fails_visibly`、L6 `bishop_unsupported_bsx_profile_fails`、L7 `bishop_unlisted_native_call_fails_with_name`；03 tasks L4 `test_truncated_vfs_entry_reports_names`、L5 `test_unknown_iph_subtype_fails_visibly`、L14 `test_unknown_opcode_fails_with_pc`/`test_corrupt_box_index_rejected`/`test_unimplemented_syscall_fails_visibly`。

frontier: 空

## Observations
- O1（建议派发前裁决）03 环境变量名自相矛盾：spec L145/L151「Given `AOI_CENSUS_GAME`」，spec L147 锚注却断言错误文本含 `PC2A_AOI_GAME_DIR`；tasks L3 与 design L16 用 `AOI_CENSUS_GAME`，tasks L15（αᶜ 命令取值）与 design L37 用 `PC2A_AOI_GAME_DIR`。按 Scenario 实现则锚红，按锚实现则违 Given；αᶜ 命令在他机可能因变量名不同而假红。
- O2 具名测试缺失不红（实测）：03 `--exact A B C` 中任一名字不存在仍 `ok. N passed` exit 0（探针2）；02 文件目标同理（文件内少一个具名测试仍绿）。closure.tsv 未收录部分 r2 补锚名（`bishop_bsa_index_read_is_bounded`、`test_unknown_iph_subtype_fails_visibly` 计数 0）。负锚（Ⅴ′-5）缺失无任何 exit 0 命令可暴露；建议每名加 `grep -qE "^test <名> \.\.\. ok$" <log>`。
- O3 零改动断言存在空转路径（实测，探针1）：base 引用不存在时 `git diff` exit 128 但 `test -z "$(...)"` exit 0（stderr 未捕获）。crysirror 检出内 `upstream/main` 存在，预期配置下非空转；worktree 若来自无 upstream 远端的克隆则失效。建议前置 `git rev-parse --verify -q upstream/main`。
- O4 尾注位置陈述与 tasks 不符（锚本身在场）：03 spec L105 称「03.2/03.3/03.5 命令内建」，tasks L5（03.3）无 test -z，仅 L4/L7/L15 有；02 spec L105 称「各叶验证命令内建」，实际仅 02.2/02.6（tasks L4/L8）与 L15 有。累计 diff 使末叶仍可兜底。
- O5 多子句句仅部分子句有锚：02 spec L131、03 spec L131/L137 的「未观察」标注、绑定命令/日期/二进制身份、不以编译代行为验证，尾注写「由 Ω 复验逐条核对」——未带不可测裁决标签，也无 exit 0 锚（`grep -q '未观察'` 可测而未设）。03 spec L141「MUST NOT 入仓」「fixture 手工合成」仅环境变量测试在锚。03 spec L23 正向子句（XOR 0x5F→AOIEV8、24 字节索引项）无专属具名测试，仅负向 `test_corrupt_box_index_rejected` 与清点级 `test_census_reads_synthetic_vfs_and_box`。句级有锚，故不入 blocker。
- O6 02 spec L73「分母未知」为条件义务（证据不可得时），tasks L3 的 `grep -q '分母未知'` 为无条件——若静态清点得到完整分母则 02.1 假红。
- O7 design.md 三锚节与 tasks 锚名未同步：02 design 缺 9 个 tasks 内测试名（含 r2 补锚 `bishop_bsa_entry_identity_is_path_scoped`、`bishop_bss_composition_splits_into_layer_spans`、`bishop_dialect_comes_from_profile_constant`、`bishop_open_api_is_registered_in_satd`）；03 design 缺 `test_census_reads_synthetic_vfs_and_box`。

verdict: 放行（frontier 空；O1 为派发前应裁决的契约内矛盾，O2/O3 为锚强度缺口，均不触发包络 stop 条件）
