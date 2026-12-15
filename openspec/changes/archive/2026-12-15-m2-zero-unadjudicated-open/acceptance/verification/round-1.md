verifier: 独立只读审计子代理（非实施者）
scope: OpenSpec 变更 m2-zero-unadjudicated-open 的 S5 规划语义独立审查（只读、首次接触、无历史上下文）
inputs: openspec/changes/m2-zero-unadjudicated-open 下 plan.json、proposal.md、design.md、tasks.md、ORCHESTRATION.md、changes/01-docs-and-inventory 与 02-long-tail 与 03-shared-layer 与 04-zero-open-gate 的 proposal/design/tasks/specs、acceptance/claims.tsv、closure.tsv、derived.tsv、red/m2-open-census-day1.log、verification/envelope-1.md（sha256 实测匹配）；review-checklist.md；主 spec openspec/specs/delivery-gate/spec.md、glyph-control-and-l10n-guard/spec.md 需求标题；引擎 worktree /private/tmp/wt-m2-eng（HEAD a877e9ff clean）；tests/test_open_census_*.py 15 模块与骨架 skills/pc2android/scripts/open_census.py
not-given: S6 实现期代码与测试落账、acceptance/mutations 与 red-logs 产物（尚未生成）、runtime-evidence.tsv 内容、LOGICAL_PLAN.html 的 7 决策单元 22 焦点逐项复算、主 spec 全文逐条细读、引擎仓 cargo test 与依赖闭包实测、真机证据复核
commands:
```
shasum -a 256 openspec/changes/m2-zero-unadjudicated-open/acceptance/verification/envelope-1.md exit=0
bash $S/validate.sh top $C exit=0
bash $S/validate.sh orch $C exit=0
bash $S/validate.sh review $C exit=0
bash $S/validate.sh witness $C exit=0
bash $S/validate.sh comments $C exit=0
bash $S/validate.sh claims $C s5 exit=0
bash $S/validate.sh sub $C/changes/01-docs-and-inventory exit=0
bash $S/validate.sh closure $C/changes/01-docs-and-inventory exit=0
python3 $S/anchors.py domain $C/changes/01-docs-and-inventory exit=0
bash $S/validate.sh sub $C/changes/02-long-tail exit=0
bash $S/validate.sh closure $C/changes/02-long-tail exit=0
python3 $S/anchors.py domain $C/changes/02-long-tail exit=0
bash $S/validate.sh sub $C/changes/03-shared-layer exit=0
bash $S/validate.sh closure $C/changes/03-shared-layer exit=0
python3 $S/anchors.py domain $C/changes/03-shared-layer exit=0
bash $S/validate.sh sub $C/changes/04-zero-open-gate exit=0
bash $S/validate.sh closure $C/changes/04-zero-open-gate exit=0
python3 $S/anchors.py domain $C/changes/04-zero-open-gate exit=0
python3 $S/closure.py $C exit=0
python3 $S/anchors.py top $C exit=0
CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v exit=1
grep -nE 'mock|monkeypatch|patch' tests/test_open_census_core.py exit=1
git -C /private/tmp/wt-m2-eng status --short exit=0
git -C /private/tmp/wt-m2-eng log --oneline -2 exit=0
grep -rnE 'ADDED|MODIFIED|REMOVED|^### Requirement|## Requirements' $C/changes $C/specs exit=1
```
frontier: c7 能力重叠未裁决→主 spec openspec/specs/delivery-gate/spec.md 已含 [C4] 旧包移出、[C5] 零 M1 具名 Open 静态与证据硬门禁、[C6] 五平面真机交互验收，而 changes/04-zero-open-gate/specs/delivery-gate/spec.md 在同名 capability 下以 [C1]-[C6] 声明场景，[C4]/[C5]/[C6] 与主 spec 撞号且全文件无 ADDED/MODIFIED 标记，design.md 与 04 域 proposal/design grep 无任何主 spec 同名能力裁决或旧条款保留/改写说明→在 design 补 c7 三选一显式裁决（扩展 MODIFIED delta 并写明旧 [C4]-[C5]-[C6] 条款处置）后交 S6； c7 新能力重叠未裁决→新 capability shared-layer-glyph-and-snapshot 的 [C16] GlyphRun 控制字符过滤与主 spec openspec/specs/glyph-control-and-l10n-guard/spec.md [C37] CrySirror 引擎侧 GlyphRun 控制字符零崩溃防御同域，design 无「不重合理由」记录→在 design 增补不重合裁决（共享布局过滤 vs 引擎侧过滤）或改挂该主 capability 的 delta； c1/r2 叶 01.1 写面与依赖不闭合→plan.json 01.1 goal 要求派发清册投影与状态列由账本驱动、closure.post_disk 写明生成仅写 docs/native-api 投影文件，但 touches 仅 tools/native_api_inventory.py 与 tests/test_open_census_inventory.py，未含 docs/native-api/{aoi,pasture,srpgstudio,artemis,bishop}.md（分别归 01.2/01.3/02.1/02.2/02.4），且 depends_on 为空而账本在 W2 才建立，存在隐藏依赖→把 docs/native-api 投影文件纳入 01.1 touches 或显式改由各账本叶生成并补依赖与波次； c12/c13 closure 入口错绑→closure.tsv 03.2 写面仅 crates/crysirror-bishop/SATD.md、crates/crysirror-bishop/open-ledger.tsv、docs/native-api/open-adjudication.md、tests/test_open_census_snapshot.py（不含 open_census.py），entry_file 却为 skills/pc2android/scripts/open_census.py#scan_engine（04.1 叶产物），post_* 描述与入口脱节；04.2 写面仅 tests/test_open_census_core.py 与 tests/test_zero_open_gate.py 却以他叶入口 unadjudicated 记为产品叶，而同为文档/账本/测试型的 01.4/02.5/04.5/04.6 未入 closure→03.2 改绑真实生产入口（如 crates/crysirror-bishop/src/adapter.rs#snapshot）或判非产品叶，04.2 标明纯测试叶，统一产品叶口径
verdict: 部分
envelope: acceptance/verification/envelope-1.md sha256=f60f7517dfae0d5d6d3d5fcfd0831c506c7d2428561b867d8ac8f7295b0e569b
observations: 04.1 接口骨架与冻结锚不咬合（tests 的 CANONICAL_CATEGORIES 用 unreachable 且全 8 个引擎测试与 vocab 测试同用，骨架 CATEGORIES 用 statically-unreachable；测试 load_ledger(ledger) 单参而骨架 load_ledger(root, engine) 双参致两测 TypeError；plan 端口符号未列 load_ledger 而 derived.tsv invalidated_by 记为 load_ledger）; 首日红日志与当前红原因不同（red 日志 4 FAIL 均为缺 open_census.py，现运行 2 FAIL CATEGORIES 不等加 2 ERROR TypeError，仍红但 04.1 落实现须对齐）; C1 与设计及 delta 文案含笔误「扫描 e mi 引擎清册」; 03.1 closure 入口选 crates/crysirror-scene/src/layer.rs#Paint（保留防线）而行为增量在 crates/crysirror-text layout 过滤，入口未指向新增过滤点; r1 症状锚 tests.test_open_census_core 为扫描器夹具与 live 账本零未裁定断言，未走交付门禁生产消费者，偏工程重述; 探针预算止于 8 条，主 spec glyph-control-and-l10n-guard 仅核需求标题未读正文、LOGICAL_PLAN.html 的 7 单元 22 焦点未复算
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=open;observations=open
- a: 症状锚 CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v 实测 exit=1，输出 Ran 4 tests、FAILED (failures=2, errors=2) 含 FAIL/ERROR 标记；grep mock/monkeypatch/patch 实测 exit=1 无匹配；acceptance/red/m2-open-census-day1.log 在档且含 4 FAIL；/private/tmp/wt-m2-eng git status --short 为空、HEAD a877e9ff
- b: top/orch/review/witness/comments/claims s5 与四域 sub/closure/anchors 及 closure.py、anchors.py top 实测全 exit=0；C1-C17 的 test 方法与类在 15 个 tests/test_open_census_*.py 中逐一在场（含 test_release_docs_reject_tier_exemption_claim）；tasks.md 的正锚/负锚/消费者锚与 plan.json、claims.tsv 逐字一致；但 closure 入口语义错绑见 frontier（03.2/04.2）
- c: plan.json 含 ADR-1 至 ADR-4，每条有 decision、rejected_alternatives、tradeoff，覆盖五类终态、资源预处理替代、共享层预批 ADR 公共 PR、跨仓见证；design.md 与 04 域文档完整展开；LOGICAL_PLAN.html 在场；7 决策单元 22 焦点未在探针预算内逐项复算
- d: plan.json 必答一问答「不会」，以 SM-OPEN-ROW 五终态、未裁定数为 0 才放行、C1-C4 单层零未裁定与 tier_exempt 拒绝（tests/test_open_census_core.py:134 test_live_census_rejects_tier_exemption）作答；04 域 forbidden 明确禁止保留 M2 分层豁免分支；design/plan 未见分层豁免残留，但主 spec 旧 [C5] 零 M1 具名 Open 条款与单层规则的衔接未裁决（见 frontier 第 1 条）
