# round-2

verifier: 独立只读语义审查代理（≠实施者、无历史上下文、不采信 Ω/实施/编排任何战报结论；除本报告外未改任何文件、未 commit；round-1.md 仅用于核对「上轮两条根因是否关闭」收敛字段，其余内容未作判断输入）
scope: 契约与实现一致性审查（包络冻结，未扩面）。待验声明 = specs [C1]–[C21] + design D5/D6/D7 MUST/MUST NOT；T = skills/pc2android/scripts/{localization_core,localization_dispatch,krkr_localization,reallive_localization,malie_localization,siglus_localization}.py + pc2android.py 接线处 + tests/{test_localization_*,test_krkr_localization,test_reallive_localization,test_malie_localization,test_siglus_localization,localization_fixtures,fixtures_*}.py + tests/crossread/；不变量 = ①原始档案哈希不变 ②引擎侧零翻译钩子/无运行时翻译 JSON ③未命中条目字节保真 ④报告八键 ⑤译文编码承诺（krkr=同族改写/晋升 utf-8-bom、reallive=gbk、malie=utf-8、siglus=utf-16le）。C1–C21 × 五不变量逐条过反事实/溯源/对齐三检验；claims.tsv 的 test/command/mutation/red_log 与真实文件对齐经机判+抽样变异重放双核；closure 五域台账 entry_file/entry_symbol/e2e/failure/recovery 锚与实现、测试逐符号核对（23 锚名 + 18 入口符号全在场）。参照 qlie_localization.py 仅读形状、不入判定。
inputs: openspec/changes/engine-localization-adapters/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md,changes/*/proposal.md,changes/*/design.md,changes/*/tasks.md,changes/*/specs/*/spec.md,changes/*/acceptance/{closure.tsv,derived.tsv},acceptance/{claims.tsv,DOD.md,device-checklist.md,red/C3.log,red/C3-rollback.log,mutations/*.diff}}；实现与测试文件如 scope 所列
not-given: Ω 假设与各实施者战报均未提供；round-1 报告仅供收敛字段核对（B1/B2 关闭判定），未作其余判断输入；ORCHESTRATION.md 内裁决/战报句仅作契约面读取，其实测声称不采信（见 O1）
commands:
- `cd game-pc2and && python3 -m unittest discover -s tests -v` → exit 0（Ran 148 tests OK）
- 同命令复跑（稳定性，串行独立）→ exit 0（Ran 148 tests in 15.9s OK；两轮全绿一致，round-1 O5 非确定面已闭合——run_crossread_{reallive,malie,siglus}.sh 渲染均改 mktemp 唯一后缀+atomic rename，实测确认）
- `CLAIMS_SRC=skills/pc2android/scripts bash ~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/engine-localization-adapters f` → exit 0（C1–C21 每条：命令与叶一致/非空转/点名用例在场/绿/红日志在档/变异击杀 全 PASS；含 C5 `forbid 已绝 runtime_translation`）
- `bash ~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/engine-localization-adapters` → exit 1（FAIL：leaf_id 不唯一 ['W2','W3'] + 产品叶缺账×23；属排除面 openspec 结构账（⚙已拦），见 O1）
- C6 变异重放（patch acceptance/mutations/C6.diff → `python3 -m unittest tests.test_krkr_localization.TestExtract.test_krkr_extract_preserves_unmatched_bytes`）→ exit 1（FAILED failures=1，击杀确认）；备份还原后 shasum fe3c79d5… 与原值一致（字节还原）
- C10 变异重放（patch acceptance/mutations/C10.diff → `python3 -m unittest tests.test_reallive_localization.TestExtract.test_reallive_extract_preserves_unmatched_bytes`）→ exit 1（FAILED errors=1，击杀确认）；还原后 shasum 516fde18… 一致
- B1 未命中字节保真探针（python：fixture 三编码档 + partial/full catalog，比对覆盖包与原档条目字节）→ exit 0，输出摘录：`case1 pack entries: ['scenario\\dialogue.ks']`（cp932 含未命中整文件跳过）/ `case1 cp932 unmatched bytes kept in ORIGINAL: True` / `case1 utf8 same-file unmatched byte-exact: True` / `case2 …byte-exact in-family rewrite: True ×2` / `case2 utf16 no utf8 drift: True`
- B2 换名运行时译文层反事实（临时向 localize_malie_game 注入 loc-strings.json 译文查找表，不含 runtime_translation 字样 → 跑 test_localization_symptom + test_localization_dispatch）→ exit 1（`test_all_engines_roundtrip (engine='malie') ERROR`，红因 `Malie localization changed the original game files`——哈希守卫/added 断言面闭合，换名层不得绿）；还原后 shasum 8bc65128… 一致。同轮观测：`test_no_runtime_translation_layer` 字面扫描对换名仍绿（机判面语义即字面 forbid，行为面由症状锚补位）
- B2 覆盖产物面守卫探针（python：reallive 覆盖目录注入 loc-strings.json 含 catalog target → assert_no_runtime_translation_json）→ exit 0，输出 `renamed runtime JSON caught: True`；无 target 的 metadata manifest `passes: True`（误伤面为零）
audit-envelope: changed=specs C1–C21 + design D5/D6/D7（含 D6 冻结签名/冻结键/冻结锚名）; invariants=①原始档案哈希不变 ②引擎侧零翻译钩子/无运行时翻译 JSON ③未命中条目字节保真 ④报告八键 ⑤译文编码承诺四引擎; exclusions=qlie 实现内部、crysirror 树、openspec 结构面（⚙已拦）、性能; probe-budget=2/claim（claims 机判 1 命令覆盖 21 行 + 变异重放 2 条（C6/C10，同根因=未命中保真咬合面）+ 行为探针 3 支（B1/B2×2）合并计）; stop=覆盖矩阵完成
frontier: 空
observations: 4 条，全部处置。O1 closure 机判 exit 1（leaf_id 不唯一 W2/W3 + 产品叶缺账×23，含 00.3/00.4 叶不在 closure.tsv）与 ORCHESTRATION.md:46 声称「修复后 closure 五域 exit 0」不符（声称 vs 实测，以实测为准）；属排除面 openspec 结构账（⚙已拦），与实现语义无关；处置：归 F2/F3+Ω 结构账修复，不阻本判定。O2 零钩子断言面对「非 JSON 译文查找表」无判别力（实测 loc-strings.txt 含 target 不被抓）；契约字面禁面为「运行时 *-translations.json」（D7 ⊘）且引擎侧无钩子无消费方（grep 六生产模块无运行时译文加载路径），不构成契约违约；处置：登记，若收口可扩守卫至任意含 target 旁车（另行立案，非本包络义务）。O3 报告键语义跨引擎漂移延续（unmatched：krkr=未命中文本单元/reallive·siglus=未写入 catalog 条目/malie=未改写脚本条目；override_path：krkr 相对其余绝对）；D6 只冻结键集与缺失即失败，键语义未全局冻结，02-reallive design.md 已局部冻结本域口径；不构成 [C1]–[C21] 违约；处置：登记为契约缺口待 D6 补冻结（Ω）。O4 回滚红日志成色：red/C3-rollback.log 系回滚基线态（fixtures 缺失 NotImplementedError）红而非断言红，与首日红 C3.log（ImportError 态）同成色；DOD D2 判据「撤销实现后必红」字面满足；处置：成色如实标注，F3 引用时注明红因形态。
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed
verdict: 放行

## 附录一：上轮两根因收敛核对（round-1 仅此字段入判）

- B1（未命中条目字节保真缺口）＝ closed。契约：changes/01-krkr/specs/krkr-localization/spec.md [C6]「未命中条目整条字节原样保留」+ [C7]「未命中条目字节保真优先，cp932 源含未命中条目时整文件跳过」。实现：krkr_localization.py:355-360（cp932 含未命中单元整文件跳过、计入 unmatched）、:252-260（UTF-8/UTF-16LE 同族+BOM 态改写）、:336-362（按行替换，未命中行原行拼回）。测试咬字节：test_krkr_localization.py:163 `packed[name] == fixture.rewritten_bytes(...)`（整条目字节级）、:184-188（跳过文件的 cp932 未命中行字节在原档断言）、:200-205。行为探针实测（commands 第 7 条）：同文件内未命中行字节保真 True、跨编码无漂移 True、cp932 跳过语义 True。对照 reallive（场景全有或全无 + 哨兵 GBK 重写有裁决登记，changes/02-reallive/design.md「场景终止哨兵」「场景全有或全无」）、siglus（_rebuild_scene_chunk 未命中串原 code units 搬运，siglus_localization.py:514-515）、malie（UTF-8 通道往返保真 + 只写 changed 脚本）均无同根因变体。
- B2（零钩子断言面缺口）＝ closed。断言面补齐：tests/test_localization_symptom.py:83-95（added == {override artifact} 即游戏根内不得新增任何旁车 + assert_no_runtime_translation_json：覆盖产物内可解析 JSON 持有 catalog target 即红）；docstring 明写零钩子语义（:4-6）。D6 承诺的「症状直译锚断言面含零钩子」现兑现。反事实实测（commands 第 8/9 条）：换名运行时 JSON 译文层（游戏根内）被测试面红（哈希守卫+added 断言闭合）；覆盖产物内换名 JSON 译文表被 JSON 守卫红；forbid 机判（字面 runtime_translation）语义即 C5 场景定义的字面扫描，与行为断言互补。行为现状（独立确认）：六生产模块无运行时译文加载路径、无引擎侧写入、无 *-translations.json 产物。

## 附录二：覆盖矩阵要点（C1–C21 × 五不变量，反事实/溯源/对齐）

- C1/④：localization_core.py:10-19 REPORT_KEYS 与 D6 冻结八键逐字对齐；validate_report 缺键抛 KeyError 含全部缺失键名（test_report_missing_key_rejected 逐键+双键断言）。
- C2/②：dispatch 白名单 ValueError 且零写入（test_dispatch_unknown_engine_rejected 断言目录内容不变）；懒 import 实现（localization_dispatch.py:23-25）；生产接线 pc2android.py:3291 `localize_game(catalog.adapter, destination, catalog, executable)` 非测试直调（αᶜ）。
- C3/⑤：症状锚四引擎端到端（fixture→覆盖包→译文回读→未命中→哈希→零钩子）；红→绿双证据在档（red/C3.log 首日红 + 全量绿）；回滚红在档（red/C3-rollback.log，成色见 O4）。
- C4/②：run_crossread.sh 冻结签名（usage 自检 + delegate 分发，krkr 走 crysirror-formats-arc probe 只读）；损坏即红有断言（test_crossread_mismatch_rejected（冻结锚名对齐）+ 各域 corrupt_override/corrupt 负锚）。探针构建产物全程在 /tmp（不入库，D7 ⊘ 不碰 crysirror 树）。
- C5/②：见附录一 B2。forbid 机判 + 行为断言双层。
- C6/C7/③⑤：见附录一 B1 + 编码承诺（TRANSLATION_ENCODING='utf-8-bom' 报告值；同族改写/全命中晋升/含未命中跳过均有测试钉字节）。
- C8/⑤：test_krkr_override_pack_crossread（交叉读 exit 0 + 名/尺寸对账 + 翻转字节即红）；覆盖语义裁决（KrkrPatch.json 为投递通道、LauncherOverlay 多档挂载）记录于 changes/01-krkr/design.md 裁决 5 ✓。
- C9/①：hash_tree before/after 断言 + fault-injection 负锚 test_krkr_original_hash_changed_rejected（mock 篡改原档即抛 modified the original game files）；reallive/malie/siglus 同构负锚全绿。
- C10/③：按 Nls char_len 语法边界切分（_char_len_sjis/_char_len_gbk 分派，_encoding_tools 随场景编码）；未命中 scene 整块不动（leftovers→skipped_scenes）、场景全有或全无不混编码（裁决登记）；字节码偏移/指令不触碰（_relocate 只重写 i32 跳转字段，目标必须落元素边界否则整次失败——「⊘ 截断或静默移位」由 test_reallive_apply_catalog_roundtrip 的 jumps 重定位断言（relocated>0、目标元素一一对应）咬住）。
- C11/⑤：译文 GBK（TARGET_ENCODING='gbk'，RLdev 元数据 code=1 声明，_verify_override 逐场景复核 encoding）。
- C12/C13/①②：覆盖产物 loose SEENnnnn.TXT（格式自带补丁路线，裁决登记）；crossread reallive delegate exit 0；哈希不变（游戏根 _hash_tree 前后一致，产物在同级目录不入游戏根）。
- C14/③：malie 未命中行原样拼回（apply_catalog:210）、未改写脚本不入覆盖包、UTF-8 严格往返字节保真；非 UTF-8 脚本显式拒绝（test_malie_non_utf8_script_rejected，「不得回退 Shift-JIS」）。
- C15/⑤：REPORT_ENCODING='utf-8'，_encode_script utf-8（BOM 态保留）。
- C16/C17/①：malie crossread（reader 回读 texts 对账）+ 哈希负锚 ×2（含 original_archive_write_rejected）。
- C18/③：siglus 未命中串按原始 code units 搬运（_rebuild_scene_chunk:514-515 raw 原字节）、未命中 scene payload=script.chunk 原样入包、其余字节原样（索引/表头按语义重建，04-siglus design 裁决 3 登记）。
- C19/⑤：utf-16-le 无 BOM 写出（_encode_units），spec 条文「UTF-16LE 写入（BOM 容忍；裁决 04#4）」已与实现对齐；不得回退 Shift-JIS（UTF-16LE 通道单义）。
- C20/C21/①②：siglus crossread（含 corrupt_override 负锚）+ hash_tree 前后一致（skip 本产物）。
- D5：叶级=claims 机判逐条「命令与叶一致/绿」（全 PASS）；域级=域测试绿+交叉读+哈希断言在，⚙closure 当前红属结构账排除面（O1）；顶级=claims 绿、review 未复跑（round-1 已 PASS、本轮无结构面新增）、红→绿双证据+回滚红+全量绿+device-checklist.md 在档未实跑（DOD D1/D2/D3/D4/D6/D9/D10 凭据核毕）。
- D6：冻结签名四入口 `(game_root, catalog, executable=None)`（符号扫描全在场）+ dispatch `localize_game(engine, game_root, catalog, executable=None)`；冻结八键；冻结锚名三枚全对齐（test_symptom_original_archive_hash_changed_rejected/test_symptom_unmatched_text_preserved/test_crossread_mismatch_rejected——round-1 名差已闭合）；交叉读命令签名冻结；症状锚命令冻结。
- D7：⊘crysirror 改写（probe 只读、构建产物 /tmp）；⊘原始档案改写（四引擎哈希守卫+负锚）；⊘运行时 *-translations.json（B2 断言面）；⊘以 ⚙ 绿宣称语义正确（本报告以行为探针+三检验立论，⚙ 输出仅作证据一项）。
