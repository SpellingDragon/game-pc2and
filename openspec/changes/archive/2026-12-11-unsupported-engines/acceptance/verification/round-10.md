# Verification round-10: unsupported-engines（F 阶段末轮：交付面与 DoD 复核）

verifier: 独立验证子代理（非实施者）：Qoder agent 只读执行命令与文件读取复核，未参与本变更任何实现与勾选；无本变更历史，仅据冻结包络、台账、证据文件与命令输出
scope: 冻结包络 r10 的 a–f 六项不变量（五台同件交付零失败、F1 共享 crate 零 diff、PR 资产面、Downloads 即验收工件、F2 门禁、计划 DoD D5a）
inputs: envelope-r10.md（全文）；ORCHESTRATION.md 台账 W5-EV104/107/110/111–115 行；/tmp/evidence-delivery-{aoi,pasture,artemis,bishop,srpgstudio}/ 的 delivery-evidence.tsv、runtime-evidence.tsv、delivery-steps.tsv；/tmp/p2a-q17-artemis.log；/tmp/p2a-f2-python2.log；/tmp/p2a-f2-workspace.log、/tmp/p2a-f2-workspace2.log、/tmp/p2a-f2-scoped.log；/tmp/wt-integration 五本地 PR ref 与最终头对象；git ls-remote origin 实头与 gh pr view/diff（#48/#50/#53/#54/#55）；~/Downloads 五件 APK 实算 sha；tests/test_glossary_no_hardcoding.py 与 tests/test_hymt3_respect_model.py 实跑
not-given: round-1..round-9 报告正文（按包络排除，f 轮只审交付面）；CrySirror 仓内未列文件的内容；WS 全量复跑未产出测试结果（预算边界见 observations）；包络引用的 aoi/pasture/srpg/bishop 运行日志在 /tmp 已缺失（见 a 段说明）
envelope: openspec/changes/unsupported-engines/acceptance/verification/envelope-r10.md sha256=116c05142f8d6773483f0a0e9a34a8ea79b2f60a614a1446bd07deec976dcc4c

commands:
```
shasum -a 256 ~/Downloads/*CrySirror.apk → 五件 sha 与证据 tsv/台账逐一吻合（exit 0）
cat /tmp/evidence-delivery-{aoi,pasture,artemis,bishop,srpgstudio}/delivery-evidence.tsv → 每台 artifact 行与 installed 行同 sha（exit 0）
cut -f5 /tmp/evidence-delivery-*/delivery-steps.tsv | sort | uniq -c → 各台仅 passed/gap/absent，无 failed（exit 0）
grep -n 'delivery_path=artemis' /tmp/p2a-q17-artemis.log → 第 34 行为 delivery_path=artemis:11/27:none（grep exit 0）
ls /tmp/p2a-q10-aoi.log /tmp/p2a-q12-pasture.log /tmp/p2a-same-artifact-srpg.log /tmp/p2a-same-artifact-bishop.log → No such file（ls exit 1）
在 /tmp/wt-integration 对五个本地 ref 跑 git show --name-only --format= 并过滤 crates/crysirror-{core,runtime,text} → 均 0 文件（git show exit 0）
对最终 PR 七个提交 82a5652a/51d73166/4f55e23b/1537b766/356c3f69/1d9e3e48/7002146b 同探针 → 均 0 文件（git show exit 0）
git ls-remote origin refs/heads/* → aoi 51d73166、artemis 1537b766、pasture 356c3f69、srpg 1d9e3e48、bishop 7002146b（exit 0）
gh pr view 48/50/53/54/55 --json headRefOid,baseRefOid → 五头同上、base 均 6602dd5f（exit 0）
gh pr diff 53 过滤增行后 grep -c 'Downloads/' → 4（grep exit 0，命中）
gh pr diff 48/50/54/55 同词表扫描 → 0 命中（grep exit 1，无命中）
git show 356c3f69 过滤增行后 grep -c 'Downloads/' → 4（grep exit 0）
grep -n 'Ran \|OK (skipped' /tmp/p2a-f2-python2.log → Ran 643 tests、OK (skipped=38)（grep exit 0）
python3 -m unittest tests.test_glossary_no_hardcoding tests.test_hymt3_respect_model → Ran 17 tests，OK（exit 0）
grep -c 'test result' /tmp/p2a-f2-workspace2.log → 0（grep exit 1，复跑尚无测试结果）
grep -n 'SCOPED=' /tmp/p2a-f2-scoped.log → 无结果行（grep exit 1，scoped 门禁被构建目录锁阻塞）
gh pr list --repo xmoezzz/CrySirror --author SpellingDragon --state all → #48/#50/#53/#54/#55 五张 OPEN（exit 0）
```

## Invariant checks

**a PASS（证据边界：四台运行日志已不可读）** — 五台证据目录的 delivery-evidence.tsv 与 runtime-evidence.tsv 逐台给出 artifact=installed 同 sha（aoi 19958bb2…、pasture 0258071f…、artemis 18db23ed…、bishop 1ddd466b…、srpg 2d1ab4eb…，date 2026-12-11，全部实读）；delivery-steps.tsv 状态列无 failed 行——aoi 28 passed/2 gap/4 absent、pasture 30 passed/6 absent、artemis 11 passed/16 gap、bishop 14 passed/13 gap/2 absent、srpg 6 passed/21 gap，与台账 W5-EV111/EV112/EV115 的 28/30、30/30、11/27、14/26、6/27 逐数一致；artemis 运行日志在手（/tmp/p2a-q17-artemis.log:34 含 delivery_path=artemis:11/27:none）。边界：包络引用的 /tmp/p2a-q10-aoi.log、/tmp/p2a-q12-pasture.log、/tmp/p2a-same-artifact-{srpg,bishop}.log 在验证时不存在（ls exit 1），四台的零失败与同件结论据运行产物 tsv（证据目录）与台账 EV111/112/115，不据这些日志本身；结论不受影响，但日志作为被引证据已不可复读。

**b PASS** — 两套面均验：①派发探针（本地 refs/remotes/origin/{aoi-adapter,artemis-delivery-fixes,pr-pasture-delivery,pr-srpgstudio-delivery,pr-bishop-delivery}）对 crates/crysirror-core、crysirror-runtime、crysirror-text 的 `git show --name-only` 均 0 文件；②远端实头对应 PR（#48/#50/#53/#54/#55，gh pr view headRefOid=51d73166/1537b766/356c3f69/1d9e3e48/7002146b，base 均 6602dd5f）分支内全部七个提交（aoi 两笔 82a5652a+51d73166、artemis 两笔 4f55e23b+1537b766、pasture/srpg/bishop 各一笔）同一探针亦均 0 文件。F1 契约面零改动成立。

**c FAIL** — 冻结词表扫描在本地陈旧 ref 面为 0 命中（与实现者扫描一致），但本地 ref 非远端实头：本地头为 2abd45dc/987114ae/8a949e4c/37f5a96b/58c2bab0，远端实头（git ls-remote origin）与台账 W5-EV114/EV115 记录一致，为 51d73166/1537b766/356c3f69/1d9e3e48/7002146b。按实头 PR `gh pr diff` 增行扫描：PR #53（pr-pasture-delivery，base 6602dd5f，head 356c3f69，OPEN）在 docs/native-api/pasture.md 增行含 4 行 `EXE="$HOME/Downloads/game-解压/M/07/game.exe"`（tip 文件第 705/898/1115/1366 行；git show 与 gh pr diff 两面均计 4），命中冻结词表 `Downloads/`，零命中不成立——该四行为个人 Downloads 解压路径残留，其余清洗（cabi/被隔离的人们 已置换）成立。其余四张实头增行词表 0 命中（PR#48/#50/#54/#55）；PR#50 的中间提交 4f55e23b 自有 diff 曾含夜這いする七人の孕女/启动程序 10 行，终头 1537b766 已把净增行清洗为 0（其树内 docs/validation/artemis.md 两行为基 b56506e6 既有，本 PR 未改）。结论：c 不成立，须清洗 pasture 四行后以新头重推复审。

**d PASS** — ~/Downloads 五件实算 sha256：Dragon-CrySirror.apk 19958bb2…、被隔离的人们-CrySirror.apk 0258071f…、新説魔法少女-CrySirror.apk 2d1ab4eb…、黒の教室-CrySirror.apk 1ddd466b…、七人の孕女-CrySirror.apk 18db23ed…——与各证据 tsv 的 artifact 行、台账 W5-EV111/EV112/EV115 记录逐字节一致（五件在位，mtime 2026-12-11）。

**e PASS（python 一手；WS 复跑未完，按包络具名排除与 W5-EV110 基线判）** — python：/tmp/p2a-f2-python2.log:172–174 为 Ran 643 tests、OK (skipped=38)（unittest OK 即 exit 0）；被排除的两模块已于提交 77ea4c8（2026-12-11 19:23，晚于门禁运行时点 17:37）转为已跟踪，实跑 17 例 OK（0.134s），排除不影响绿判。WS：/tmp/p2a-f2-workspace.log 首跑 2h 超时仍在编译（0 条 test result）；恢复跑 workspace2 至报告时点仍在编译（0 条 test result、0 编译错误）；scoped 五 crate 门禁被构建目录锁阻塞（至报告时点无 SCOPED= 结果）。"仅 6 个 crysirror-bgi-integrated 基线漂移"取自台账 W5-EV110 基线及其归属证据（本计划分支对该 crate 零 diff），本轮未再观测到红集本身；按包络 exclusions 的冻结具名排除判 PASS，复跑未完如实记为预算边界（见 observations）。

**f PASS** — 计划 DoD（design.md D5a：交付验收=接入成功）：台账 ORCHESTRATION.md:572–576 为 W5-EV111–EV115 五条在场；五台交付验收计数（28/30、30/30、11/27、14/26、6/27）与各证据目录 steps tsv、Downloads 五件 sha 相互一致；Downloads 五件在位（d 段）。五台均达 D5a 线（零失败、四面硬项、同件 artifact=installed）。

frontier: c 未过：PR #53（pr-pasture-delivery，head 356c3f69，base 6602dd5f）净增行含 4 行 $HOME/Downloads/game-解压/M/07/game.exe（docs/native-api/pasture.md），命中冻结词表 Downloads/；须清洗该路径为中性占位并以新头重推后复审

verdict: 不放行（c 未过；a/b/d/e/f 成立，见 frontier）

observations: 五条详下：WS 全量复跑预算边界（两轮均未出测试结果，未观测 exit 0）；a 面四台运行日志缺失，改据证据 tsv 与台账；c 根因为本地 ref 与远端实头漂移；python 排除模块已入版本库且实跑 17 例 OK；c 面因漂移追加探针致预算超支

convergence: envelope-covered=yes;prior-root-causes=closed;frontier=nonempty;observations=disposed

## Observations

1. WS 全量复跑预算边界：首跑 /tmp/p2a-f2-workspace.log 在 2h 超时仍处编译态（0 条 test result）；恢复跑 /tmp/p2a-f2-workspace2.log 至报告时点仍在编译（0 条 test result、0 编译错误、进程在跑）；scoped 五 crate 门禁 /tmp/p2a-f2-scoped.log 被同一构建目录锁阻塞，等待 25 分钟预算内未出 SCOPED= 结果。故本轮未观测到任何 workspace 全量 exit 0，也未观测到 6 红复现；按包络冻结的 W5-EV110 基线归属判 e，复跑状态如实记录，不作绿判。
2. a 项的日志缺失：包络引用的四台运行日志（p2a-q10-aoi、p2a-q12-pasture、p2a-same-artifact-srpg、p2a-same-artifact-bishop）在 /tmp 已不存在，仅 artemis q17 日志在位。四台结论改由证据目录 tsv（运行产物：sha 绑定 + 状态列无 failed）与台账 EV111/112/115 承担；建议后续把运行日志随证据目录归档，避免 /tmp 清理造成被引证据缺口。
3. c 的根因是本地 ref 与远端实头漂移：/tmp/wt-integration 的 refs/remotes/origin 指向 2026-12-11 00:33–00:58 的旧头（2abd45dc 等），而远端实头为 07:31–15:14 推送的最终头（51d73166 等，与台账 EV114/EV115 一致）。实现者的零命中扫描与派发探针均落在旧头面；以实头复扫即暴露 pasture 四行残留。该漂移也解释了台账"单引擎单提交"与实头两笔（aoi/artemis）的出入——两笔中较早一笔的终树增量已被后续清洗提交矫正，但分支历史仍含旧 diff。
4. python 排除面时点：两未跟踪模块在门禁运行后（19:23 提交 77ea4c8）已入版本库且实跑全绿；下一轮发现式全测宜不再按名排除，直接全绿计数（当前应为 660 例量级）。
5. probe 预算：包络定每不变量至多 3 探针、总工具调用至多 50；c 面因本地 ref 漂移追加了远端头比对探针（ls-remote、gh pr view/diff、逐提交扫描），实耗超出总预算，如实记此偏差；其余不变量在预算内。
