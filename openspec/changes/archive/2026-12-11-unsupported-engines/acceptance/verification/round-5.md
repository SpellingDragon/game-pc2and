# Verification round-5: unsupported-engines（残留复审与收敛）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，未读其它轮次报告）
scope: 包络 r5 的不变量 Ⅰ″/Ⅱ″/Ⅲ″/Ⅳ″/Ⅵ″
inputs: envelope-r5.md；一级 ORCHESTRATION.md(5,10–12,16–17,21–24,26–42) design.md(1–72) proposal.md(5–13,22–23,26–49) tasks.md(grep 片段) README.md specs/orchestration/spec.md(25) acceptance/DOD.md(grep 片段)；02 proposal(1–9) design(117–137) tasks(grep) closure.tsv specs/bishop-adapter/spec.md(grep)；03 proposal(1–9) design(19–37) tasks(grep) closure.tsv specs/aoi-adapter/spec.md(grep)；05 design/proposal/tasks/closure.tsv 全文 + specs/engine-onboarding/spec.md(20–41)；tests/test_engine_onboarding.py(15–56+grep)；acceptance/red/day1-engine-onboarding.log 全文；领域事实取证（非审查对象）：pc2android.py find_crysirror_source/game_root、CrySirror 主检出 git worktree list/status（只读）。声明：一次 grep 漏排除 verification 目录，输出含 round-1.md:36 一行（测试分类描述，无结论），未采信
not-given: 未获得 Ω 的自审结论与其它审者结论；未被告知预期 verdict
envelope: acceptance/verification/envelope-r5.md

commands:
- cd /Users/pengweiye/Documents/codes/game-pc2and; V=~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh; for c in top orch review; do bash $V $c openspec/changes/unsupported-engines >/dev/null 2>&1; echo "$c exit=$?"; done → top exit=0 / orch exit=0 / review exit=0
- for d in 02-bishop-adapter 03-aoi-adapter 05-integration; do bash $V sub openspec/changes/unsupported-engines/changes/$d >/dev/null 2>&1; echo "sub $d exit=$?"; done → sub 02 exit=0 / sub 03 exit=0 / sub 05 exit=0
- Ⅰ″-1 grep -rlE "02–04|02/03/04|三份|三个引擎|三域|三适配器|另两域|nekopack|NekoPack|cabi|unity|Unity" --include="*.md" --include="*.tsv" --exclude-dir=04-nekopack-adapter --exclude-dir=verification . → exit 0（5 文件 22 位置：ORCHESTRATION 8、DOD 1、design 2、proposal 9、tasks 2）
- Ⅰ″-2 grep -rnoE ".{0,30}(02[ –—~～至到、，,/]+04|02、03、04|三个引擎|三引擎|三个域|三个适配器|三域|四域|四份|四个域|四个引擎|三 PR|另两域|另两个|01-unity).{0,30}"（同上排除） → exit 0（仅 design.md:5 勘误「初版含 01-unity-rebuild 域」）
- Ⅰ″-3 grep -rnoE ".{0,14}(三[个個份条條域引擎PR]|四[个個份条條域引擎]|另[两兩二]域|×[34]|04-nekopack).{0,14}"（同上排除，UTF-8） → exit 0（14 处：非域计数 9 处——「三条」×2、「sub×3」、「三个条目名/路径」、256×4、「四个格式 id」、「第三条」；停用说明 5 处——04-nekopack ×4、「三份域级规格」= 三活域）
- Ⅱ″-1 grep -rnE "由 05\.2 接入|注册归 05|供 05 的|05 单写注册|由 05 单写|05\.2 注册|注册由 05"（同上排除） → exit 0（2 处：05 design.md:19 未采用方案列、design.md:5 勘误「不再由 05 单写」）
- Ⅱ″-2 grep -rnoE ".{0,70}(crysirror-launch|detect/(bishop|aoi)\.rs|注册归 05|由 05\.2 接入|供 05 的|由 05|归 05|05\.[0-9] (完成|接入|注册|写|接线)).{0,70}" --include="*.md" --include="*.tsv" changes/02-bishop-adapter changes/03-aoi-adapter changes/05-integration → exit 0（25 段，逐段判归属见下）
- Ⅲ″-1 grep -rn "Documents/codes/crysirror &&" changes/02-bishop-adapter changes/03-aoi-adapter --include="*.md" → exit 1（空）
- Ⅲ″-2 grep -rnoE ".{0,40}Documents/codes/crysirror.{0,60}" changes/{02,03,05} → exit 0（仅 05 design.md:28）
- Ⅳ″-1 grep -rn "泮" --include="*.md" --exclude-dir=04-nekopack-adapter --exclude-dir=verification . → exit 0（1 处：ORCHESTRATION.md:41）
- Ⅳ″-2 grep -rn 'README{,_zh-CN}'（同 Ⅰ″ 排除，含 *.tsv） → exit 1（空）
- Ⅵ″-1 cd /Users/pengweiye/Documents/codes/game-pc2and && python3 -m unittest tests.test_engine_onboarding 2>&1 | grep -E "^(FAIL|ERROR|Ran|OK|FAILED)" → FAIL×3 / Ran 7 tests in 0.189s / FAILED (failures=3, skipped=2)；无管道 exit=1
- Ⅵ″-2 diff <(红日志 ^FAIL:/^Ran/^FAILED 去计时) <(当前同提取) → exit 0（逐字相同）
- Ⅵ″-3 python3 ast.literal_eval(GAMES) → tuple len=2 ['bishop','aoi']（test_engine_onboarding.py:21–25）

## Invariant checks
### Ⅰ″ PASS
- 22 处命中全部位于一级四件套与 DOD.md；三活域 02/03/05 的 .md/.tsv、一级 README.md、specs/orchestration/spec.md 零命中。
- 逐条性质：移出说明（design.md:5,14；proposal.md:19,22,23,36,37,46；tasks.md:28,61；DOD.md:27；ORCHESTRATION.md:12,21,31,33）、决策溯源（proposal.md:10–12；ORCHESTRATION.md:30）、证据陈述（ORCHESTRATION.md:11「cabi 文本内嵌 exe 三条」复验记录）、范围外记录（ORCHESTRATION.md:24「留档供 Unity 路线重启」）。无一处把 Unity/cabi/04 计为在范围。
- 计数词核对活范围：「两域/两份上游 PR/×2」（ORCHESTRATION.md:5；design.md:24,34,35,63）、「三份域级规格」= bishop-adapter/aoi-adapter/engine-onboarding（proposal.md:46）、「sub×3」（ORCHESTRATION.md:38）均与两适配器域+05 一致；02/03 proposal.md:8「另一域」单数。
- 活域枚举一致：02/03/05（proposal.md:30–32；design.md:11–12,20–22）。01-unity 仅见勘误（design.md:5）。

### Ⅱ″ PASS
- `detect/bishop.rs` → 02：design.md:20（T 列）∥ 02 proposal.md:7（「同属本域 T」）、02 tasks.md:8（「含宿主注册行」）、02 design.md:137（αᶜ 在本域 worktree grep 该注册）。
- `detect/aoi.rs` → 03：design.md:21 ∥ 03 proposal.md:7（「宿主注册自含于本域 PR」）、03 design.md:15、03 tasks.md:7。
- fork `main` 集成分支 → 05：design.md:22（T 列）,34（W4）∥ 05 proposal.md:7,14；05 design.md:9,19,22；05 tasks.md:4；02 proposal.md:6 与 03 proposal.md:6（「由 05.2/05.3 承担」）。
- 05 的 T 不含 `crates/crysirror-launch/`：design.md:22 与 05 proposal.md:7 逐字无该路径；05 closure.tsv:3 的 `crates/crysirror-launch/src/core.rs` 位于 entry_file 列（入口文件，同表头 leaf_id/entry_file/entry_symbol），非 T。
- 「注册由 05」反向口径零残留：仅 05 design.md:19 决策表「替代方案（未采用原因）」列与 design.md:5 勘误（否定句）。一级 proposal.md:49、design.md:42 均为「随各 PR / 自含」。

### Ⅲ″ PASS（两适配器域）
- 02/03 tasks.md 与 design.md 全部「验证：」命令以 `cd /tmp/crysirror-bishop &&`（02 tasks.md:3–8,13,15；02 design.md:135,137）或 `cd /tmp/crysirror-aoi &&`（03 tasks.md:3–8,13–15；03 design.md:35–37）开头，负锚为「同上」引用（02 tasks.md:14；02 design.md:136）。
- 主检出 `cd … &&` 形态在 02/03 零命中（exit 1）。02/03 specs 内的 `git diff upstream/main..HEAD`、`cargo test -p …` 为场景/锚注片段，可执行命令以三锚 worktree 前缀为准。
- 05 design.md:28 以绝对路径指向 CrySirror 主检出：不在 orchestration spec.md:25 的 worktree 条款范围（仅约束「两域」），判为包络断言过宽，见 Observations-1。

### Ⅳ″ PASS
- 「泮」：活文档唯一命中 ORCHESTRATION.md:41，为台账对已修错字的指称（「错字「泮」」），正文零误用；按「历史审计记录只附勘误不改写」保留。
- `README{,_zh-CN}`：零命中；文件名变体仅 `README.md`(28) 与 `README.zh-CN.md`(6)。
- 「T 零相交」行级限定：design.md:63「两域 T 行级零相交（文件级仅共享 PR 级相邻行，各域只追加自己的行）」已限定。
- 同短语未限定的两处见 Observations-2。

### Ⅵ″ PASS
- 红日志 vs 当前：三条 FAIL 行（bishop / aoi / test_game_root_descends_to_engine_root）、`Ran 7 tests`、`FAILED (failures=3, skipped=2)` 去计时后 diff exit 0；与 design.md:57、ORCHESTRATION.md:11,34「3 红 / 2 Skip」一致。
- `GAMES` 为二元组 tuple（bishop 黑教室 / aoi 巢作龙），无 nekopack；文件内 cabi/NekoPack 仅见于第 19–20 行移出说明注释。
- 第三红 `test_game_root_descends_to_engine_root` 为签名未接线的下游（pc2android.py:774–781 game_root 仅下探带引擎签名的目录），与 05 design.md:8「game_root 下探随之生效」一致。
- 台账残留陈述：ORCHESTRATION.md:38「Ω 自查 grep 清零」同行已记「r3 仍找出 10 处残留」；:42 修后状态记「⚙ 结构面待复跑」，未对最终态声称清零。与实测一致。

frontier: 空

## Observations
- 1 [Ⅲ″ 边界] 05 design.md:28 αᶜ 以绝对路径指向 CrySirror 主检出；05 tasks.md:4 与一级 tasks.md:47,60 的 `cargo check|test --release --workspace` 无目录前缀；fork main 集成的检出位置在活文档无定义。领域事实：`git worktree list` 显示 main 分支唯一检出于主检出 `/Users/pengweiye/Documents/codes/crysirror`，该树带 7 项用户 WIP（kag/willplus）；pc2android 的 fork 源候选为 `CRYSIRROR_SOURCE` / `~/.pc2android/crysirror`（pc2android.py:859–874），不含主检出。影响：05.2 的验证结果依赖主检出当前分支与 WIP 编译状态。归属：Ω——05 design 明示集成检出，并把验证改为不依赖工作树的形态（如 `git -C <fork 检出> show main:crates/crysirror-launch/src/core.rs | grep -c …`）；Ⅲ″ 措辞「一律」宜加「05 fork main 检出除外」。
- 2 [Ⅳ″ 级联] 同短语「T 零相交」未带「行级」：specs/orchestration/spec.md:25（MUST）与一级 tasks.md:3（HTML 注释）。两域 T 在 `launch/{Cargo.toml,core.rs,detect.rs}`、`NATIVE_ADAPTERS.md`、根 `Cargo.toml`、`Cargo.lock` 文件级相交，spec MUST 的触发条件按文件级不成立（执行面不受影响，D3 驱动并发）。归属：spec.md:25 → 契约审（r4 范围，不在 r5 changed 集）；tasks.md:3 → Ω 同步为「行级零相交」。
- 3 [Ⅱ″ 附注] D2 表 02/03 行 T 列写「根 `Cargo.toml` 的 `[workspace] members` 一行」（design.md:20–21），而 design.md:24,42、02 proposal.md:7、02 tasks.md:8、03 proposal.md:7 为「members 与 `[workspace.dependencies]` 各一行」+ `Cargo.lock`。归属一致，仅 D2 表列举少一行；ORCHESTRATION.md:10 以「D2 的 T」为各域白名单，按字面执行会漏该行。归属：Ω 补齐 D2 表。
- 4 [文字精度] 一级 tasks.md:28「cabi 移出后 05.1 收为两引擎」：实测测试文件与红日志已为两引擎版，05.1（tasks.md:46）只接线 pc2android.py，应为「05.0 修订时收为两引擎」。ORCHESTRATION.md:42「⚙ 结构面待复跑」可按本轮实测回填。归属：Ω。

audit-envelope: changed=一级四件套+README+三活域全部文档+直译锚测试与红日志; invariants=Ⅰ″ Ⅱ″ Ⅲ″ Ⅳ″ Ⅵ″（见 envelope-r5.md）; exclusions=域 spec 锚质量(归契约审)+实现代码+用户WIP+历史报告; probe-budget=每条不变量 ≤3 探针且同根因合并; stop=任一残留即 blocker，全过则空
convergence: envelope-covered=yes; prior-root-causes=closed（停用域残留与注册归属两源不一致两类根因已在最终态复核：Ⅰ″ 22 位置全为合法引用、三活域零命中；Ⅱ″ 四个归属点两源一致、注册行自含口径无反向表述）; frontier=empty; observations=listed（4 条，归属逐条见 Observations；均为措辞/级联精度，不改归属与计数）
verdict: 放行
