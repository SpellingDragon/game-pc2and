# 审核包络 r4（m2-zero-unadjudicated-open S5 round-3 阻塞修复复审，由 Ω 冻结）

- changed: tests/test_open_census_*.py 共 11 个测试文件（10 个模块负锚先重新抛 NotImplementedError 并收窄拒收异常、inventory 两测改 importlib TITLES + tempfile 夹具不再读真实 docs/--check）; plan.json 与派生四件套未变（语义哈希 043ea595fbbfbde16b83217d4591b87747bea1c0d664d0c30c7a5dc063901538）
- invariants:
    - a 首日直译症状锚在 fork 基线 v2.8.2 上存在且为红：CRYSIRROR_SOURCE=/private/tmp/wt-m2-eng python3 -m unittest tests.test_open_census_core -v 非零退出含失败标记（现为 failures=1 errors=3，四例全部红/错），测试无 mock，红日志 acceptance/red/m2-open-census-day1.log 在档
    - b 15 个 tests/test_open_census_*.py 模块在基线全部 RED；负锚显式排除 NotImplementedError 空转（先 except NotImplementedError: raise 再收窄 except (ValueError, KeyError) 且 else self.fail）；01.1 两测仅 importlib 读 TITLES 与 tempfile 夹具，不读真实 docs/native-api 文件也不对真实仓跑 --check；claims s5/closure/anchors/sub 门 exit 0
    - c 04/03 域 spec 的 c7 显式裁决、ADR-1..4、closure 产品叶覆盖 12 与 04.2 移除行保持；LOGICAL_PLAN.html 在场
    - d 必答一问以单层零未裁定门禁、五类终态、preprocess-substitute 绑定与 tier_exempt 拒绝作答，负锚已钉死真实拒收而非空转
- exclusions: 实现期叶代码、变异补丁与真机证据属 S6/F 阶段；openspec archive 属法定停点待用户明示；引擎仓 wt-m2-eng 为 clean 基线 a877e9ff；主仓工作区另有并行无关变更的未跟踪文件（openspec/changes/render-evidence-delivery-gate/、skills/pc2android/scripts/render_evidence.py、docs/rendering-evidence-regression.md 及 pc2android.py 既有改动）不属本变更、不参与本轮判定
- probe-budget: 只读核查至多 8 条：逐模块红测 exit（15）、core 红形态、grep 异常收窄模式、inventory 测试体、closure/claims/verify 门输出
- stop: 不变量 a-d 各附实测凭据行，frontier 空且 verdict 放行后交人类签字检查点
