# Verification round-1: unsupported-engines（结构与范围）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，仅读文件与运行只读命令）
scope: 包络 r1 的不变量 Ⅰ/Ⅱ/Ⅵ
inputs: acceptance/verification/envelope-r1.md, design.md（L1–48 及 grep 行 57）, proposal.md（仅 grep 命中行）, tasks.md（仅 grep 命中行）, ORCHESTRATION.md（仅 grep 命中行）, README.md（仅 grep 命中行）, acceptance/DOD.md（仅 grep 命中行）, acceptance/red/day1-engine-onboarding.log, changes/02-bishop-adapter/proposal.md（L3–16）, changes/03-aoi-adapter/proposal.md（L3–9）, changes/05-integration/proposal.md（L3–10）, changes/05-integration/design.md（L28）, tests/test_engine_onboarding.py（仅 def/skip 行）, 02/03/05 与一级 spec、tasks、tsv（仅 grep）
not-given: 未获得 Ω 的自审结论与上一任审者的任何产出；未被告知预期 verdict；同目录 round-2.md / envelope-r2.md 未读
envelope: acceptance/verification/envelope-r1.md

commands:
- bash $V top openspec/changes/unsupported-engines → 8 PASS（proposal/design/tasks/orchestration-spec/D2/D3/D4/D5）→ exit 0
- bash $V orch openspec/changes/unsupported-engines → 8 PASS（mermaid图/头部三行×3/ORCHESTRATION.md/金字塔四层序/F1收尾任务/一级纯编排）→ exit 0
- bash $V review openspec/changes/unsupported-engines → top 8 + orch 8 + review:scenario×5 PASS → exit 0
- bash $V sub …/changes/02-bishop-adapter → 14 PASS → exit 0
- bash $V sub …/changes/03-aoi-adapter → 14 PASS → exit 0
- bash $V sub …/changes/05-integration → 14 PASS → exit 0
- python3 -m unittest tests.test_engine_onboarding → exit 1（Ran 7 tests，FAILED (failures=3, skipped=2)）
- diff <(norm 首日红日志) <(norm 当前输出)（归一化临时目录名与耗时）→ exit 0
- git check-ignore -v acceptance/red/day1-engine-onboarding.log → exit 1（未被忽略）；git ls-files --error-unmatch 同文件 → 未跟踪
- grep -rniE "unity|cabi|nekopack"（一级 + 02/03/05，全文件类型，排除 verification/ 与 04）→ md 27 行逐条判读；非 md 文件 0 命中 → exit 1

## Invariant checks
### Ⅰ FAIL —— cabi/04 停用后三域口径残留（同根因一条，见 frontier 1）
- 成立部分：一级与 02/03/05 的 spec、tasks 叶行、tsv/yaml 锚零命中；ORCHESTRATION.md mermaid 无 Unity/cabi/04 节点；proposal.md 9 行、ORCHESTRATION.md 8 行、DOD.md:27、tasks.md:28/:61、design.md:5/:14 均为「移出/证据」身份。
- 反例（锚）：changes/05-integration/design.md:28 —— αᶜ 消费者锚的冻结验证命令 pattern 含 `crysirror_nekopack::adapter::register`，与 bishop/aoi 并列为应检出的注册行；同行正文却写「含两份 `adapter::register`」。
- 反例（T 行）：design.md:22 —— D2 的 05 行「依赖：02–04 的接口面」「禁止：越域改 02–04 内部实现」，把已停用的 04 当作在范围依赖；与 changes/05-integration/proposal.md:5「02/03 两个」、:8「不改 02–03 域」相左。
- 同根因变体：changes/02-bishop-adapter/proposal.md:6「三份上游 PR」、:8「另两域（`crysirror-aoi`、`crysirror-nekopack`）」；changes/03-aoi-adapter/proposal.md:7「与另两域」、:8「另两域（…`crysirror-nekopack`）」「三适配器」。
- 同根因变体（证据描述失实）：design.md:57 称首日红日志「含 cabi 第三条」；在档日志只有 bishop/aoi 两个 subTest，无 cabi 条目。
- 同根因变体（声明文件，README 不在包络点名的四件套+域文件内）：README.md:3「Support Bishop, Aoi/AGS and NekoPack games through CrySirror adopt-mode adapters」把 NekoPack 列为承接目标。
### Ⅱ FAIL —— 两指定源（D2 与各域 proposal「接口面」）不同步（见 frontier 2）
- 成立部分（以 D2 三行 design.md:20–22 为准）：02∩03 = launch `{Cargo.toml,src/core.rs,src/detect.rs}`、`docs/native-api/README.md`、`docs/NATIVE_ADAPTERS.md`、根 `Cargo.toml`（+ `Cargo.lock`，design.md:24），全部落在包络的 PR 级共享面清单内，且为各追加自己行的形态（`src/detect/bishop.rs` 与 `src/detect/aoi.rs` 为各自新文件；register 行、`mod <engine>;` 行、members 行、各自段）；05 的 T 全在 game-pc2and → 05∩02 = 05∩03 = ∅。
- 反例（归属冲突）：design.md:20 把 `crates/crysirror-launch/src/detect/bishop.rs` 列入 02 的 T；changes/02-bishop-adapter/proposal.md:6 却写「供 05 的 `detect/bishop.rs`」；而 05 的 T（design.md:22、changes/05-integration/proposal.md:7）不含任何 CrySirror launch 文件。该文件不在包络的 PR 级共享面清单（launch 三文件）内，按 proposal 读法 05 会越出 game-pc2and 边界写它。
- 反例（接口面欠列）：changes/02-bishop-adapter/proposal.md:7 的 T 只列 `crates/crysirror-bishop/**` + `docs/native-api/bishop.md`；launch 三文件、`NATIVE_ADAPTERS.md` 段、`docs/validation/bishop.md` 只出现在 :12–14 的【已裁·入 T】条目，未并入接口面行（03 的 proposal:7 已并入）。
- 变体（⚠️ 措辞级）：changes/05-integration/proposal.md:7 把「fork `main` 集成分支（合入两份适配器分支，消解 `launch` 相邻行冲突）」列入接口面；design.md:22 的 05 行 T 无 fork main，design.md:24 与 D4（:42）写相邻行冲突由 Ω 顺序 rebase 消解。按前者读法，05 对共享面的写入是冲突消解而非「只追加自己的行」。
- 变体（轻）：design.md:20 的 02 行写根 `Cargo.toml`「members 一行」，design.md:24、:42、02 proposal:12、03 proposal:7 均为 members + `[workspace.dependencies]` 两行。
### Ⅵ PASS
- 当前运行：exit 1，进度行 `ssFF.F..`，`Ran 7 tests`，`FAILED (failures=3, skipped=2)`；FAIL 恰为 test_detect_recognises_two_engines（subTest engine='bishop'、engine='aoi'，断言 `detect_engine` 返回 `unknown`）与 test_game_root_descends_to_engine_root（断言 `game_root` 下探）—— 均为识别/下探类；其余 2 过、2 Skip（真机门 `PC2A_DEVICE_TEST`）。
- 在档：acceptance/red/day1-engine-onboarding.log 共 35 行；与当前输出归一化 diff（临时目录名、耗时）exit 0，失败集逐条一致；日志 traceback 行号（测试文件 :45、:54）与当前 tests/test_engine_onboarding.py 相符。
- 旁证：日志 mtime 2026-12-05 05:02:42 晚于测试文件 mtime 05:02:41 一秒，为当前测试文件的忠实采集；ORCHESTRATION.md:34「3 红 / 2 Skip」与实测一致。
- 附注：design.md:57 对该日志「含 cabi 第三条」的描述与在档内容不符（归 frontier 1 根因，不影响本条「与当前失败集一致」的判定）；日志文件当前未跟踪、未被忽略。

frontier: 2 条
1. Ⅰ + changes/05-integration/design.md:28 —— 最小反例：αᶜ 锚的冻结验证命令 pattern 仍枚举 `crysirror_nekopack::adapter::register`；同根因变体 design.md:22（05 行依赖「02–04」）、design.md:57（称日志含 cabi 条目）、02 proposal:6/:8、03 proposal:7/:8、README.md:3。为 blocker：锚与 T 行是 r2 锚映射和 05 执行者的直接输入，停用域仍以在范围身份进入验证命令与依赖列，执行者会按三域契约产出。
2. Ⅱ + changes/02-bishop-adapter/proposal.md:6 对 design.md:20 —— 最小反例：`crates/crysirror-launch/src/detect/bishop.rs` 的归属两源相左（D2 归 02；02 proposal 称「供 05 的」），且 05 proposal:7 多列 fork main/冲突消解而 D2 05 行无此 T。为 blocker：不变量明文以两源为 T 的出处，源间不一致则触碰集无法唯一确定；按 proposal 读法 05 会写非共享清单内的 launch 文件，破坏「05 只触 game-pc2and」与「只追加自己的行」。

## Observations
- 归 Ω：acceptance/red/day1-engine-onboarding.log 当前 `??` 未跟踪（check-ignore exit 1，未被忽略）；「在档」目前只靠工作区文件存在，需随变更入库才持久。
- 归 r2：changes/05-integration/design.md:28 的 αᶜ 验证命令是三候选 alternation 的 grep，任一命中即 exit 0，无法区分正文所称「两份」与三份；修正 Ⅰ 时应一并使断言形态与正文一致。
- 归 r2：03 proposal:7 记有「偏差已由 Ω 裁决并入 D2」的 (a)(b)(c)，02 proposal 的等价条目（:12–14）未并入接口面行；r2 做 MUST→锚映射时宜以 D2 为 T 的权威源，并核对 02 的锚是否覆盖 launch/Cargo 行。
- 归 Ω（信息）：05 的 T 文件 skills/pc2android/scripts/pc2android.py 与 skills/pc2android/SKILL.md 当前带用户未提交 WIP（git status ` M`）；D2/D4 已禁止提交 WIP，W4 单写时需隔离。
- 归 Ω（信息）：validate.sh review 仍把已停用的 changes/04-nekopack-adapter/specs/nekopack-adapter/spec.md 作为 scenario 校验并通过；机判不识别「停用」，绿不代表该域在范围。
- 信息：同目录已有 round-2.md 与 envelope-r2.md，本审未读，以保持独立。

verdict: 不放行 —— Ⅰ 有锚与 T 行把停用的 cabi/04 当作在范围（frontier 1）；Ⅱ 的两指定源对 `detect/bishop.rs` 归属与 05 触碰面不一致（frontier 2）；Ⅵ 通过。
