# 审核包络 r11（F 阶段末轮二，冻结于派发前，R41）—— round-10 资产面 blocker 修复后的复验

- changed: round-10 的 blocker 修复面——PR #53（pasture，head `bde0026b`）将 4 行 `EXE="$HOME/Downloads/game-解压/M/07/game.exe"` 替换为 `EXE="<game-root>/game.exe"`（docs/native-api/pasture.md:705/898/1115/1366），并清除文中 `/tmp/wt-integration`、`/tmp/p2a-*.log` 类工作路径（改为通用临时日志名）；其余四张 PR 无需改动
- invariants:
  - a 五台同件交付零失败：各证据 tsv 的 artifact sha 与 installed sha 相同，且台账/步骤 tsv 记录零失败与四面计数
  - b F1 契约 diff=∅：五张 PR 对共享 crate（crysirror-core、crysirror-runtime、crysirror-text）零文件改动（以提交自身文件清单为准，非对 moving upstream/main 的 diff）
  - c PR 资产面：五张 PR 的现行 head 增行不含游戏名、个人绝对路径（含 `$HOME/Downloads`、`~/Downloads`、`/Users/`、`/tmp/wt-*`）与剧情/界面原文
  - d Downloads 即验收工件：五件 sha 与证据 tsv / 台账逐字节一致
  - e F2 门禁：python 发现式全测 exit 0（含此前红锚模块，具名排除撤销）；CrySirror 侧门禁记录 workspace 全量的代价瓶颈与既有红集归属（6 个 bgi-integrated 基线漂移），并以五引擎合一作用域命令给出可观察 exit
  - f 计划 DoD（D5a）：五台交付验收通过即引擎接入成功（台账 W5-EV111–115；Downloads 五件在位）
- exclusions: 6 个 crysirror-bgi-integrated 基线漂移测试（归属 W5-EV110：本计划各分支对该 crate `git diff` 为零）；设备门控 skip 38 项（环境跳）；round-1..round-10 报告正文（round-10 的 blocker 以本包络修复面为准复验，旧轮不重审）；workspace 全量复跑不设完成时限（代价瓶颈见 e）
- probe-budget: 每不变量 ≤3 个探针，总工具调用 ≤55
- stop: 任一不成立即 blocker 入 frontier；全部成立则 frontier 空、verdict 放行、convergence 依次 yes/closed/empty/disposed
- a: 证据 tsv：`/tmp/evidence-delivery-{aoi,pasture,artemis}/delivery-evidence.tsv`（artifact=installed 同 sha）；SRPG/Bishop 同件记录见台账 W5-EV104/107 与 `/tmp/evidence-delivery-srpgstudio|bishop/delivery-evidence.tsv`；运行日志现存 `/tmp/p2a-q17-artemis.log`（artemis:0，11/27），q10/q12 日志已被临时目录清理，tsv 与台账为绑定证据
- b: 五分支各提交 `git show --name-only -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text` 为空（本地与 live head 双证；注意以 `git ls-remote` 核 live head）
- c: 五 PR 现行 heads（aoi `51d73166`、artemis `1537b766`、pasture `bde0026b`、srpg `1d9e3e48`、bishop `7002146b`）`git show` 增行扫描（游戏名/路径/原文词表含 `$HOME/Downloads|~/Downloads|/Users/|/tmp/wt-`）零命中；round-10 命中的 pasture 4 行已修
- d: ~/Downloads 五件 sha：Dragon `19958bb2…`、被隔离的人们 `0258071f…`、新説魔法少女 `2d1ab4eb…`、黒の教室 `1ddd466b…`、七人の孕女 `18db23ed…`
- e: `/tmp/p2a-f2-python3.log`：Ran 660 tests，OK（skipped=38），exit 0（无排除）；`/tmp/p2a-f2-scoped2.log`：五引擎合一 `cargo test --release -p …`（记录 SCOPED exit）；workspace 全量两次尝试均因整仓 release 编译超 2 小时预算被止（0 test result；基线红集取自 W5-EV110 全量结果、6 例具名排除）
- f: 台账 W5-EV111–115 五条在场；Downloads 五件在位（`ls ~/Downloads/*CrySirror.apk` 五件）
