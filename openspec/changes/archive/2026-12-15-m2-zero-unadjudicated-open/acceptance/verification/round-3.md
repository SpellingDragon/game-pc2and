verifier: 独立只读审计子代理（非实施者）
scope: OpenSpec 变更 m2-zero-unadjudicated-open 的 S5 规划语义独立审查 round-3（只读、首次接触、无历史上下文），重点验真上轮剩余阻塞「01.1 见证测试要求五份生成文档带标记 ↔ W2 账本叶写 docs 投影」是否闭合，并复查 04.2 closure 清理、04/03 域 spec 需求名逐字一致、04.1 负锚钉死真实拒收错误
inputs: 仓库根 /Users/pengweiye/Documents/codes/game-pc2and 下 openspec/changes/m2-zero-unadjudicated-open 的 plan.json、proposal.md、design.md、tasks.md、ORCHESTRATION.md、四域 proposal/design/tasks/specs/acceptance（closure.tsv、derived.tsv）、acceptance/claims.tsv、acceptance/red/m2-open-census-day1.log、acceptance/verification/envelope-3.md 与 round-1.md、review-checklist.md、主 spec openspec/specs/delivery-gate/spec.md 与 glyph-control-and-l10n-guard/spec.md；引擎基线 /private/tmp/wt-m2-eng（HEAD a877e9ff，clean）的 docs/native-api 五台引擎文档与 tools/native_api_inventory.py；tests/test_open_census_*.py、tests/test_zero_open_gate.py、tests/test_resource_preprocess.py、tests/test_delivery_path.py 与 skills/pc2android/scripts/open_census.py 骨架
not-given: S6 实现期代码与测试落账、acceptance/red-logs 与 acceptance/mutations 产物、runtime-evidence.tsv 内容、LOGICAL_PLAN.html 逐决策单元复算、引擎仓 cargo 编译与测试、真机证据、round-2/3 报告尚未落盘
commands:
- bash $S/validate.sh top $C exit=0
- bash $S/validate.sh orch $C exit=0
- bash $S/validate.sh review $C exit=0
- bash $S/validate.sh witness $C exit=0
- bash $S/validate.sh comments $C exit=0
- bash $S/validate.sh claims $C s5 exit=0
- bash $S/validate.sh sub $C/changes/01-docs-and-inventory exit=0
- bash $S/validate.sh sub $C/changes/02-long-tail exit=0
- bash $S/validate.sh sub $C/changes/03-shared-layer exit=0
- bash $S/validate.sh sub $C/changes/04-zero-open-gate exit=0
- bash $S/validate.sh closure $C/changes/01-docs-and-inventory exit=0
- bash $S/validate.sh closure $C/changes/02-long-tail exit=0
- bash $S/validate.sh closure $C/changes/03-shared-layer exit=0
- bash $S/validate.sh closure $C/changes/04-zero-open-gate exit=0
- bash $S/validate.sh closure $C exit=0
- python3 $S/closure.py $C exit=0
- python3 $S/anchors.py domain $C/changes/01-docs-and-inventory exit=0
- python3 $S/anchors.py domain $C/changes/02-long-tail exit=0
- python3 $S/anchors.py domain $C/changes/03-shared-layer exit=0
- python3 $S/anchors.py domain $C/changes/04-zero-open-gate exit=0
- python3 $S/anchors.py top $C exit=0
- python3 $S/verify.py $C s5 exit=0
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v exit=1
- grep -nE 'mock|monkeypatch|patch' tests/test_open_census_core.py exit=1
- python3 plan.json 探针：01.1/01.2/01.3/02.1/02.2/02.4 depends_on、goal、touches exit=0
- grep -c '^04.2' acceptance/closure.tsv exit=1
- shasum -a 256 acceptance/verification/envelope-{1,2,3}.md 与 round-1.md exit=0
- git -C /private/tmp/wt-m2-eng status --short exit=0
- git status --short exit=0
- 引擎基线五份 docs/native-api 标记计数与 --check 逻辑静态核对 exit=0
frontier: - b 不变量「01.1 仅见证 profile 工具面、无未声明环」→ 证据：plan.json 01.1 touches 仅 tools/native_api_inventory.py 与 tests/test_open_census_inventory.py、depends_on 空、goal 写「不改写引擎 docs 投影」，01.2/01.3/02.1/02.2/02.4 depends_on 均含 01-docs-and-inventory#01.1，但 01.1 冻结正锚 tests/test_open_census_inventory.py:49-53 仍断言 docs/native-api/{aoi,pasture,srpgstudio,artemis,bishop}.md 均含 GENERATED DISPATCH TABLES 注释标记（基线实测 marker_count：aoi=1、pasture=0、srpgstudio=0、artemis=0、bishop=0），且负锚 test_inventory_rejects_drift:84-94 要求 clean 副本 native_api_inventory.py --check exit 0（generate() 会重写五份引擎文档与 docs/native-api/README.md，README.md 不在任何叶 touches/closure，grep=0）→ 01.1 仍须等 W2 叶写的 pasture/artemis/srpgstudio/bishop 文档带标记并同步 --check 绿，W2 叶又显式等 01.1，环实质未断且 goal 所称「夹具见证」与实测读真实引擎仓文档的锚不符 → 处置：把 01.1 正/负锚改为纯夹具（不读 docs/native-api 五份文档与真实 --check），或把 docs/native-api 五份文档及 README.md 纳入 01.1 touches/closure，或调整依赖方向，改后重跑 osmp/看板并复审； - c10 α⁻ 不变量「04.1 拒收负锚钉死真实拒收错误（不得被 NotImplementedError 空转通过）」→ 证据：骨架 skills/pc2android/scripts/open_census.py:12-21 三个函数均抛 NotImplementedError，tests/test_open_census_core.py:92/108/153 用 except (ValueError, RuntimeError) 捕获（NotImplementedError 是 RuntimeError 子类）后置 report=None 并跳过断言，实测 test_census_rejects_unknown_category_and_missing_evidence ... ok、test_live_census_rejects_tier_exemption ... ok（Ran 4 tests，FAILED failures=1 errors=1，两负锚在未实现骨架上空转通过）→ goal/proposal/tasks 的表述与冻结锚行为矛盾，负锚未钉死真实拒收错误 → 处置：负锚改为 assertRaises(ValueError 或具名异常类) 并校验拒绝消息/错误字段，或显式排除 NotImplementedError；同名 except (ValueError, RuntimeError) 模式在 aoi/artemis/bishop/pasture/srpgstudio/vocab/willplus/preprocess/release 等负锚普遍存在，逐域复核是否同样空转
verdict: 阻塞
envelope: acceptance/verification/envelope-3.md sha256=f72ce981e1189dda97d5435c91415c4b5435c23b97b55249e87dec56e0a60c89
observations: 04.2 已从 top 与 04 域 closure.tsv 移除（grep -c '^04.2'=0，closure 产品叶覆盖 12、04 域 3）；04 域 MODIFIED 需求名「零 M1 具名 Open 静态与证据硬门禁」与主 spec 逐字一致，03 域 MODIFIED 需求名与主 spec C37 逐字一致；04.1 goal 文本已写「拒收负锚钉死真实拒收错误（不得被 NotImplementedError 空转通过）」但锚未落实（见 frontier 第 2 条）；首日红日志为 4 FAIL 缺 open_census.py，与当前红形态（1 ERROR NotImplementedError、1 FAIL 缺 live ledger、2 负锚空转 ok）不同；tests/test_open_census_release.py 同时定义 rejects 与 reject 两个同名变体（仅 reject 入 tasks/claims）；03.2 closure 入口 crates/crysirror-bishop/src/adapter.rs#BishopVm 在基线存在（6 处），01.3 tasks 消费者锚 host_map.rs#NATIVE_TAGS 与 closure entry_symbol Route 在基线均存在；envelope-3 哈希实测匹配，verify.py s5 本轮仅校验到 round-1.md（其包络 envelope-1.md 哈希 f60f7517dfae 匹配）
convergence: envelope-covered=yes;prior-root-causes=open;frontier=open;observations=recorded
- a: CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v 实测 exit=1，Ran 4 tests，ERROR NotImplementedError（open_census.py:13 load_ledger）、FAIL 缺 crates/crysirror-aoi/open-ledger.tsv、2 负锚 ok；grep mock/monkeypatch/patch exit=1 无匹配；acceptance/red/m2-open-census-day1.log 在档含 4 FAIL；引擎 worktree HEAD a877e9ff、git status --short 为空
- b: top/orch/review/witness/comments/claims s5、四域 sub 与 closure、closure.py、四域 anchors domain 与 anchors top 实测全 exit=0；plan.json 01.1 touches 仅两文件、depends_on 空，01.2/01.3/02.1/02.2/02.4 depends_on 均含 01-docs-and-inventory#01.1（tasks.md ⇥ 同）；但 01.1 正锚仍断言五份 docs 带标记（基线仅 aoi 有标记，另四份 0）且负锚要求真实 --check 绿，环未闭合，见 frontier 第 1 条
- c: 04 域与 03 域 spec 均以 MODIFIED/ADDED 显式 c7 裁决，MODIFIED 需求名与主 spec 逐字一致；04.2 已从 closure.tsv 移除（grep -c '^04.2' exit=1 为 0 行），closure.py 产品叶覆盖 12；plan.json ADR-1..4 在场，LOGICAL_PLAN.html 在场；04.1 goal 文本已更新但冻结负锚空转，见 frontier 第 2 条
- d: 必答一问以单层零未裁定门禁、五类终态、preprocess-substitute 绑定与 tier_exempt 拒绝作答，无分层豁免残留；04 域 forbidden 禁止保留 M2 分层豁免分支；但 test_live_census_rejects_tier_exemption 当前亦因捕获 NotImplementedError 而空转 ok，负锚钉死能力未成立
