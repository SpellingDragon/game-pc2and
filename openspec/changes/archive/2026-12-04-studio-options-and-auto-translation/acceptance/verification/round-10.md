# round-10

verifier: independent-read-only-reviewer-r10（独立，≠实施者，只读）
scope: 七项文本修订逐条独立核验 + Q1 全部波次行与四域叶行验证命令的波次循环枚举 + Q2 DoD 自洽判定 + 13 条必跑机检 + 4 次批量只读探针（引号字节级 repr、closure 与全绿全文 grep、弯引号全目录扫描、00 与 03 域 design 复读）
inputs: ORCHESTRATION.md、design.md、tasks.md、acceptance/DOD.md、changes/四域 tasks.md 与 design.md、changes/四域 acceptance/closure.tsv 与 derived.tsv、tests/test_studio_options_symptom.py、tests/assert_studio_symptom_red.py、desktop/Studio.ps1（:16/:22/:24/:50/:181）、README.md 与 README.zh-CN.md 的 config.json 计数、15 条命令实际输出
not-given: acceptance/verification/round-*.md 正文（按令未读）；crysirror 树；工作区未提交 README 与宣传图的正文（仅取 config.json 计数与文件在场性）；Windows 与 pwsh 真机执行；01.7 与 02.6 的真实网络用例（PC2A_NETWORK_TEST 未置位）
commands:
- bash $V review $D → exit 0（PASS 全绿，无 FAIL 行）
- bash $V sub $D/changes/00-catalog → exit 0（14 项 PASS）
- bash $V sub $D/changes/01-defaults → exit 0（14 项 PASS）
- bash $V sub $D/changes/02-rpgm-translation → exit 0（14 项 PASS）
- bash $V sub $D/changes/03-docs → exit 0（14 项 PASS）
- CLAIMS_SRC=skills/pc2android/scripts bash $V claims $D s5 → exit 0（C1 至 C19 全 PASS，含 C1/C2/C5/C7/C13/C18 红日志在档）
- bash $V verify $D s5 → exit 0（r1 至 r9 字段齐备，r9 commands 均记 exit）
- python3 -m unittest tests.test_studio_options_symptom -v → exit 1（恰 2 绿 4 红，与预期一致）
- python3 tests/assert_studio_symptom_red.py → exit 1（gate does not describe day-1 state，绿项恰为 test_user_sees_only_applicable_options 与 test_legacy_backend_without_options_still_works）
- bash $V closure $D/changes/00-catalog → exit 1（仅 00.5 的 entry_symbol 未声明与三锚缺失，均属未实现类；结构类零 FAIL）
- bash $V closure $D/changes/01-defaults → exit 1（01.1 至 01.3 entry_file 缺失、01.4 两锚缺失、01.5 与 01.6 与 01.8 entry_symbol 未声明及锚缺失，均属未实现类；leaf_id 唯一与产品叶覆盖 5 均 PASS）
- bash $V closure $D/changes/02-rpgm-translation → exit 1（02.1 至 02.4 entry_file 缺失、02.5 entry_symbol 未声明及两锚缺失，均属未实现类；leaf_id 唯一与产品叶覆盖 5 与 derived 登记 1 均 PASS）
- bash $V closure $D/changes/03-docs → exit 0（无产品 Go 叶、全部账项在场，符合预期）
- python3 -m unittest tests.test_studio_options_catalog -v → exit 0（W1 目录 4/4 绿）
- python3 -m unittest discover -s desktop/tests -p test_adapter_options.py -v → exit 0（W1 适配层 6/6 绿）
audit-envelope: changed=七项文本修订（W2a/W2b/W2c 台账凭据、§三 closure 时点纪律、D5 域级判据、00.6 引号与 echo 字面量、02.5 单条红豁免、03.1 点名产出、01.4 点名编排入口与 DOD D3 勾选顺序）;invariants=契约版本 1 ∧ 原游戏目录零改写 ∧ dry-run 零下载 ∧ 显式开启能力全败 fail-closed ∧ 症状模块恰六用例;exclusions=acceptance/verification/round-*.md 正文、既有 qlie/krkr/reallive/malie/siglus 适配器实现、crysirror 树、工作区未提交 README 与宣传图（波次外）;probe-budget=每项 2 次额外只读探针（实耗 4 次批量探针，覆盖全部七项）;stop=frontier 空即停，不追加探针
frontier: 空
observations: 1) ORCHESTRATION.md:64 的 W2c 行缺 W2a/W2b 同款「⊘ 要求 W2 时点 closure 全绿」子句，三行口径仍不对称；§三 :23 已全局声明且该行括注已点名 00.5 账项待 W3 收口，执行者不会误判为门不可达，属纯文本小修，建议补齐以对称。2) changes/03-docs/tasks.md:3 的 03.1 叶行仍有 2 处 U+201D 而 0 处 U+201C（缺左引号），与 fix9 O5 在 00.6 修掉的同类形态完全一致；全目录扫描后仅此一处引号未配对。3) 台账 W2a/W2b/W2c 的「域测试绿」未显式限定为该波叶的验证命令，而 01 与 02 域的 α⁺ 锚命令即症状模块（其域级判定已由 D5 域级时点推迟到 W3 后），若执行者误取域 α⁺ 锚命令会误判 W2 不可回收；W1 行（tasks.md:26 与 ORCHESTRATION.md:42）已显式限定为 S1/S5 两锚，可作先例，建议 W2 三行同款限定。4) 01 域的 tests/test_localization_defaults.py 只出现在 D2 文件簇与 01.4/01.6 的验证命令中，无叶行显式点名产出；两叶同属 W3 单代理接线单，不构成波次缺口。5) ORCHESTRATION.md:42 的 W1 备注「00.2/00.3 可勾」已过期，changes/00-catalog/tasks.md:4-5 已为已勾状态（r7 O8 已勾）。6) 01.7 与 02.6 叶行写「mock 不算完成」，但门控未置位时 Skip 亦使验证命令 exit 0，满足 D3 与 D5 叶级判据；ORCHESTRATION.md:19 已声明不阻主线，属已决策边界而非缺陷。7) 00.6 叶行与 changes/00-catalog/design.md:11 均以 ASCII 直引号复述 desktop/Studio.ps1:181 的 echo 字面量，repr 字节级实证三者一致。
convergence: envelope-covered=yes;prior-root-causes=n/a;frontier=empty;observations=disposed
verdict: 放行

## 附录：r10 补充说明（逐字）

七项修订核验结论（逐项）：1 台账 W2a/W2b/W2c 凭据 → ORCHESTRATION.md:62/63/64，W2a/W2b 完全落地，W2c 落地主体但缺「⊘ 要求 W2 时点 closure 全绿」子句（observation 1）；2 §三 closure 时点纪律 → ORCHESTRATION.md:23 已落地，粗体句完整；3 D5 域级行 → design.md:57 已落地，判定时点与波次回收口径均在；4 00.6 引号与 echo 字面量 → changes/00-catalog/tasks.md:8 已落地，括注为「（侧栏「转换核心 X」、环境页、关于页）」，行内 U+201D/U+201C 计数均为 0，echo 为 2 个 ASCII 直引号，与 desktop/Studio.ps1:181 字面一致（repr 实证）；5 02.5 单条红豁免 → changes/02-rpgm-translation/tasks.md:7 行末已落地；6 03.1 点名产出与共享声明 → changes/03-docs/tasks.md:3 已落地；7 01.4 编排入口与 DOD D3 → changes/01-defaults/tasks.md:6 与 acceptance/DOD.md:5 两处均已落地，签名与「调用时按当前 env 重新 resolve_settings」逐字对齐 D6。

Q1 波次循环：无。逐条枚举后全部波次回收判据在时序上可达——W1（tasks.md:26）凭据＝S1/S5 两锚绿；W2a（01.1–01.3、01.8）叶命令全在本波产出，closure(01) 残留 FAIL 恰为 01.4–01.6（W3 叶）；W2b（02.1–02.4）叶命令全在本波产出，closure(02) 残留恰为 02.5；W2c（00.4、00.6–00.8）叶命令与清单全在本波产出，00-catalog/design.md:9,11 确认文本契约测试只针对 Studio.ps1、不读 README 或 desktop/README，无 W4 依赖，closure(00) 残留恰为 00.5；W3 叶命令中前波产出者已就位，症状模块六测中五测分别依赖 01.4 与 02.5，W3 末可达「除 test_readme_documents_windows_gui 外零失败」；W4 按 03.1→03.4 顺序，03.1 先补 README 的 config.json（当前两份均 0 命中），其验证命令含症状模块故勾选推至波末，test_readme_documents_windows_gui 另需 docs/images/studio-windows.png（已在场）；F1–F4 位于 W4 之后；D5 域级判定时点＝该域全部叶（含 00.5 / 01.4–01.6 / 02.5）回收后，与 closure.tsv 实际登记的 W3 叶集合完全一致（01.7、02.6 无 closure 行，故未列入，无遗漏）。

Q2 与 DoD 自洽：自洽，无需改动。D1 终判在 F3、位于 W4 之后；D3 新增括注把 00.1 与顶层 W1 行勾选推至 D1 全绿后、把 03.1–03.3 推至波末统一勾选，与 tasks.md:26、ORCHESTRATION.md:42 备注、ORCHESTRATION.md:66 三处口径一致；D5 判定命令为 discover -s tests -v，在全部波次后执行；D7 在 F 阶段要求 closure 四域全绿，此时 W3 叶已落地，与 D5 域级时点一致。未发现需要改动 DoD 的冲突点。
