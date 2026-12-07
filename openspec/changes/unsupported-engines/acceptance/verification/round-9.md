# Verification round-9: unsupported-engines (r8 fixes confirmation)

verifier: 独立验证子代理（非实施者）：Qoder agent 只读执行命令与文件读取复核，未参与本变更任何实现与勾选；无本变更历史，仅据命令输出与文件内容
scope: 冻结包络 r9 的 a–h 八项不变量（r8 两条 blocker f/g 与五条观察的处置确认）
inputs: envelope-r9.md（全文）；changes/05-integration、06/07/08 域的 spec/tasks/design/proposal、acceptance/{closure,derived}.tsv；一级 tasks.md 与 design.md（D2）；validate.sh 各模式输出；tests/test_engine_onboarding.py 运行结果
not-given: round-1..round-8 报告正文（按包络排除；h 仅做结构标记核对）；CrySirror 仓内文件内容（仅作 CLOSURE_EXTRA_ROOTS 解析）；/tmp 叶实现工作树
envelope: openspec/changes/unsupported-engines/acceptance/verification/envelope-r9.md sha256=f99985e4e99af4bdc4828560a435060b5153c2bf4dfe1ce3bc3e747a24ae0b7d

commands:
```
bash validate.sh sub changes/05-integration                                  → exit 0（14 PASS / 0 FAIL）
bash validate.sh sub changes/06-srpgstudio-adapter                           → exit 0（14 PASS / 0 FAIL）
bash validate.sh sub changes/07-artemis-adapter                              → exit 0（14 PASS / 0 FAIL）
bash validate.sh sub changes/08-prison-adapter                               → exit 0（14 PASS / 0 FAIL）
bash validate.sh review .（cwd=变更根，即 <top>）                              → exit 0（122 PASS / 0 FAIL）
CLOSURE_EXTRA_ROOTS=/tmp/crysirror-aoi bash validate.sh closure changes/05-integration → exit 1（3 PASS / 8 FAIL，红集分类见 g）
python3 -m unittest tests.test_engine_onboarding                             → exit 1（Ran 10；failures=6, skipped=5）
```

## Invariant checks

**a PASS** — 07 spec.md:127 为「`docs/native-api/README.md` 的索引行 MUST 与 `artemis.md` 同步在场（手工同步——Ω 裁决 2026-12-05 晚…本域 ⊘ 改该工具）」；D2 design.md:26 同口径（手工同步 + ⊘ 改该工具）；07 design.md:12/:29 为「手工同步，Ω 更正 2026-12-05 晚」；07 tasks.md 07.6 行含「索引行**手工同步**…工具不在本域 T，⊘ 改」；07 proposal.md:7 的 T 裁决段含「T 裁决（Ω 2026-12-05 晚，实测）」。残文检查：`再生产出|停在 ◉|T 边界缺口|一并报 Ω` 在 spec 与 proposal 计数均为 0；精确短语 `MUST 由 \`tools/native_api_inventory.py\`` 无命中（grep exit 1）。四文件口径一致。

**b PASS** — changes/05-integration/tasks.md:3 的 05.1 为「Bishop/Aoi/SRPG Studio/Artemis/cabi 五引擎签名」；:5 的 05.3 验证为「≥ 5」；:10/:11/:12 的 05.8/05.9/05.10 验证命令分别含 `test_srpgstudio_apk_reaches_title`、`test_artemis_apk_reaches_title`、`test_prison_apk_reaches_title`。

**c PASS** — 05 spec.md:39 含五个具名 `test_{bishop,aoi,srpgstudio,artemis,prison}_apk_reaches_title`；closure.tsv 第 6–8 行为 05.8–05.10，各行 e2e_anchor 与 recovery_anchor 同名（srpgstudio/artemis/prison）；derived.tsv 仅 1 行实体锚（runtimeEvidence），`invalidated_by=test_runtime_evidence_hash_mismatch_rejected` 已在 tasks.md 声明、`rebuilt_by=test_bishop_apk_reaches_title` 已在 tasks/spec/closure 声明，无 `test_*` 通配；closure.tsv 无 `.md` entry_file 行（含 `.md` 字样行数 0）。

**d PASS** — 一级 tasks.md mermaid：W2（:11）「02.2-02.3 ∥ 03.2-03.3 ∥ 06.2-06.3 ∥ 07.2-07.3 ∥ 08.2-08.5」、W3（:12）「…06.4-06.6 ∥ 07.4-07.7 ∥ 08.6-08.10」、W4（:13）含「五份」、W5（:14）含「05.8-05.10」与「×5」；全文无 `06.x` 字面占位；W2 清单行（:39）以 `06.2–06.3/07.2–07.3/08.2–08.5` 定稿；W3 段含三行（:48/:49/:50）=`06.4–06.6`、`07.4–07.7`、`08.6–08.10`。

**e PASS** — changes/07-artemis-adapter/tasks.md 07.6 验证命令以 `grep -q '\[artemis\](artemis.md)' docs/native-api/README.md` 收尾（逐字命中）；changes/08-prison-adapter/tasks.md 08.10 以 `grep -q '\[prison\](prison.md)' docs/native-api/README.md` 收尾（逐字命中）。

**f PASS** — D2 design.md:26（07 行）NATIVE_ADAPTERS 为「Artemis 段」；:27（08 行）回引「`.tad` 契约已确证留档于 `changes/04-nekopack-adapter/`」；06 design.md:6 头字段范围 `0x00..0x11F`（含 `0x10A..=0x11F` 尾）与 06 proposal.md:13「头 `0x00..0x11F` 明文」一致。

**g PASS** — sub 05/06/07/08 均 exit 0；review exit 0；closure exit 1，8 条 FAIL 逐条分类全部属「实施待红」：
- `05.2 e2e_anchor 缺失 test_fork_integration_registers_all_adapters` → W4 fork 集成未实施；
- `05.2 failure_anchor 缺失 test_shared_crates_untouched` → 同上（W4）；
- `05.2 recovery_anchor 缺失 test_fork_integration_registers_all_adapters` → 同上（W4）；
- `05.4 / 05.5 / 05.8 / 05.9 / 05.10 e2e 未引用 entry_symbol stage_crysirror_game`（5 条）→ W5 真机测试桩未落地。
无 entry_file 类型/缺失红，无通配锚红；closure 的 3 条 PASS 为结构项（leaf_id 唯一、产品叶覆盖、derived 登记）。unittest 为首日红形态：Ran 10，failures=6、skipped=5，类名 `TestEngineOnboarding`，可见用例名 `test_detect_recognises_supported_engines` / `test_game_root_descends_to_engine_root` 未变，计数与包络预期逐数一致。

**h PASS** — acceptance/verification/round-8.md 存在（10652 B，Dec 5 18:54）；:63 `frontier:` 后 :64–:65 为两条 blocker（f/g）；:67 `## Observations` 下 :68–:73 为六个编号条目。按包络仅核对结构标记，未判内容。

frontier: 空
verdict: 放行（八项不变量全部成立）
observations: 本轮五条（2026-12-05 时点，下详）＋2026-12-06 验收模拟复核六至十条：五域 crate 252 例（40/29/65/56/62）全 test result: ok；pc2and discover 410 tests OK（13 skipped）；集成 workspace cargo check（tip 691147fe）exit 0；设备证据 bishop/artemis 绑定、aoi/srpgstudio/prison 未绑定
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed

## Observations

（2026-12-06 补记：一至五条为 r9 原文，逐条增「处置」行；六至十条为后续复核，不改一至五条结论。）

1. closure 的 8 条红与包络 g 项列举逐条对应（05.2 三锚 + 05.4/05.5/05.8–05.10 五条 e2e），未见额外红类；05.8–05.10 三行在 05 tasks/spec/closure 三处齐备且具名互同。
   处置：属 W4/W5 实施待红，随实施关闭；g 项按包络判 PASS，无需动作。
2. derived.tsv 唯一实体锚（runtimeEvidence）的 invalidated_by/rebuilt_by 两个符号均在域内声明处可查，无悬浮符号。
   处置：无动作。
3. unittest 六个 failure 全部落在 `test_detect_recognises_supported_engines`（五引擎子测试）与 `test_game_root_descends_to_engine_root`，skips=5 与首日红预期一致，未见用例改名或新增非预期失败。
   处置：随 D1 实现转绿；2026-12-06 复核该文件 10 例全 OK（skipped=5），关闭。
4. 07 spec.md:9/:75 的「MUST 由…」分别为 pad SHA-1 派生与清点器条款，与索引行再生禁令无涉；索引行再生与该工具修改的精确短语在 spec/proposal 均为 0 命中。
   处置：无动作（a 项凭据保持）。
5. h 项仅按包络做结构核对（frontier 两条与 observations 六条在场），round-8 正文内容未复核、未引用。
   处置：无动作。
6. 五域 crate 复核（2026-12-06 串行验收模拟）：bishop 40 / aoi 29 / srpgstudio 65 / artemis 56 / pasture 62 = 252 例，全部 `test result: ok`，无失败。
   处置：登记为 F 阶段全量门禁基线。
7. pc2and 全量：`python3 -m unittest discover -s tests` → 410 tests OK（13 skipped，设备门控未开）。
   处置：登记为 F2 门禁基线。
8. 集成：`cargo check --release --workspace`（tip `691147fe`）→ exit 0，`Finished … 12.23s`。
   处置：登记为 F2 门禁基线。
9. 真机证据：`validate.sh runtime-evidence` ×5 → bishop/artemis 绑定 PASS；aoi/srpgstudio/prison 未绑定（清理时重件被删），须 F 阶段重跑三台设备锚。r9 的 a–h 不依赖设备证据，结论不变。
   处置：转 F 阶段（重跑重绑），不回溯本轮。
10. 账务缺口（包络外）：主检出 `tests/test_engine_onboarding.py` 五个真机用例在 `PC2A_DEVICE_TEST` 门开时显式 `self.fail('真机锚尚未实现…')`，而 05.4/05.5/05.8–05.10 叶为 `[x]`；设备侧实证在 `dev-anchors` 工作树（ORCHESTRATION W5-D7），主检出未承接。
   处置：已记入 `acceptance/claims.tsv` C32–C36（state=pending）与验收模拟报告，转 F 阶段裁决；本轮不据此改判。
