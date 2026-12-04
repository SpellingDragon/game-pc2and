verifier: post-wave-verifier r13（独立，≠实施者，≠编排者，只读；临时产物仅写 /tmp/studio-options-r13/）
scope: fix12 后窄复核（r12 三 frontier 关闭实证）：F1 QLIE 实跑 plan 门（flag 与 config 双变体经生产入口 run_pipeline、原生工具链零触碰、stage_crysirror_game 全部生产调用点门控核查）、F2 干净机器非 dry export（parse_args 短路、全新 out 目录零 staging 零构建）、F3 树内导出拒止（子目录/根/父目录三边界 × dry 双态）与空模板排序（全空/部分填 1/部分填 3 对子目录真表三变体）、obs1 QLIE hymt3 路线 config model/cache/server/workers 全键消费；四不变量回归（p2/p3b 全绿、全量套件唯一 W4 预期红、门禁六组 exit 0、两模块 3× 稳定）
inputs: 生产码 skills/pc2android/scripts/{pc2android.py, workbook_template.py, hymt3_settings.py}；锚 tests/test_localization_defaults.py（fix12 节五枚＋改名一枚）与 tests/test_workbook_template.py；r12 探针 /tmp/studio-options-r12/{probe_common, probe_p1, probe_p2, probe_p3b, probe_p5}.py 及其复跑日志；r12 报告 acceptance/verification/round-12.md；自写探针 /tmp/studio-options-r13/{probe_r13_a, probe_r13_b}.py 与 r13a/r13b/p1/p2/p3b/p5/discover-tests/discover-desktop/anchors7/defaults-1..3/wbtmpl-1..3/closure-×4/review/claims 各日志
not-given: 历史 round-1..11 报告未重读；W4 在途文档（README 双语 config.json 段）不在包络；范围外并发改动（save_pipeline_merged 等）未审；真实网络与 Windows/WPF 行为不在本机（未设 PC2A_NETWORK_TEST）；probe_p3a/p4/p6 未复跑（其钉旧行为行按已知伪影处置，真值由自写探针覆盖）
commands: 共 21 条，逐条记实际 exit 码
- python3 -m unittest discover -s tests → exit 1（321 测，唯一红 test_readme_documents_windows_gui 归 W4 预期，skipped=21）
- python3 -m unittest 七枚锚点名（fix12 五新＋test_translation_cache_is_keyed_by_rows＋test_workbook_template_round_trips_through_loader）→ exit 0（Ran 7 OK）
- python3 -m unittest discover -s desktop/tests → exit 0（17 测 OK）
- python3 -m unittest tests.test_localization_defaults（第 1 遍）→ exit 0
- python3 -m unittest tests.test_localization_defaults（第 2 遍）→ exit 0
- python3 -m unittest tests.test_localization_defaults（第 3 遍）→ exit 0
- python3 -m unittest tests.test_workbook_template（第 1 遍）→ exit 0
- python3 -m unittest tests.test_workbook_template（第 2 遍）→ exit 0
- python3 -m unittest tests.test_workbook_template（第 3 遍）→ exit 0
- python3 /tmp/studio-options-r12/probe_p2.py → exit 0（SUMMARY total=16 failed=0，F2 单一发现器五面无回归）
- python3 /tmp/studio-options-r12/probe_p3b.py → exit 0（SUMMARY total=49 failed=0，非 RPGM 七引擎拒止矩阵无回归）
- python3 /tmp/studio-options-r12/probe_p1.py → exit 1（预期崩溃：29 枚 PASS 后于 probe 行 154 经 run_crysirror_pipeline 撞 pc2android.py:10727 的具名 RuntimeError，即 F1 修复本体；此前唯一 FAIL 为直调 stage 绕过门的已知伪影）
- /usr/bin/python3 /tmp/studio-options-r12/probe_p5.py → exit 1（11 PASS；两 FAIL 皆已知：staging 行系探针 A–C 段先行 dry-run 污染同一 out 目录之次序伪影，树内导出行 exit=1 无文件系 F3a 预期翻转）
- python3 /tmp/studio-options-r13/probe_r13_a.py → exit 0（SUMMARY total=21 failed=0：A1 config 变体具名拒绝且工具链零调用、A2 flag 变体同、A3 hymt3/workbook/auto 三合法路线过门达工具链哨兵、A4 全新 out 目录 export 零工具链零 staging 零构建、A5 config model/cache/server/workers/target_language/adapter 全键达 prepare_hymt3_catalog 且 meta json 落盘）
- python3 /tmp/studio-options-r13/probe_r13_b.py → exit 0（SUMMARY total=18 failed=0：B1 根空模板不压根真表且 dry 门报真表且实跑译出 你好、B2 部分填 1 负于子目录 2、B3 部分填 3 胜子目录 2、B4 全空表非候选且显式 workbook 具名拒绝、B5 子目录与根双态拒止哈希不变父目录成功、B6 www 观察项）
- bash validate.sh closure changes/00-catalog → exit 0（PASS closure:全部账项在场）
- bash validate.sh closure changes/01-defaults → exit 0（PASS closure:全部账项在场）
- bash validate.sh closure changes/02-rpgm-translation → exit 0（PASS closure:全部账项在场）
- bash validate.sh closure changes/03-docs → exit 0（PASS closure:全部账项在场）
- bash validate.sh review（D）→ exit 0（PASS sub:αᶜ）
- CLAIMS_SRC=skills/pc2android/scripts bash validate.sh claims D s5 → exit 0（PASS claims:C19 pending→叶 03-docs#03.3）
frontier: 空
observations: 1. F1 关闭实证链完整：pc2android.py:10727 plan_localization 先于 10728 ensure_crysirror_toolchain；flag 与 config 两变体经 run_pipeline 皆具名 RuntimeError 且工具链 mock 零调用；grep 全仓确认 stage_crysirror_game 生产调用点仅 10645（prepare_crysirror_project，仅在 10727 门后之 10736 到达）与 10719（dry 分支，10718 先算 plan），无旁路。2. F2 关闭实证：parse_args:11517 短路成立，全新 out 目录下非 dry export 连 out 目录本身都未创建；p5 同名 FAIL 经读探针证实为 A–C 段 dry-run 先行创建 out/.android-port-work 之次序伪影，非 F2 违例。3. F3b 排序判定：B3 根表 3 译文胜子目录 2 译文，与 find_workbook docstring 契约（非空译文最多者胜、平手取浅、全空表非候选）一致——部分填写之表即真表，判定为契约内行为。4. B6 观察（非阻断）：www 结构游戏之拒止根为 game_root（www 层），模板导出至 www 旁之游戏根目录被允许；该空白表在发现器遍历范围内但全空不为候选，填写后被发现正是预期工作流，且 staging 只拷 game_root 不入包——r12 F3 之害（空表压真表）已由排序修复根除，树内拒止现为纵深防御，边界自洽。5. p1 崩溃帧与 p5 两 FAIL 逐帧核对，皆与任务书所载已知伪影相符，无新信息。6. 改名锚 test_translation_cache_is_keyed_by_rows 与更新锚 test_workbook_template_round_trips_through_loader 皆绿；p2 之根目录平手优先行为在排序改动后保持（16/16）。
audit-envelope: changed=fix12 全批（run_crysirror_pipeline 实跑 plan 门前置、parse_args export 短路、run_pipeline export 块前置与树内拒止、find_workbook 非空译文计数排序与全空排除、stage hymt3 分支走 run_hymt3_translation）；invariants=配置优先级旗标>配置>自动 ∧ 路线单一真相（dry 与实跑同一 plan 判定）∧ dry-run 零下载零翻译且原目录哈希不变 ∧ export 不构建不装工具链不建 staging ∧ 显式开启全败 fail-closed；exclusions=W4 在途文档、范围外并发改动、历史 round、真实网络与 Windows/WPF、probe_p3a/p4/p6 旧行为钉（由自写探针覆盖真值）；probe-budget=复跑 r12 探针 4 组（p1/p2/p3b/p5 计 78 枚判定）＋自写探针 2 组 39 枚＋锚 7 枚点名＋两模块 3× 稳定＋全量与 desktop 套件＋门禁 6 组；stop=四关闭条件皆有正反证据、对抗变体（config 驱动、部分填写、导出边界、合法路线过门）全绿、包络内零回归即停
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed
verdict: 放行
