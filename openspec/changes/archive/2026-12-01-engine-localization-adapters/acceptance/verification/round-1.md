# round-1

verifier: 独立只读语义审查代理（≠实施者、无历史上下文、不采信 Ω/实施/编排任何结论；除本报告外未改任何文件、未 commit）
scope: 契约与实现语义偏差审查。契约面=specs/orchestration + changes/{00-core,01-krkr,02-reallive,03-malie,04-siglus} 的 specs C1–C21、design.md D5/D6/D7 MUST/MUST NOT 句、claims.tsv、closure.tsv/derived.tsv、DOD.md；实现面=skills/pc2android/scripts/{localization_core,localization_dispatch,krkr_localization,reallive_localization,malie_localization,siglus_localization}.py + pc2android.py 接线 + tests/{test_localization_*,test_krkr,test_reallive,test_malie,test_siglus}_localization.py、tests/localization_fixtures.py、tests/fixtures_*.py、tests/crossread/。覆盖矩阵：C1–C21 × 五不变量逐条核毕（反事实/溯源/对齐三检验）。参照 qlie_localization.py 仅读形状、不入判定。
inputs: openspec/changes/engine-localization-adapters/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md,changes/*/proposal.md,changes/*/design.md,changes/*/tasks.md,changes/*/specs/*/spec.md,changes/*/acceptance/{closure.tsv,derived.tsv},acceptance/{claims.tsv,DOD.md,device-checklist.md,red/C3.log}}
not-given: Ω 假设与各实施代理战报均未提供；无上轮报告（本报告为首轮）。审查期间 F-ev 证据代理并发回填 claims.tsv/acceptance/red/acceptance/mutations（claims.tsv mtime 22:06，审查开始时为 pending 与空证据列），本报告以 22:06 后落盘状态为准；时间窗内两次全量测试结果并列如实记录（见附录 O5/O6）。
commands:
- `cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest discover -s tests -v` → exit 1（Ran 146 tests；FAIL 1：test_reallive_override_pack_crossread，stderr 摘录 `mv: /var/folders/…/pc2android-reallive-crossread/probe/Cargo.toml.tmp: No such file or directory`）
- 同命令复跑（探针缓存已热）→ exit 0（Ran 146 tests in 284.593s OK）
- `python3 -m unittest tests.test_reallive_localization -v` → exit 0（Ran 10 tests OK）
- `bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/engine-localization-adapters f` → exit 0（C1–C21 全 PASS，含 `PASS claims:C5 forbid 已绝 runtime_translation`）
- `bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/engine-localization-adapters` → exit 0（结构与措辞全 PASS）
- `bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/engine-localization-adapters` → exit 1（24 FAIL：产品叶缺账×22（00.1–00.5、01.1–01.5、02.1–02.5、03.1–03.5、04.1–04.5）+ leaf_id 不唯一 W2/W3；初测经管道取码误得 0，已去管道复测取真实码）
- `grep -n "def localize_.*_game\|def extract_scripts\|def apply_catalog\|def build_override_pack\|TRANSLATION_ENCODING\|REPORT_ENCODING\|^ENCODING\|TARGET_ENCODING" skills/pc2android/scripts/*_localization.py` → exit 0（四引擎入口/提取/注入/打包符号全在场；编码常量 krkr:27 utf-8-bom、reallive:22 TARGET_ENCODING=gbk、malie:29 REPORT_ENCODING=utf-8、siglus:29 ENCODING=utf-16le；D6 冻结签名核对：krkr:361/malie:344/siglus:726/reallive:988 均 (game_root, catalog, executable=None)，dispatch:19 localize_game(engine, game_root, catalog, executable=None)）
- 探针（B1 最小反例，python3 -c 调 fx.build_fixture_game + partial catalog + localize 后比对覆盖包与原始包行字节）→ exit 0，输出摘录：`orig has cp932 line: True` / `pack has cp932 line: False` / `pack has utf8 line: True` / `pack head: b'\xef\xbb\xbf*start…'` / `byte-drift unmatched line: '彼女は[r]微笑んだ。' orig= b'\x94\xde…' pack= b'\xe5\xbd\xbc…'`
- 探针（D6 交叉读冻结签名收游戏根？）→ exit 0，输出摘录：`krkr game-root probe exit: 2 crossread: archive not found` / `reallive game-root probe exit: 0 scenes=3 encoding=sjis` / `reallive override probe exit: 0`
- `bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/engine-localization-adapters f` → exit 1（格式项已按机判要求内联改写后复测；红因仅为末轮收敛条件 frontier 非空 + verdict 非放行 + convergence 记 not-empty，与本判定一致，D8 待下轮放行后满足）
audit-envelope: changed=specs C1–C21 + design D5/D6/D7（含 D6 冻结签名与冻结锚名）; invariants=①原始档案哈希不变 ②引擎侧零翻译钩子/无运行时翻译 JSON ③未命中条目字节保真 ④报告 schema 八键 ⑤译文编码承诺（krkr=utf-8-bom、reallive=gbk、malie=utf-8、siglus=utf-16le）; exclusions=qlie 既有实现内部、crysirror 树、openspec 结构面（机器已拦）、性能; probe-budget=3/claim（同根因变体合并；行为探针 2 支 + 全量/单域测试 + 机判 4 支，未超）; stop=覆盖矩阵完成
frontier: 非空=2 条 blocker。B1 挂不变量③：krkr 注入把整条 .ks 重编码 UTF-8-BOM，命中文件内未命中行字节被转码，违 C6「未命中条目整条字节原样保留」及其场景；最小反例（生产入口 localize_krkr_game，cp932 合成主档 + partial catalog）覆盖包内未命中行 `彼女は[r]微笑んだ。` 字节由 cp932 b'\x94\xde…' 变 utf-8 b'\xe5\xbd\xbc…'（探针实测），测试只咬解码文本/整文件形态不咬字节承诺。B2 挂不变量②：冻结承诺的零钩子断言缺位且在场守卫自证——症状直译锚（D6 断言面含零钩子）无任何零钩子/无运行时 JSON 断言，C5 机判只拒字面标记 runtime_translation（test_localization_dispatch.py:61-68、claims.py:152-166），换名运行时译文层全部仍绿；行为现状本身合规（六生产模块 grep 无翻译 JSON 加载、无引擎侧写入）。证据明细见附录 B1/B2。
observations: 9 条，全部处置。O1 C19 条文「UTF-16LE+BOM」与实现无 BOM 字面偏离（裁决 04#4 已登记、以读侧 from_utf16_lossy 领域事实为据，不变量⑤不受损；spec/tasks 措辞待回写）；O2 D6 冻结负锚名 test_crossread_mismatch_rejected 无定义、实名 test_symptom_crossread_mismatch_rejected（改锚未按 R29 重开 00.5，待 Ω 裁定）；O3 D6 交叉读签名「覆盖包或游戏根」未全兑现（krkr 收游戏根 exit 2，reallive 收游戏根 exit 0 但解析原始 Seen 而非覆盖产物）；O4 报告键 unmatched 跨引擎语义漂移（malie=未改写脚本条目数，其余=未落位 catalog 行数）且 override_path 相对/绝对不一；O5 全量回归非确定（一次 FAIL 后复跑绿），根因 run_crossread_reallive.sh:42-51 render() 共享缓存非原子、并发互删 tmp，按非确定缺陷立案；O6 证据时间线（C3.log 21:13 系唯一首日红且为 ImportError 态；C1–C21.log 与 mutations 22:06 系变异红非首日红；DOD D2 回滚红未在档，归 F3）；O7 closure 机判 exit 1（产品叶缺账×22 + leaf_id 不唯一 W2/W3）致 DOD D7 与 D5 域级/顶级判据当前不成立，属排除面（结构账，机器已拦）归 F2/F3+Ω；O8 哈希口径边缘（hash_tree 排除通配 *-loc.*、生产 snapshot 仅跳本产物；若原档案名恰为 game 名+ -loc.xp3 则盲区并被覆写，现语料未触发）；O9 叶行「多行文本」措辞与实现（多行单元只计数不注入，裁决已受理）未回写 tasks 文本。明细见附录 O1–O9。
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=not-empty;observations=disposed
verdict: 不放行（B1 实测行为违背不变量③ 且测试咬弱语义无法自证；B2 不变量② 承诺断言缺位、守卫自证。二者关闭前 D5 顶级验收与 F3 不应放行）

## 附录一：blocker 证据

### B1（挂不变量③ 未命中条目字节保真）
- 契约：changes/01-krkr/specs/krkr-localization/spec.md:5-11 [C6]「`.ks` 文本单元提取必须保真：控制码/标签不参与匹配切分，未命中条目整条字节原样保留」+场景「未命中文本条目与原始字节完全一致」；01-krkr/design.md 技术要点同句。
- 语义单元溯源（条目=文本单元/行，非档案条目）：C10 对举「未命中条目与字节码结构（指令、偏移）逐字节保真」；02-reallive/design.md 裁决明文「若把未命中文本转码成 GBK，其字节即改变，违反 C10『未命中条目字节保真』」；04-siglus/design.md 裁决 3「未命中串按原始 code units 搬运……不会污染未命中条目」；C6 自句「控制码/标签不参与匹配切分」（匹配单元=行）与「整条」措辞。若按档案条目读，则 C6 前半句失去匹配单元、且提取只读不可能改字节，断言面自证（元规则一反事实）。
- 实现：krkr_localization.py:277-291 splitlines 后 `_encode_text` 整文件重编码（:222-223 BOM+utf-8）；同文件内未命中行随文件转码。
- 最小反例（commands 探针 8）：tests/fixtures_krkr.py:67-68 `script_bytes = …encode('cp932')`，主档源即 cp932；partial catalog 命中 1 行后，覆盖包内未命中行字节漂移（cp932→utf-8）；FULL catalog 下两文件均改写，`*start`/`[r]`/`そのままの行`/`@click`/`これは未訳の行です` 全部漂移。
- 测试咬实现不咬承诺：tests/test_krkr_localization.py:63-68 `pack_entries()` 期望值即整文件 utf-8 形态；:169-175 改写文件内仅 `assertIn` 文本；共享 tests/localization_fixtures.py:142-157 `assert_unmatched_preserved` 比对解码行而非字节；C6 绑定用例 test_krkr_extract_preserves_unmatched_bytes（tests/test_krkr_localization.py:117-148）只钉提取面。
- 对照先例：02-reallive「场景全有或全无」、04-siglus「未命中串原 code units 搬运/未命中场景整块原样」实证同题先例与可行处置；krkr 无对应裁决登记。
- 影响面：一切非 UTF-8 族源编码（Shift-JIS/UTF-16LE）的 `.ks`，凡含命中行即整文件转码，未命中行字节必漂移。

### B2（挂不变量② 零钩子）
- 契约：design.md:58（D6 症状直译锚断言面含「零钩子」）、changes/00-core/design.md 同句、C5 条文「引擎侧零翻译钩子、无运行时翻译 JSON」。
- 实现：tests/test_localization_symptom.py:15-27 仅断言 schema/译文回读/未命中/哈希四项，无零钩子、无运行时 JSON 断言；tests/test_localization_dispatch.py:58-68 的 `test_no_runtime_translation_layer` 只扫文本是否含字面标记 `runtime_translation`；validate.sh claims forbid 同语义（claims.py:152-166「forbid 必须缺席」=标记词）。
- 反事实最小反例：在任一适配器入口加换名运行时译文加载（如读取 game_root 下 loc-strings.json 之类，不含标记词），全部测试与 forbid 机判仍绿；在库实证=pc2android.py:54 `LEGACY_QLIE_TRANSLATION_MARKER` 含 qlie-translations.json 字样而扫描全绿，证该扫描对「运行时 *-translations.json」类产物无判别力。
- 现状事实（实测确认）：四引擎适配器当前无运行时翻译 JSON 加载路径、无引擎侧写入（grep 六生产模块，仅 reallive_localization.py:919 `json.loads` 读自家 override-manifest.json，其中无译文）；即行为现状合规、断言面违约。

## 附录二：observations 证据与处置

- O1：changes/04-siglus/specs/siglus-localization/spec.md:15 [C19]「译文以 UTF-16LE+BOM 写入」vs siglus_localization.py:424 `text.encode('utf-16-le')`（无 BOM）；04-siglus/design.md 裁决 4 显式偏离并论证（BOM 会成 U+FEFF 前缀破坏 C19 场景逐字符一致）；test_siglus_localization.py:77 钉 encoding=utf-16le。处置：spec/tasks 04.3 措辞回写，否则 F1 逐句对账不成立。
- O2：design.md:59 与 00-core tasks.md 冻结 `test_crossread_mismatch_rejected`；实名 `test_symptom_crossread_mismatch_rejected`（test_localization_symptom.py:44；assert_symptom_red.py:25 用实名），冻结名全库零定义。处置：Ω 裁定改契约名或按 R29 重开 00.5 叶。
- O3：探针实测 krkr 收游戏根 exit 2（archive not found），reallive 收游戏根 exit 0 但 `scenes=3 encoding=sjis gbk_scenes=0`（解析原始 Seen 非覆盖产物）。处置：D6 签名措辞与 delegate 行为二择一对齐。
- O4：malie_localization.py:375 `unmatched=len(scripts)-len(changed)`（脚本条目口径，test_malie_localization.py:160 断言 1）vs krkr:387/reallive:1018/siglus:761 catalog 行口径；override_path krkr:388 相对、其余绝对。八键恰含本身成立（各 test_<e>_report_schema_complete 钉 set(report)==REPORT_KEYS）。处置：D6 冻结各键语义或统一口径。
- O5：两次全量 1 FAIL→0 FAIL；tests/crossread/run_crossread_reallive.sh:42-51 `render()` sed 写 tmp→cmp→mv/rm 非原子、共享 `$TMPDIR/pc2android-reallive-crossread/probe/` 并发互删；审查期 F-ev 并行跑测为触发场景，两用户并行转换同样触发。处置：唯一 tmp 后缀或 per-run 目录；立案缺陷。
- O6：acceptance/red/C3.log（21:13）为唯一首日红（4 errors，ImportError 态，红因 fixture 未落而非断言红——成色如实标注）；acceptance/red/C1–C21.log 与 acceptance/mutations/*.diff（22:06）为变异击杀红；claims.tsv 同刻由 pending/空列回填为 green+证据列，逐条核对其 test/command/red_log/mutation 指向真实文件（test_report_schema_complete、test_dispatch_routes_all_engines、test_all_engines_roundtrip、test_roundtrip_contract_holds、test_no_runtime_translation_layer、test_krkr/reallive/malie/siglus_* 均在场）。DOD 现状：D1 半在档、D2 缺（回滚红未在档，归 F3）、D3–D6、D9、D10 已证、D7 缺（closure exit 1）、D8 缺（本报告不放行）。
- O7：closure.py:5 读 acceptance/closure.tsv、closure.py:316-334 产品叶判定；FAIL×22 产品叶缺账 + leaf_id 不唯一 W2/W3（tasks.md 波次行双写）。归属 F2/F3+Ω（排除面：openspec 结构账，机器已拦）。
- O8：tests/localization_fixtures.py:26,98 hash_tree 按通配 `*-loc.*` 排除；krkr_localization.py:349-358,366 `_snapshot` 仅跳本产物精确名。反事实边缘：原档案名恰为 game 名+ -loc.xp3 时 fixture 口径盲区 + krkr:325-337 build_override_pack 会覆写该原档案。现合成档案未含此类名；① 在现有语料面成立（四引擎 before==after + fault-injection 负锚 test_<e>_original_hash_changed_rejected 全绿）。
- O9：tasks 01.3/03.3/04.3「多行文本」vs 实现「多行单元只计数不注入」（krkr:270-272、malie:186-188、siglus:602-604；ORCHESTRATION 裁决已受理）；C6 绑定面窄于条款由 C8 兄弟条款交叉读补证。处置：tasks 文本勘误。
