verifier: 独立只读审计子代理（非实施者）
scope: 对 OpenSpec 变更 m2-zero-unadjudicated-open 进行 S5 规划语义独立审查 round-4（只读、首次接触、无历史上下文），逐条验真 round-3 的两条前沿阻塞：01.1 的锚测试改为通过 importlib 读取 TITLES，并使用 tempfile 夹具，以消除成环；负锚先重新抛出 NotImplementedError，再收窄为拒收异常，确保 15 个模块在基线整体为 RED；同时复核 envelope-4 覆盖、门禁与闭包一致性
inputs: 仓库根 /Users/pengweiye/Documents/codes/game-pc2and 下 openspec/changes/m2-zero-unadjudicated-open 的 plan.json、proposal.md、design.md、tasks.md、ORCHESTRATION.md、四域 proposal/design/tasks/specs/acceptance（closure.tsv、derived.tsv）、acceptance/claims.tsv、acceptance/verification/envelope-4.md 与 round-1/round-3.md、acceptance/red/m2-open-census-day1.log、.osmp/compiled-manifest.json、LOGICAL_PLAN.html；review-checklist.md；主 spec openspec/specs/delivery-gate/spec.md 与 glyph-control-and-l10n-guard/spec.md；基线 /private/tmp/wt-m2-eng（HEAD a877e9ff，clean）的 tools/native_api_inventory.py 与闭包入口符号；15 个 tests/test_open_census_*.py 模块与 skills/pc2android/scripts/open_census.py 骨架
not-given: S6 实现期代码与账本/文档落账、acceptance/red-logs 与 mutations 产物、runtime-evidence.tsv 内容、LOGICAL_PLAN.html 逐决策单元复算、引擎仓 cargo 构建与测试、真机证据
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
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_aoi -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_pasture -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_srpg -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_artemis -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_bishop -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_willplus -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_vocab -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_glyph -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_snapshot -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_preprocess -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_delivery -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_release -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_evidence -v exit=1
- CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_inventory -v exit=1
- grep -nE 'except NotImplementedError' tests/test_open_census_*.py | wc -l exit=0
- grep -nE 'RuntimeError' tests/test_open_census_*.py exit=1
- grep -nE 'mock|monkeypatch|patch' tests/test_open_census_*.py exit=1
- grep -nE 'docs.*native-api|--check' tests/test_open_census_inventory.py exit=0
- grep -c '^04.2' acceptance/closure.tsv exit=1
- shasum -a 256 acceptance/verification/envelope-4.md exit=0
- git -C /private/tmp/wt-m2-eng status --short exit=0
- git status --short exit=0
frontier: 空
verdict: 放行
envelope: acceptance/verification/envelope-4.md sha256=6b1341b02aa8acb0d90fc7af216a3803213ead5711619c2f401292a7ef0cd430
observations: round-3 阻塞 1 已闭合：tests/test_open_census_inventory.py 经 importlib 加载基线 tools/native_api_inventory.py 断言 TITLES 为 dict 且含 aoi/pasture/srpgstudio/artemis/bishop，负锚建 tempfile 夹具（fixture_root/crates/crysirror-aoi/src/syscalls.rs 与 fixture_root/docs/native-api/aoi.md），先跑 --help 探测，有 --root 则 --root fixture_root --check，否则把脚本复制到 fixture_root/tools 并在夹具 cwd 跑 --check，不读真实 docs/native-api 文档也不对真实仓跑 --check；基线因缺 tree_sitter 以 SystemExit 呈 errors=2 如实 RED；round-3 阻塞 2 已闭合：10 个含负锚模块均先 except NotImplementedError: raise 再收窄 except (ValueError, KeyError) 且 else 用 self.fail，grep RuntimeError 无匹配，core 红形态四例全非 ok（failures=1 errors=3），15 模块逐跑全 exit=1；envelope-4 哈希实测匹配，.osmp/compiled-manifest.json semantic_sha256=043ea595fbbfbde16b83217d4591b87747bea1c0d664d0c30c7a5dc063901538 与包络一致；closure top 12 产品叶、04.2 已移除，04/03 域 c7 显式裁决且 MODIFIED 需求名与主 spec 逐字一致，claims 与 plan verify 测试名全部存在；小观察已处置：inventory 漂移负锚以非零退出且不含缺依赖消息判拒收，夹具崩溃也可非零退出，因缺依赖消息守卫在场且 S6 由 01.1 落实夹具兼容脚本，不阻 S5；release 同时保留 rejects/reject 两个别名测试（claim 选用 reject），非阻塞
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed
- a: CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v 实测 exit=1，Ran 4 tests，FAILED failures=1 errors=3（3 例 NotImplementedError ERROR、1 例缺 crates/crysirror-aoi/open-ledger.tsv FAIL，四例全非 ok）；grep mock|monkeypatch|patch exit=1 无匹配；acceptance/red/m2-open-census-day1.log 在档；git -C /private/tmp/wt-m2-eng status --short exit=0 输出空，HEAD a877e9ff
- b: 阻塞 1 验真：tests/test_open_census_inventory.py:24-49 经 importlib 读基线 tools/native_api_inventory.py 断言 TITLES dict 含五引擎键，:68-122 tempfile 夹具建 fixture crates/crysirror-aoi/src/syscalls.rs 与 fixture docs/native-api/aoi.md，grep docs.*native-api|--check 仅命中夹具行 75/98/104/116，无真实 docs 读取、无真实仓 --check；inventory 基线 exit=1 errors=2（缺 tree_sitter 的 SystemExit）；阻塞 2 验真：grep except NotImplementedError 计数 10，10 模块均先重抛再收窄 (ValueError, KeyError) 并于 else self.fail，grep RuntimeError exit=1 无匹配，15 模块逐跑全 exit=1（各 Ran 2-4 tests 全 FAILED）
- c: top/orch/review/witness/comments/claims s5 全 exit=0；四域 sub/closure 与 validate.sh closure top 全 exit=0；closure.py exit=0；四域 anchors domain 与 anchors top 全 exit=0；verify.py s5 exit=0；closure.tsv 产品叶 12 行、grep -c '^04.2' exit=1 输出 0；04/01/02/03 域 closure 分别 3/3/4/2 行；四域 closure entry_symbol 在基线源码均存在；claims 与 plan verify 的测试方法名全部命中
- d: 必答一问以单层零未裁定门禁、五类终态、preprocess-substitute 绑定与 tier_exempt 拒绝作答；04 域 forbidden 禁止 M2 分层豁免分支；04.1 goal 与负锚一致排除 NotImplementedError 空转；envelope-4.md shasum exit=0 输出 6b1341b02aa8acb0d90fc7af216a3803213ead5711619c2f401292a7ef0cd430 与契约一致；git status --short exit=0 含本变更 17 个未跟踪路径（15 测试模块、open_census.py 骨架、openspec/changes/m2-zero-unadjudicated-open/）及并行无关改动（render-evidence-delivery-gate、render_evidence.py、render-evidence-regression.md、pc2android.py、test_delivery_path.py）
