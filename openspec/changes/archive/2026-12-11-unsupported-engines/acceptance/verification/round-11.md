# Verification round-11: unsupported-engines（F 阶段末轮二：round-10 资产面 blocker 修复后的复验）

verifier: 独立验证子代理（非实施者）：Qoder agent 只读执行命令与文件读取复核，未参与本变更任何实现与勾选；无本变更历史，仅据冻结包络、台账、证据文件与命令输出
scope: 冻结包络 r11 的 a–f 六项不变量（五台同件交付零失败、F1 共享 crate 零改动、PR 资产面含 round-10 blocker 修复复验、Downloads 即验收工件、F2 门禁、计划 DoD D5a）
inputs: envelope-r11.md 全文（实算 sha256）；ORCHESTRATION.md 台账 W5-EV104/107/110/111–115 行；/tmp/evidence-delivery-{aoi,pasture,artemis,srpgstudio,bishop}/ 的 delivery-evidence.tsv、runtime-evidence.tsv、delivery-steps.tsv；/tmp/p2a-f2-python3.log、/tmp/p2a-f2-scoped2.log、/tmp/p2a-f2-workspace.log、/tmp/p2a-f2-workspace2.log；/tmp/wt-integration 五 live head 实取 ref（refs/verif/*）与逐提交文件清单；~/Downloads 五件 APK 实算 sha
not-given: round-1..round-10 报告正文（按包络只复验 round-10 的 blocker 修复面）；CrySirror 仓内未列文件的内容；workspace 全量无测试结果（预算边界见 observations）；其余四张 PR 未再取 gh pr view/diff（以实头 fetch 的提交自身清单为准）；设备实机未复跑（本轮为只读证据复核）
envelope: openspec/changes/unsupported-engines/acceptance/verification/envelope-r11.md sha256=4d81ca19341065ffd8331f08966ecc65ebf225c16388805662743ec6f461a038

commands:
```
shasum -a 256 .../acceptance/verification/envelope-r11.md → 4d81ca19…f461a038（exit 0）
cd /tmp/wt-integration && git ls-remote origin refs/heads/{aoi-adapter,artemis-delivery-fixes,pr-pasture-delivery,pr-srpgstudio-delivery,pr-bishop-delivery} → 实头 51d73166/1537b766/bde0026b/1d9e3e48/7002146b（exit 0）
git fetch origin branch:refs/verif/branch --force 逐支五次（zsh 下须引号包 ${b}，首试被 :r 修饰符吞冒号）→ refs/verif 五 ref 落位且 rev-parse 与实头同 sha（exit 0）
git show --name-only --format= refs/verif/branch -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text ×5 → 均 0 文件（git show exit 0）
git rev-list 6602dd5f..refs/verif/branch 逐提交（aoi 2、artemis 2、pasture/srpg/bishop 各 1，共七笔）同一探针 → 均 0 文件（git show exit 0）
git show refs/verif/branch | grep '^+' | grep -nE 'HOME/Downloads|~/Downloads|/Users/|/tmp/wt-|夜這い|七人|孕女|Guilty|启动程序|黑教室|黒の教室|被隔离|cabi|新説|新说' ×5 → 0 命中（grep exit 1）
git diff 6602dd5f refs/verif/branch | grep '^+' | 同词表 ×5 → 0 命中（grep exit 1）
git show refs/verif/pr-pasture-delivery:docs/native-api/pasture.md | grep -n 'game-root|Downloads|/tmp/wt-' → 705/898/1115/1366 四行 EXE 为 game-root 占位（grep exit 0 仅命中 game-root）；另 grep HOME → 0（grep exit 1）
git diff 356c3f69 bde0026b → 仅 docs/native-api/pasture.md，7 insertions/7 deletions（exit 0）
cat /tmp/evidence-delivery-{aoi,pasture,artemis,srpgstudio,bishop}/delivery-evidence.tsv → 五面 artifact=installed 同 sha（exit 0）
cut -f5 /tmp/evidence-delivery-*/delivery-steps.tsv | sort | uniq -c → 仅 passed/gap/absent/state，0 failed 状态（exit 0）
awk 按 step 前缀聚合五台 steps tsv → control 通过 aoi 7、pasture 7、artemis 3、srpg 1、bishop 4，translate 各 3，与台账平面数一致（exit 0）
grep -n 'W5-EV104|W5-EV107|W5-EV110|W5-EV111–115' ORCHESTRATION.md → 565/568/571–576 在场（grep exit 0）
grep -n 'bde0026b|356c3f69' ORCHESTRATION.md → 仅 :575 记 356c3f69，bde0026b 未记（grep exit 0）
shasum -a 256 ~/Downloads/*CrySirror.apk → 五件与 tsv/台账逐字节一致（exit 0）
ls ~/Downloads/*CrySirror.apk → 五件在位（ls exit 0）
grep -n 'Ran |OK (skipped' /tmp/p2a-f2-python3.log → :199 Ran 660 tests、:201 OK (skipped=38)；grep -c FAILED → 0（grep exit 1）
grep -c 'test result' /tmp/p2a-f2-workspace.log /tmp/p2a-f2-workspace2.log → 各 0（grep exit 1）
grep -n 'SCOPED=' /tmp/p2a-f2-scoped2.log → :9018 SCOPED=0（grep exit 0）
grep -c 'test result: ok' /tmp/p2a-f2-scoped2.log → 50；'test result: FAILED' → 0（grep exit 1）
git show --name-only 七提交 -- crates/crysirror-bgi-integrated → 均 0 文件（exit 0）
```

## Invariant checks

**a PASS** — 五证据目录 delivery-evidence.tsv 与 runtime-evidence.tsv 实读：每台 artifact 行与 installed 行同 sha（aoi 19958bb21e6f7b57b6890ff02241235c6ce227cff5e79756d2fc20e146e83170、pasture 0258071fd5019c8cb17e0e37af04422f7c5adbcc06937eabf33a6513df6e8fd7、artemis 18db23eda43c318226c2fdf3046f9fe762f436af09cd1ad13f59189cc72931dd、srpgstudio 2d1ab4ebf36ff0ad522bfd445c34396388369279ed9d6545d7621049540427c9、bishop 1ddd466bb336f3dcb7b03f44d80caa13090915f007d7bbec693ef9b6010a9755，date 均 2026-12-11）；delivery-steps.tsv 状态列实聚合——aoi 28 passed/2 gap/4 absent、pasture 30 passed/6 absent、artemis 11 passed/16 gap、srpgstudio 6 passed/21 gap、bishop 14 passed/13 gap/2 absent，无 failed 状态行（pasture tsv 内 4 处 failed 字样均在 detail 说明列，非状态列）；与台账 W5-EV111/EV112/EV115（28/30、30/30、11/27）及 W5-EV104/EV107（6/26、14/26）逐数一致；四面计数交叉：control 通过 aoi 7/7、pasture 7/7、artemis 3/7、srpg 1/7、bishop 4/7，translation 各 3/3，与台账 EV111/EV112/EV115 平面记录一致（menu/play 数取自台账文字）。

**b PASS** — 两面均验：①五 live head 实取（git ls-remote 与 fetch 后 rev-parse 同 sha）tip 提交 `git show --name-only --format=` 对 crates/crysirror-core、crysirror-runtime、crysirror-text 清单为空（五面均 0 文件）；②按提交自身清单（非对 moving upstream/main 的 diff）逐笔复验 PR 自有七笔（aoi 82a5652a+51d73166、artemis 4f55e23b+1537b766、pasture bde0026b、srpg 1d9e3e48、bishop 7002146b）对同一三 crate 亦均 0 文件。F1 契约面零改动成立。

**c PASS（round-10 blocker 已闭）** — 冻结词表（HOME/Downloads、~/Downloads、/Users/、/tmp/wt-、夜這い、七人、孕女、Guilty、启动程序、黑教室、黒の教室、被隔离、cabi、新説、新说）两面零命中：五 tip `git show | grep '^+'` 与 `git diff 6602dd5f..head | grep '^+'` 均 0 命中（grep exit 1）。pasture 点查：`git show refs/verif/pr-pasture-delivery:docs/native-api/pasture.md` 第 705/898/1115/1366 行为 `EXE="<game-root>/game.exe"`，全文 grep Downloads//tmp/wt-/HOME 零残留；所述 /tmp 工作路径已改通用日志名。修复面归因：旧头 356c3f69 与现行 bde0026b 的树差仅 docs/native-api/pasture.md 7+/7−（4 条 EXE 行替换为 game-root 占位 + 3 条 /tmp 工作路径清洗），即 round-10 的 4 行 blocker 面，修复成立。

**d PASS** — ~/Downloads 五件实算 sha256 与证据 tsv artifact 行、台账 W5-EV115 五件终态清单逐字节一致：Dragon-CrySirror.apk 19958bb2…e83170、被隔离的人们-CrySirror.apk 0258071f…6e8fd7、新説魔法少女-CrySirror.apk 2d1ab4eb…0427c9、黒の教室-CrySirror.apk 1ddd466b…0a9755、七人の孕女-CrySirror.apk 18db23ed…31dd；五件在位（mtime 2026-12-11 05:02–17:28）。

**e PASS（python 一手 exit 0；scoped 门禁 SCOPED=0；workspace 全量按包络预算边界如实记）** — python：/tmp/p2a-f2-python3.log:199 为 `Ran 660 tests in 842.838s`、:201 为 `OK (skipped=38)`、FAILED 计数 0（unittest OK 判定即 exit 0；日志无另记 exit 行，如实说明；660 例与此前两模块入版本库后无按名排除的全量相符）。scoped：/tmp/p2a-f2-scoped2.log 含五 crate 编译行（766 artemis、7975 bishop、7977 aoi、8006 pasture、8024 srpgstudio，均 /private/tmp/wt-integration），50 条 `test result: ok`（683 passed、0 failed、2 ignored、0 FAILED），第 9018 行 `SCOPED=0`。workspace 全量两日志（p2a-f2-workspace.log、workspace2.log）各 0 条 test result（2h 整仓 release 编译预算被止，未观测终局 exit），如实记为预算边界；6 个 bgi-integrated 基线漂移红按 W5-EV110 具名排除，且本轮实证七笔 PR 提交对 crates/crysirror-bgi-integrated 零文件改动，归属成立。

**f PASS** — ORCHESTRATION.md:572–576 为 W5-EV111–EV115 五条在场（修改中的工作树），W5-EV104/EV107/EV110 亦在（565/568/571）；~/Downloads 五件 APK 在位（ls 五文件名与大小齐）；五台计数 28/30、30/30、11/27、6/27、14/26 与证据 tsv、EV115 终态清单互证；同件 artifact=installed 加安装同 sha 成立，D5a 交付验收线达成。

frontier: 空
verdict: 放行
observations: 本轮六条（2026-12-11 时点，下详）：pasture 实头前移与台账记录漂移；workspace 全量预算边界；scoped 门禁 SCOPED=0 观测；python 套件内具名 skip 输出；srpg 非词表临时路径残留；探针用量如实记
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed

## Observations

1. pasture 实头前移：台账 W5-EV114（ORCHESTRATION.md:575）记 356c3f69，现行实头为 bde0026b（67 分钟后 committer 时间，force-push 重写）；两树差仅 docs/native-api/pasture.md 7+/7−，即 round-10 的 4 条个人 Downloads 路径与 3 条 /tmp 工作路径清洗，修复成立。台账未追记 bde0026b，属记录漂移（派发规则：实头移动为观察项，修复缺失才是 blocker）；EV115 已记 artemis 1537b766 与五件终态 sha。建议后续在台账补记 pasture 新头。
2. workspace 全量复跑预算边界：p2a-f2-workspace.log、p2a-f2-workspace2.log 均 0 条 test result（整仓 release 编译超 2h 预算被止），本轮未观测到 workspace 全量 exit 0；6 红按包络 exclusions 与 W5-EV110 具名排除，且本轮补强归属：七笔 PR 提交对 crates/crysirror-bgi-integrated 零文件改动。
3. scoped 门禁 /tmp/p2a-f2-scoped2.log：五 crate 编译行走完，50 条 test result 全 ok（683 passed、0 failed、2 ignored），终行 SCOPED=0（:9018，报告时点 20:11 完成），即五引擎合一作用域命令的可观察 exit 已取得。
4. python 日志第 7 行 `FAIL missing baseline: load-window` 为套件内具名 skip 流程的 harness 输出（FAILED 计数 0、终行 OK skipped=38），非 unittest 红；660 例为撤销按名排除后的全量。
5. srpg 净增行含 /tmp/p2a-units 临时文件命名（测试代码）与 /tmp/p2a-delivery-srpgstudio 文档证据路径，不在冻结词表（无 /tmp/wt-、无个人 Downloads、无 /Users/），观察项，不影响 c。
6. 探针预算：a/b/d/e/f 各在 3 探针内；c 面因 blocker 修复归因用 5 个探针（tip/net 双面词表扫、pasture 点查、HOME 残留扫、旧新头 diff），略超每项 3 限，如实记；总工具调用约 35 次，未超 55。
