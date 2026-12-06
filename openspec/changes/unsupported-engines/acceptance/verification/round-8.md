# Verification round-8: unsupported-engines (06/07/08 first semantic review)

verifier: Qoder 独立审者（非实施者：只读核对，未参与本变更任何实现与勾选；未读 r1–r7 报告，未采信任何转述结论）
scope: changes/06-srpgstudio-adapter/、changes/07-artemis-adapter/、changes/08-prison-adapter/ 六件套（proposal/design/tasks/spec/acceptance/{closure,derived}.tsv 全部）；一级 design.md D1/D2/D3 三域行；一级 tasks.md W2/W3/W5 相关行与 05.8–05.10；05-integration/tasks.md 05.8–05.10（连带其 spec/design/closure）
inputs: acceptance/verification/envelope-r8.md；上述文件；validate.sh `sub`/`closure`；tests/test_engine_onboarding.py；skills/pc2android/scripts/pc2android.py（仅签名/探测面）
not-given: r1–r7 报告正文（按包络排除，未读）；/tmp 各叶实现工作树（进行中，不作证据）；CrySirror 仓内文档与代码（包络排除）
envelope: openspec/changes/unsupported-engines/acceptance/verification/envelope-r8.md（冻结 R41）

commands:
```text
validate.sh sub changes/06-srpgstudio-adapter        exit 0（任务行存在/验证面/α⁺/α⁻/αᶜ 全 PASS）
validate.sh sub changes/07-artemis-adapter           exit 0（同上）
validate.sh sub changes/08-prison-adapter            exit 0（同上）
validate.sh closure changes/06-srpgstudio-adapter    exit 1（FAIL=20，分类外 FAIL=0；leaf_id 唯一、产品叶覆盖 5 PASS）
validate.sh closure changes/07-artemis-adapter       exit 1（FAIL=20，分类外 FAIL=0；覆盖 5 PASS）
validate.sh closure changes/08-prison-adapter        exit 1（FAIL=45，分类外 FAIL=0；覆盖 11 PASS）
diff <(grep '^\- α' tasks.md) <(grep '^\- α' design.md) ×3 域 ×3 锚 → 9 组全 0 差异
python 叶行测试名可解析性（逐叶命令名 vs 同行测试清单/design/closure）→ unresolved=[] / [] / []
python 锚名覆盖（α 名单 vs 各叶验证命令）→ 06 23/23、07 23/23、08 32/32 全部出现在命令中
grep -rn 'crysmirror-mobile\|crysirror-mobile' 06/07/08 + ../design.md + ../tasks.md → 三域与一级 0 命中（命中仅在 03/04 域）
grep -n '05\.8\|05\.9\|05\.10' changes/05-integration/tasks.md → exit 1（无命中；该文件仅 05.1–05.7）
grep -rn 'test_(srpgstudio|artemis|prison)_apk_reaches_title' openspec/changes/unsupported-engines → 仅 tasks.md:61–63（05 域 tasks/spec/closure 全无字面名）
grep 夹具特征 tests/test_engine_onboarding.py → :24 data.dts+runtime.rts；:25 root.pfs；:26 system/system.dat+pic/black.tad；:76–83 三名用例逐字存在
grep 05-integration/design.md:7 → SRPG/Artemis/Prison 三判据与夹具特征一致
```

## Invariant checks

### a 结构机判 — PASS（按包络 exclusions 收窄）
- `sub` 三域 exit 0/0/0（各 5 项 PASS）。
- `closure` 三域 exit 1/1/1：FAIL=20/20/45，且**分类外 FAIL=0**——全部是 `entry_file 缺失`、`e2e/failure/recovery_anchor 缺失`、08 `derived:textPool evidence_file 缺失`，即实现文件未落地（各域实现叶均 `- [ ]` 未启动；06 tasks.md:19 明写「实现文件落地前该检查为红属预期」）。结构检查 `leaf_id 唯一`、`产品叶覆盖 5/5/11` 均 PASS，closure.tsv 每行 e2e/failure/recovery 三态列全部在场。红集 ⊆ W3 未实施既有红，符合 exclusions。

### b 叶行三要素 — PASS
- 叶行数：06 5（06.2–06.6）、07 6（07.2–07.7）、08 12（08.1 `[x]` 已完成，未检 11；含 08.8.1–08.8.3）。python 核验：含「—— 验证：」缺失的叶行 0 条；全部形如 `- [ ] NN 产出 … —— 验证：…`，动词开头。
- 命令内测试名可解析：unresolved=0/0/0。06.2 等名单在本行「测试落 …」清单内逐字声明；07.4/07.5 的 bindings/vm 名在 design 三锚名单内；08 的 `test_rules_batch_a/b/c_replay_is_deterministic` 仅见于域 acceptance/closure.tsv recovery_anchor（同域可解析，测试文件由 `--test rules` 指定）。

### c 事实一致性 — PASS
- 06：SRPG Studio 1.316/SapphireSoft、id `srpgstudio`（proposal.md:12、design.md:11）；`SDTS` v1/`SRTS` v10、`system.dat` 16 B 摘要（proposal.md:13–14、spec.md:45）；分记录 CryptoAPI 且变换未定（proposal.md:13「密码、模式、密钥来源未定」、tasks.md:3 静态恢复条款）；Boa 钉版自建 Context 与 Ω B、两先例（design.md:20、spec.md:67、proposal.md:18）。
- 07：Rev.3083（iMel）、id `artemis`（proposal.md:12、design.md:12）；4 卷 658/2234/10111/292 = 13,003 唯一名（proposal.md:13、spec.md:175）；pad = SHA-1(index `[7,7+u32@3)`)（proposal.md:14、design.md:19、spec.md:9）；`.ipt` = Lua 5.1 源码（proposal.md:16、spec.md:31）；`.asb` 按 VNTranslationTools（MIT）规则（proposal.md:17、spec.md:33/179）。
- 08：id/crate `prison`、NekoPack 仅别名（proposal.md:12、spec.md:127）；逻辑移植 876 函数/294,086 B（proposal.md:13、design.md:18）；文本表 3,642 段/51,997 字不入仓、运行期只读重建 + SHA-256 身份（proposal.md:15–16、spec.md:51、design.md:27）；`system.dat` = 261×u32（proposal.md:16、spec.md:73）；`save.dat` 导入留 `Open`（`0xc4beca8`，ADR 0105；spec.md:73/91）；`.tad` = q 头 + PNG 串（proposal.md:17、spec.md:29）。
- 未发现 spec/design 与 proposal 现状事实相矛盾者（另见 Observations 第 5 条的范围表述差异，非包络事实项）。

### d adopt 契约不缩水 — PASS
- 未知分母显式：06 `denominator: unknown` + 101 为下界（design.md:23、spec.md:99–101）；07「未知分母」+ 原因（spec.md:73/87、design.md:21）。08 分母 = 模块×行为清单全量登记（spec.md:95、design.md:18/33），无样本子集措辞。
- 三域「样本子集」仅出现在禁止/否决语境（06 tasks.md:6、design.md:23「以 101 为全集——样本子集冒充全量（✗R29）」；07 design.md:21 替代方案否决；08 proposal.md:8「不缩小契约到样本游戏触达的子集」）。

### e 三锚 — PASS
- 三域 tasks.md 与 design.md 的 α⁺/α⁻/αᶜ 行逐字一致（9 组 diff 全 0 差异，含 αᶜ 命令整行）。
- α 名单自洽：06 23 名、07 23 名、08 32 名全部出现在本域至少一条叶验证命令中（missing=0）。

### f T 面归属 — FAIL
- 通过部分：三域均声明根 `Cargo.toml` members + `[workspace.dependencies]` 两行与 `Cargo.lock`（06 tasks.md:7、07 tasks.md:3、08 design.md:7 + tasks.md:16），`docs/NATIVE_ADAPTERS.md` 段与 launch 注册自含（core.rs/detect.rs/detect/<engine>.rs、launch Cargo.toml）均与一级 D2（design.md:25–27）一致；`crysmirror-mobile`/`crysirror-mobile` 在三域与一级 design/tasks 中 0 命中。
- 不成立部分（索引行）：`changes/07-artemis-adapter/specs/artemis-adapter/spec.md:127` 规定索引行「MUST 由 `tools/native_api_inventory.py` 再生产出，MUST NOT 手写追加生成物；该工具进入触碰集之前此子项停在 ◉」——与一级 D2 07 行「索引行**手工同步**——Ω 更正 2026-12-05 晚……⊘ 改该工具」（design.md:26）、07 design.md:29（Ω 裁决手工同步）、07 tasks.md:7（07.6「索引行手工同步；工具不在本域 T，⊘ 改」）直接冲突；07 proposal.md:7「在 Ω 修订 D2 07 行之前，07.6 的索引行子项停在 ◉」亦为更正前旧文。该 spec 条款照读将使 07.6 索引行不可交付，故 07 的索引归属/交付声明与 D2 不一致。

### g 05 接线名一致性 — FAIL
- 一级 tasks.md:61–63 三个测试名 `test_srpgstudio_apk_reaches_title`、`test_artemis_apk_reaches_title`、`test_prison_apk_reaches_title` 与 tests/test_engine_onboarding.py:76–83 用例逐字一致。
- 但 05-integration 域缺行：`changes/05-integration/tasks.md` 只有 05.1–05.7（共 16 行，`05.8|05.9|05.10` 0 命中）；`spec.md:39` 仅泛式 `test_<engine>_apk_reaches_title`，三字面名在整个 change 内只出现于一级 tasks.md:61–63；`acceptance/closure.tsv` 亦只登记 05.1/05.2/05.4/05.5/05.6。故「一级 05.8/05.9/05.10 测试名与 05-integration 域 tasks/spec 同名用例逐字一致」不成立。
- 判据↔夹具半通过：05 design.md:7 三判据（`data.dts`∧`runtime.rts` / `root.pfs*` / `system/system.dat`∧`pic/*.tad`）与夹具 tests:24–26 及包络括号特征一致；但 05 tasks.md:3（05.1）仍写「Bishop/Aoi 各条签名」，与一级 tasks.md:51 五引擎清单不符。

### h 运行非空转 — PASS
- 三域全部 `cargo test` 叶命令均带逐名 `grep -qE '^test NAME \.\.\. ok'`（06 5 叶、07 6 叶、08 11 未检叶）；08.8.1–08.8.3 另有 `--exact` + 逐名核对；无任何叶仅以 `cargo test <filter>` exit 0 充当验证。αᶜ 走 `cargo run` + `key=value` 断言，不属过滤运行。

frontier:
- blocker（f）：07 spec.md:127 / proposal.md:7 的「索引行须由生成器再生、子项停 ◉」与 D2/07 design/07 tasks 的 Ω 手工同步裁决冲突，须改 spec 与 proposal 段落后复审。
- blocker（g）：05-integration 域缺 05.8–05.10 三行，三个 `test_*_apk_reaches_title` 名未逐字落入域 tasks/spec（closure 亦缺行）；05.1 仍 Bishop/Aoi 两引擎签名，须补齐后复审。

verdict: 不放行——a–e、h 六项 PASS，f/g 两项 FAIL 各产出一条 blocker，按包络 stop 条入 frontier（本轮为 06/07/08 首次语义审查，缺陷即修后另开 r9 复审）

## Observations
1. 一级 tasks.md W2 段（tasks.md:39）仍为占位行「叶号、产出与验证命令……定稿（Ω 追加）」，而三域叶已定稿并通过 ⚙sub；W3 段（tasks.md:44–47）只有 02/03 行，无 06/07/08 行，与 mermaid W3 节点（tasks.md:12）及 D3 波次表不一致。W5 mermaid 节点（tasks.md:14）仍写「05.4–05.5 ×2」，与 W5 清单含 05.8–05.10（tasks.md:61–63）不符。
2. 07.6 与 08.10 的验证命令均未断言 `docs/native-api/README.md` 索引行（06.6 有 `grep -qE '^\| SRPG Studio .*\[srpgstudio\]'`）；索引行是 07/08 的任务书产出，却无可执行验证锚。
3. 05-integration/design.md:7 判据注「判据待各域 W0 探针回报后定稿」已过期（06.1/07.1/08.1 均 `[x]`）。
4. D2 陈旧标签：07 行 NATIVE_ADAPTERS「pfs 段」vs 域文件「Artemis 段」；08 行引 `changes/04-prison-adapter/`，实际目录为 `changes/04-nekopack-adapter/`。无归属冲突，建议随 Ω 回收时勘误。
5. 06 design.md:6 写 `SDTS` 头字段范围 `0x08..0xEF`，proposal.md:13 记明文头 `0x00..0x11F`、候选组 `0x1C..=0xA4`；非包络事实项（包络只钉 SDTS/SRTS v10 与 16 B 摘要），但实施前宜统一。
6. ❓ 08.8.1–08.8.3 使用 `cargo test -- --exact A B C`（多过滤名）；若 libtest 不支持多过滤名，命令将可见失败（逐名 grep 可捕获空跑），形态宜在实施时实证。
