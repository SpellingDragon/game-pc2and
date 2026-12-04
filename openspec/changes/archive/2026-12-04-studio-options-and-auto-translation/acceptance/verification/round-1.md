# round-1

verifier: independent-read-only-reviewer（独立，≠实施者，只读；工作区零写入，草稿仅 `/tmp/studio-options-grill-r1/`）

scope: S5 计划一致性——S1–S7 及裁决→叶/断言映射；D6↔域 spec↔tasks↔closure.tsv↔claims.tsv↔症状锚；跨域文件依赖；测试名唯一性；症状锚可达性；契约兼容。基线事实一律取 HEAD 8c8dd81（审计期间 W1 正在改工作区）。

inputs: 已读 `TOP/`（=openspec/changes/studio-options-and-auto-translation/）proposal.md、design.md（D1–D9）、tasks.md、ORCHESTRATION.md、specs/orchestration/spec.md；`changes/{00-catalog,01-defaults,02-rpgm-translation,03-docs}/` 下 proposal/design/tasks/specs/*/spec.md/acceptance/{closure,derived}.tsv；acceptance/{DOD.md,claims.tsv,red/symptom-day1.log}、.openspec.yaml；tests/test_studio_options_symptom.py、tests/assert_studio_symptom_red.py；HEAD 版 pc2android.py（:186、:750-772、:9366-9505、:9897-9957、:10202-10224、:10397-10414、:11119-11189、:11342-11395、:11695-11968）、HEAD 版 desktop/Launch.py 与 Studio.ps1、desktop/build.py:22-92、localization.py、tests/test_hymt3_translation.py:1-60、requirements.txt、.github/workflows/ci.yml、SKILL.md/CHANGELOG 头部；`git diff HEAD` 在途改动（仅作证据）。

not-given: 前轮评审与编排者假设；未写代码的实现质量；Windows/pwsh 环境；fontTools（本机未装，按只读边界未安装）。

commands:
- `bash …/validate.sh review openspec/changes/studio-options-and-auto-translation` → exit 0
- `CLAIMS_SRC=skills/pc2android/scripts bash …/validate.sh claims openspec/changes/studio-options-and-auto-translation s5` → exit 0
- `python3 -m unittest tests.test_studio_options_symptom -v`（首跑）→ exit 1（Ran 6，failures=1，errors=5）
- `python3 tests/assert_studio_symptom_red.py`（首跑）→ exit 0
- 上两条复跑（审计末，W1 已落地）→ exit 1 / exit 1（S1、S5 两锚已绿，门禁报 "green tests"）
- `/tmp/studio-options-grill-r1/probe1_model_chain.py`（C9 规则转录 × 4 字节假模型）→ exit 0
- `/tmp/studio-options-grill-r1/probe1b_cache_hit.py`（真实默认模型路径缓存命中类）→ exit 0
- `/tmp/studio-options-grill-r1/probe2_head_facts.py`（HEAD 快照：env 补丁时点、parse_args 形参、inspect 免 exe）→ exit 0
- `/tmp/studio-options-grill-r1/probe3_names.py`（62 个计划测试名 × HEAD 219 个 def）→ exit 0
- `python3 -c "import fontTools"` → exit 1（ModuleNotFoundError）
- 其余 `git show`/`git grep`/`grep`/`sed -n` 只读取证 → exit 0

audit-envelope: changed=无（只读）；invariants=契约版本=1 ∧ 原游戏目录零改写 ∧ dry-run 零下载零翻译 ∧ 显式开启全败 fail-closed ∧ 症状锚六名冻结；exclusions=未写代码的实现质量、中文文风、krkr/reallive/malie/siglus 适配器、CrySirror 树、既有未提交 README/宣传图改动；probe-budget=3/不变量（实用：模型链 2 类、HEAD 事实 1、测试名 1）；stop=包络覆盖且 frontier 列尽

frontier:
- F1【fail-closed ∧ 锚可达】C9 大小校验 ↔ 冻结锚假模型 → 证据：`changes/01-defaults/specs/translation-defaults/spec.md:53`、:67-71（大小≠HYMT3_MODEL_SIZE 即该源失败），`TOP/design.md:65`；锚 `tests/test_studio_options_symptom.py:180-181` 下载器返回 4 字节文件、:192 要求 `result['model']` 等于它；probe1：两源均被拒 → `ModelDownloadError` → 不一致：照 spec 直译则 `test_enabled_translation_runs_automatically` 永久红，放宽则违 C9 MUST（C7 :27 又要求模型路径来自 ensure_model_chain）→ 关闭条件：D6/C9 写明注入 `downloader` 时的校验规则（注入产物免大小校验，或增 `verify=` 注入点并让「大小不符拒绝」场景改走真实下载层替身）。
- F2【锚可达（本机）】PC2ANDROID_HOME 解析时点未定 → 证据：HEAD pc2android.py:186 `TOOLCHAIN_HOME` 为 import 时常量，:11139/:11159 `--hymt3-model` 默认在 parse 时解析，:9969-9972 缓存默认挂该常量；锚 ：173 import、:182 parse 均在 ：184 `mock.patch.dict(os.environ)` 之前；本机 `~/.pc2android/hymt3/Hy-MT3-1.8B-Q4_K_M.gguf` 实存且大小 1348432160 == HYMT3_MODEL_SIZE；probe1b：缓存命中、下载器零调用 → :192 在本机必假，缓存还会写进真实 `~/.pc2android/hymt3/cache/`；D6 :65 只说 config.json「位于 PC2ANDROID_HOME」→ 关闭条件：D6 增"`run_hymt3_translation`/`resolve_settings` 调用时解析 home，`--hymt3-model`/`--hymt3-cache` 默认 sentinel None"（或重开锚改 patch `mod.TOOLCHAIN_HOME`）。
- F3【锚名冻结 ∧ D6 一致】D6 签名与锚的调用形参/门位置不一致 → 证据：(a) 锚 ：123 `parse_args(argv+['--dry-run'])`，HEAD :11119 `def parse_args():` 无参（probe2 TypeError），`TOP/design.md:69-70` 与 01.4（`changes/01-defaults/tasks.md:6`）均未列 `argv`；(b) `TOP/design.md:70` `localize_webview_assets(assets, args, info)` 三参，锚 ：222 传两参；(c) 锚经 ：123 直带 `--dry-run` 调 `run_hymt3_translation`（:185-190）与 `localize_webview_assets`（:222）并期待真实译文/回写，而 01-design:8 与 C6（spec.md:17）写「只打印…将使用对照表 X」，门若放进这两个函数内锚即红；HEAD :10410-10414 的 dry-run 本就含本地化暂存 → 不一致：三处均无 D6 条文可依 → 关闭条件：D6 补 `parse_args(argv=None)`、`localize_webview_assets(assets, args, info=None)`，并写明 dry-run 门只在 run_pipeline/plan_localization 层、对照表回写暂存资产沿用 HEAD 既有行为。
- F4【锚可达】测试解释器缺 fontTools → 证据：锚 ：231-232 无条件 `from fontTools.fontBuilder import FontBuilder`；本机 `import fontTools` 失败；requirements.txt 无 fonttools；01.4 的 `STUDIO_PYTHON_REQUIREMENTS` 只作用于 `--ensure-env` 的 WSL venv，requirements.txt 只在 CI（ci.yml:15）生效；ORCHESTRATION.md:19 的 Skip 门只给模块叶；DOD.md:3（D1）、:11（D9）以本机 unittest 判定 → 不一致：`test_rpgm_game_gets_translated_end_to_end` 在本机无条件 ERROR，D1/D9 不可达 → 关闭条件：增环境前置叶/启动门（测试解释器执行 `pip install -r requirements.txt`，或改用装好依赖的 venv），或把 D1/D9 判定明文移至 CI。
- F5【S1/C1 适用选项】hymt3 条件三处口径不一 → 证据：`TOP/design.md:62` `engine in ('crysirror','rmmv','rmmz')`；C1 `changes/00-catalog/specs/studio-options-catalog/spec.md:7` 写「crysirror(QLIE)」；01.6（`changes/01-defaults/tasks.md:8`）「hymt3 允许 qlie/rpgm，其他引擎具名错误」；HEAD :10202-10224 的门是 `is_qlie`；00-design:5 的 `build_options(info)` 输入只有 engine/workbook，表达不了 QLIE → 不一致：带对照表的 krkr 等 CrySirror 游戏会展示 hymt3，流水线再具名拒绝，违 C1「用户只看到适用选项」→ 关闭条件：D6 定一个口径（建议 `info['qlie']`，并同步 `TOP/specs/orchestration/spec.md:41`「只新增三字段」的字面）。
- F6【S2/S3/S4 忠实翻译】翻译组仅有对照表时出现 → 证据：`TOP/design.md:62`、C1 spec.md:7、`changes/00-catalog/proposal.md:12`；而 02.5 与 `changes/02-rpgm-translation/design.md:10` 明确支持"无表且 hymt3 → 内存行"；锚 ：137/:140 两个 fixture 都带对照表，测不出此差异 → 不一致：无对照表的 RPGM/QLIE 游戏在 Studio 无任何翻译开关可开，"如果开启翻译"在 UI 不可达，S4 对 Studio 用户不成立（CLI 才可用）→ 关闭条件：用户裁决（接受则记为已决策边界），或 D6 改为"翻译组按引擎出现，workbook 取值仅有表时出现"。
- F7【台账一致】closure/claims 锚与 D6/design 不合 → 证据：`changes/00-catalog/acceptance/closure.tsv:4` `entry_symbol=warn_cheat_inapplicable`，全计划仅此一处（00-design:10、00.5 叶行均写 `run_pipeline` 内打 WARNING），⚙closure 会报 entry_symbol 未声明；00-design:25 α⁻ 命令只跑 `tests.test_studio_options_catalog tests.test_cheat_scope`，而 Launch.py 行为锚按 D2 应落 `desktop/tests/test_adapter_options.py`；claims.tsv:20 C19→03.1（产物在 03.3/03.4）、:13 C12→01.4（测试文件由 01.8 产出）→ 关闭条件：00.5 叶行/design/closure 三处统一符号名；α⁻ 命令覆盖负锚实际所在文件；C19/C12 叶指针改正。

observations: 并发写入：审计期间 W1 落地 S1/S5 两锚（复跑已绿，assert_red exit 1 属预期漂移，非缺陷）；本报告基线一律取 HEAD。
- 锚负向守卫空转：:165 patch 作用于 `load_module` 产生的游离模块实例（未入 `sys.modules`），且 args 含 `--dry-run`，C5「无表不触发下载」实际无有效断言。
- 锚的 S6/RPGM README 断言已被现状满足：README.md:37 已有 "## Windows desktop app"，两份 README 首行已匹配 `RPG Maker.*(翻译|translat)`，PNG 已在（未跟踪）→ 该行红转绿只靠 `config.json`。
- 版本语义：00.6/D1 要替换的 "2.4.0" 是上游原版发行号（build.py:32 'Original v2.4.0 ZIP'；Studio.ps1:161/:172 是归档名与后端目录字面量，不可替换），与 SKILL.md metadata（HEAD "1.7.0"）不是同一事实；:22「game-pc2and 2.4.0 · 原始压缩包」替换后陈述为假；运行时可见标签实为三处（:16/:22/:50），非"两处"。
- 依赖声明互斥：00-proposal:5「依赖：无」vs 01-proposal:6「被依赖方：00-catalog（默认值常数）」；在途 studio_options.py:14-15 自带默认常数，与 01 的 `DEFAULT_LOCALIZATION_SOURCE` 成双真相，D6 未定归属。
- `TOP/specs/orchestration/spec.md:19`「pc2android.py MUST 只由 W3 单写」与 D4.2（`TOP/design.md:46`）、ORCHESTRATION.md:10、tasks.md:26（W1 由 Ω 写 inspect 接线）字面冲突；在途 inspect 载荷另加第四字段 `qlie`，超出 spec.md:41「只新增三字段」。
- 递归发现 + 默认 auto 的误命中面：MARKERS 含「中文/chs/对照」（HEAD :9305），任意子目录两列 xlsx 名含标记即被默认回写（HEAD 仅根目录且仅 QLIE），计划未要求表头校验；传 `www/` 时根目录对照表仍不可见（既有）。
- 其他：Studio.ps1→Launch.py 的动态选项值传输通道 D6 未定义，S1 端到端只靠文本契约与真机清单；CHANGELOG 1.7.0 仍「未发布」之上加 1.8.0；空间检查 2×HYMT3_MODEL_SIZE 在锚中未注入 `free_bytes`；fixture 字体为 4 字节零（:91），计划未写不可解析字体的降级规则；「README/宣传图与功能同提交」裁决无对应叶行（仅流程性）。

convergence: envelope-covered=yes;prior-root-causes=n/a;frontier=open;observations=open

verdict: 不放行

理由：F1–F4 使冻结症状锚在本机无法转绿（DoD D1/D9 不可达），F5/F6 是 D6 级口径缺口，而 D6 是 W2 启动门——W2 派发后改 D6 即重开叶。W1 已落地的 S1/S5 不受影响；七项均可通过修订 D6/spec/台账关闭，无需重构计划。
