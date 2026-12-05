# Verification round-3: unsupported-engines（修复验证）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，未读 r1/r2 报告）
scope: 包络 r3 的不变量 Ⅰ′/Ⅱ′/Ⅵ′
inputs: envelope-r3.md；README.md；design.md（全文 72 行）；proposal.md（1–18、38–55）；ORCHESTRATION.md（全文 40 行）；tasks.md（L2–60 域引用行）；acceptance/DOD.md:27；.openspec.yaml；changes/02-bishop-adapter/{proposal.md:1-44,tasks.md:6-9}；changes/03-aoi-adapter/{proposal.md:1-10,tasks.md:6-8,design.md:15,36}；changes/05-integration/{proposal.md（全文）,design.md（全文）}；acceptance/red/day1-engine-onboarding.log（全文）；tests/test_engine_onboarding.py:19-54
not-given: 未获得 Ω 的自审结论、r1/r2 审者结论、上一轮 blocker 清单；未被告知预期 verdict
envelope: acceptance/verification/envelope-r3.md

commands:
- V=~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh; for c in top orch review; do bash $V $c openspec/changes/unsupported-engines >/dev/null 2>&1; echo "$c exit=$?"; done → top exit=0, orch exit=0, review exit=0
- for d in 02-bishop-adapter 03-aoi-adapter 05-integration; do bash $V sub openspec/changes/unsupported-engines/changes/$d >/dev/null 2>&1; echo "sub $d exit=$?"; done → 三条均 exit 0
- python3 -m unittest tests.test_engine_onboarding 2>&1 | grep -E "^(FAIL|ERROR|Ran|OK|FAILED)" → grep exit 0（测试本体 exit 1；Ran 7, FAILED failures=3 skipped=2）
- diff <(grep -E '^(FAIL:|FAILED)' day1-engine-onboarding.log) <(同过滤的当前输出) → exit 0
- diff（全文，仅归一化 `^Ran ` 行与临时目录随机名）→ exit 0；[ "$(head -1 当前)" = "$(head -1 日志)" ] → exit 0
- Grep -i "nekopack|cabi|04-nekopack|02–04|02-04|三份|另两域|三个(适配器|域|引擎)|三引擎|unity"（排除 04-nekopack-adapter/ 与 verification/）→ 28 行/7 文件，逐条判读
- Grep 扩宽模式（另两|三份|三域|三适配器|三个|四份|04\.[0-9]|01-unity|launch|注册行|fork|集成分支）于各活文档 → 见 frontier

## Invariant checks
### Ⅰ′ FAIL —— 6 处仍把停用域计入范围枚举（同根因，合并一条）
- design.md:22 05 行禁止列「越域改 02–04 内部实现」；同行依赖列已作「02–03 的接口面」，changes/05-integration/proposal.md:8 作「不改 02–03 域的内部实现」
- proposal.md:25「本变更三份 PR 对齐此形态」；同文件 :49、design.md:34、ORCHESTRATION.md:5 均作两份
- changes/02-bishop-adapter/proposal.md:12「与另两域为相邻行共享面」；活范围触碰该面的另仅 03 一域
- changes/03-aoi-adapter/proposal.md:6「fork `main` 集成与三份上游 PR 的时序」；02 proposal.md:6 同一事实作「两份上游 PR」
- changes/03-aoi-adapter/proposal.md:7「与另两域的相邻行冲突」
- changes/03-aoi-adapter/proposal.md:8「翻译待三适配器合入后另立变更」；一级 proposal.md:40 作「两个适配器」
- 其余命中（proposal.md:10-11,19,22-24,36-37；ORCHESTRATION.md:5,11-12,21,24,30-33；tasks.md:28,61；DOD.md:27；design.md:5,14,30）均为移出陈述、用户原话或先例/证据留档，不计；README.md:3「Bishop and Aoi/AGS」一致

### Ⅱ′ FAIL —— 重点四项通过，但触碰集两源仍有 4 处不一致（同根因：launch 注册归属未级联清除，合并一条）
- 通过：detect/bishop.rs 归 02（design.md:20 ↔ 02 proposal.md:6「本域的」）；detect/aoi.rs 归 03（design.md:21 ↔ 03 proposal.md:7(b)）；fork `main` 集成归 05（design.md:22 ↔ 02 proposal.md:6、03 proposal.md:6、05 proposal.md:7）；05 的 T 不含 launch 文件（design.md:22 ↔ 05 proposal.md:7，仅以「消解 launch 相邻行冲突」描述集成分支的合并动作）
- changes/02-bishop-adapter/proposal.md:7（T 枚举）与 :12-14（边界注记）不含 `crates/crysirror-launch/{Cargo.toml,src/core.rs,src/detect.rs,src/detect/bishop.rs}` 与 `docs/NATIVE_ADAPTERS.md` Bishop 段；design.md:20 的 02 行 T 含之。最小反例：`crates/crysirror-launch/Cargo.toml` 在 02 proposal 全文无归属表述（02 design.md:138、02 tasks.md:8 含）
- changes/03-aoi-adapter/design.md:15「注册由 05.2 接入 `crysirror-launch`」；design.md:21 归 03，03 proposal.md:7(b) 作「宿主注册自含于本域 PR」
- changes/03-aoi-adapter/design.md:36「`crysirror-launch` 注册的消费者锚归 05.2（本域 ⊘ 改 `crysirror-launch`）」
- changes/02-bishop-adapter/tasks.md:8 同一叶行内「**含宿主注册行**：`crysirror-launch/src/core.rs`…」与「⊘ 改 `crysirror-mobile`、`crysirror-launch`、`docs/NATIVE_ADAPTERS.md`」并存
- 说明：白名单以一级 D2 为准（ORCHESTRATION.md:10），执行路径不受阻；不一致在文档契约面。域内 design/tasks 超出 Ⅱ′ 字面比较面（D2 ↔ proposal），按包络 stop「引入新不一致即 blocker」与背景任务「各文档对谁改哪个文件的说法一致」计入

### Ⅵ′ PASS
- 日志 FAIL: 三行与 FAILED (failures=3, skipped=2) 行同当前输出逐字一致（diff exit 0）；首行进度串 `ssFF.F..` 逐字节一致；全文除 `Ran` 计时（日志 0.289s，本次 0.224s/0.188s）与临时目录随机名外逐字节一致
- 日志为两引擎版：subTest 仅 engine='bishop' 与 'aoi'；日志内 nekopack/cabi/unity 计数 0；测试名 test_detect_recognises_two_engines；traceback 行号 45/54 与当前测试文件一致
- tests/test_engine_onboarding.py:21-25 GAMES 恰两项（bishop、aoi），无 nekopack
- design.md:57、ORCHESTRATION.md:11,34 所记「3 红 / 2 Skip」与实测一致

frontier: 2 条
1. Ⅰ′ —— design.md:22；proposal.md:25；changes/02-bishop-adapter/proposal.md:12；changes/03-aoi-adapter/proposal.md:6,7,8。最小反例：design.md:22「越域改 02–04 内部实现」（04 已停用；同行依赖列与 05 proposal.md:8 均已收为 02–03）
2. Ⅱ′ —— changes/02-bishop-adapter/proposal.md:7；changes/03-aoi-adapter/design.md:15,36；changes/02-bishop-adapter/tasks.md:8。最小反例：changes/03-aoi-adapter/design.md:15「注册由 05.2 接入 `crysirror-launch`」对 design.md:21 与 03 proposal.md:7(b)「宿主注册自含于本域 PR」

## Observations
- ORCHESTRATION.md:37-38 台账行载有 r1 结论摘要（含「残留 grep 清零」）；审 Ⅰ′ 读活文档时不可避免读到，此处如实声明锚定风险。本报告 Ⅰ′ 的 6 处系读到该行之前独立得出；:38「残留 grep 清零」与实测不符
- design.md:5「不再由 05 泮写」：「泮」经字节级核对为 U+6CEF 真字（非转码伪影），疑为「单写」U+5355 之误（design.md:34,43 作「单写」）
- changes/05-integration/design.md:13 `README{,_zh-CN}.md` 展开为 `README_zh-CN.md`；仓内实际文件与其余五处（design.md:22、proposal.md:48、tasks.md:54、05 proposal.md:7、05 tasks.md:8）均为 `README.zh-CN.md`
- design.md:63「两域 T 零相交」在文件级不成立：:20-21 两域 T 同含 `launch/{Cargo.toml,src/core.rs,src/detect.rs}`、`docs/NATIVE_ADAPTERS.md`、根 `Cargo.toml` members 行（:24 称 PR 级共享面，各域追加自己的行）；表述限于行级才成立
- Ⅵ′ 的 `Ran` 行含运行时计时，本质不可逐字复现；「逐字一致」按排除计时理解
- 过程声明：为统计 README 文件名变体引用用过一次 shell grep（结果见上第三条），其余检索均用 Grep 工具
- 未运行 `validate.sh verify`；ORCHESTRATION.md:40 所述 audit-envelope/observations/convergence 字段不在本任务书模板内，本报告未含

verdict: 不放行 —— Ⅰ′ 6 处、Ⅱ′ 4 处残留（见 frontier 2 条）；Ⅵ′ 通过
