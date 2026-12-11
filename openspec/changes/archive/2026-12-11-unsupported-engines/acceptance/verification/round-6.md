# Verification round-6: unsupported-engines（最终态确认）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，未读其它轮次报告）
scope: 包络 r6 的不变量 A–F
inputs: envelope-r6.md；一级 design.md（L7–16 窗口）、tasks.md、specs/orchestration/spec.md、proposal.md、ORCHESTRATION.md、acceptance/DOD.md；changes/02-bishop-adapter 的 tasks.md、design.md、proposal.md、specs/bishop-adapter/spec.md；changes/03-aoi-adapter 的 tasks.md、design.md、proposal.md、specs/aoi-adapter/spec.md（含 L21–36、L75–102、L119–127 窗口）；changes/05-integration 的 design.md、proposal.md、tasks.md、specs/engine-onboarding/spec.md（以上非窗口者均为 grep/Python 定向命中行）；未读：changes/04、acceptance/verification/ 其余文件（仅列过文件名）
not-given: 未获得 Ω 的自审结论与其它审者结论；未被告知预期 verdict（ORCHESTRATION.md 为活文档，其 grep 命中行含历次轮次的一行摘要，非报告本体；本轮结论未以其为据）
envelope: acceptance/verification/envelope-r6.md

commands:
- `cd /Users/pengweiye/Documents/codes/game-pc2and; V=~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh; for c in top orch review; do bash $V $c openspec/changes/unsupported-engines >/dev/null 2>&1; echo "$c exit=$?"; done` → top exit=0 / orch exit=0 / review exit=0
- `for d in 02-bishop-adapter 03-aoi-adapter 05-integration; do bash $V sub openspec/changes/unsupported-engines/changes/$d >/dev/null 2>&1; echo "sub $d exit=$?"; done` → sub 02 exit=0 / sub 03 exit=0 / sub 05 exit=0
- A: `grep -rnoE "AOI_CENSUS_GAME|PC2A_AOI_GAME_DIR|GAME_DIR|CENSUS_GAME" changes/03-aoi-adapter --include="*.md"` → exit 0（9 处，全部为 `AOI_CENSUS_GAME`）
- A: `grep -rnoiE "[A-Za-z_][A-Za-z0-9_]*(_GAME|_DIR|CENSUS)[A-Za-z0-9_]*"` + `grep -rnoE "\$\{?[A-Za-z_][A-Za-z0-9_]*"` + export/env::var/getenv 形态扫描（03 域） → exit 0 / exit 0 / exit 1（无匹配）
- B: 只读 Python（枚举两域 tasks/design 含 `cargo test` 的行 → 11 条，design.md 两侧均 0）→ exit 0
- B: 只读 Python（每条叶行：`--exact` 后词集 / 正文反引号 `bishop_*|test_*` 集 vs `^test NAME \.\.\. ok` 核对集，断言 ⊇ 并报反向差）→ exit 0，all_ok=True
- C: `grep -rn 'test -z "\$(git' changes/02-bishop-adapter changes/03-aoi-adapter --include="*.md"` → exit 0（10 处）；只读 Python 结构化核对（guard 存在 + `-C` 同仓）→ exit 0
- C: 只读 Python（两域 spec.md L103–118 窗口 + 叶行/αᶜ diff 路径集 vs spec 花括号 9 crate）→ exit 0，8/8 集合相等
- C: `grep -rnoE "git diff[^`]*"` / `grep -rnE "Scenario: .*零改动|^- When .*git diff"` / `grep -rnE "cargo +nextest|cargo +bench"`（两域）→ exit 0 / exit 0 / 无匹配
- D: 只读 Python（枚举两域 tasks/design 的 α⁺/α⁻/αᶜ 行及反引号测试名）→ exit 0
- D: 只读 Python（α⁺/α⁻ 名 vs 叶行正文 / 「验证：」后命令 / `--exact` 参数 / `^test…ok` 核对，双向 + tasks≡design 逐字比对）→ exit 0，all_ok=True（首跑把「验证命令」窄化为 cargo test 参数致 02 伪违反，按包络原文「验证命令」定义重跑后消除）
- D: 只读 Python（两域 tasks.md 三锚节 L10–L14 窗口 + ⊘ 分布）→ exit 0
- E: `grep -rn "不可测裁决" changes/02-bishop-adapter changes/03-aoi-adapter --include="*.md"` → exit 0（8 处）；只读 Python 提取每处所在句 → exit 0
- E: 只读 Python（两域 spec.md L127–153 窗口）→ exit 0
- E: 只读 Python（02.1 叶行「验证：」后命令；03.1 流程条款括号 span 与括号后 cargo test 存在性）→ exit 0
- F: `grep -rn "T 零相交" design.md tasks.md specs/orchestration/spec.md` → exit 1（精确串零命中；措辞已统一为「T 行级零相交」）；`grep -rnE "零相交|相交|行级|行級"` 同三文件 → exit 0（4 行）
- F: `grep -rnE "三份|三域|另两域|三适配器|02[–-]04|…"`（全树 .md/.yaml，`--exclude-dir=04-nekopack-adapter --exclude-dir=verification`）→ exit 0（1 处）
- F: 只读 Python（`04|nekopack` 全部提及 + 放宽计词/区间扫描，19 份活文档）→ exit 0（8 + 71 处，逐条归类）
- 包络外（仅供 Observations）: 只读 Python（03 αᶜ/03.1 命令是否核对 L153 计数与哈希；两域 spec 逐 Requirement 锚注 census）→ exit 0；Read design.md L7–16 → exit 0

## Invariant checks
### A PASS — 03 域 .md 共 4 份（design/tasks/proposal/specs/aoi-adapter/spec.md；acceptance/ 下无 .md）。`AOI_CENSUS_GAME` 9 处（design.md:16,37×2；tasks.md:3,15×2；spec.md:145,147,151），语义一致（真实游戏目录、未设即具名报错）。同形扫描的其余命中为测试名 `test_census_requires_game_dir_env`、example/bin 名 `aoi_census`/`ws2_census.rs`/`corpus_census.rs`（先例文件名）、路径前缀 `$HOME`——均非环境变量。`PC2A_AOI_GAME_DIR` 零命中；`GAME_DIR`/`CENSUS_GAME` 仅作为上述子串出现。
### B PASS — 核对 11 行 / 40 名。02 tasks.md L4–L8（02.2–02.6，文件目标 `--test archive|image|vm|system|adapter`，无 `--exact`）：核对名 6/5/5/5/5，与正文反引号 `bishop_*` 名双向相等（missing=∅，extra=∅）。03 tasks.md L3–L8（03.1–03.6，`--exact`）：核对名 2/3/3/3/1/2，与命令名列双向相等（cmd==chk）。11 行均含 `test result: ok`×1；核对名无重复。02.1（L3）不含 `cargo test`，不在 B 对象内；为文档型叶，验证命令为具名断言链（见 E）。
### C PASS — 可执行形态 8 处全部有 guard：02 tasks.md:4,8,15 + design.md:137；03 tasks.md:4,7,15 + design.md:37。每处前接 `git -C <repo> rev-parse --verify -q upstream/main &&`，且 `-C` 仓与 `diff` 的 `-C` 仓同一（防空转 guard 检错仓）。8 处 diff 路径集均 = spec 花括号 9 crate（core/runtime/text/lua/resource/image/audio/video/formats-arc）。另 2 处命中为两域 spec.md:105 的锚声明片段（反引号内仅断言主体，无 guard），同句文字声明「含 `upstream/main` 存在性前置校验」并指明「命令内建」——非执行路径，记 Observations-1。
### D PASS — α⁺ 25 名（02×17、03×8）与 α⁻ 15 名（02×9、03×6）全部出现在本域 tasks.md 叶行正文。α⁻ 15/15 出现在某叶行「验证：」后命令内：03 为 6/6 在 `--exact` 参数 + 6/6 在 `^test NAME \.\.\. ok` 核对；02 为文件目标（无 `--exact`），9/9 在 `^test NAME \.\.\. ok` 核对。tasks.md 与 design.md 三锚行逐字相同（两域各 α⁺/α⁻/αᶜ）。反向同步亦成立：叶行核对名 ⊆ α⁺∪α⁻（40 = 25+15，无孤儿）。锚行内无未加反引号的裸测试名。
### E PASS — 8 处逐句核对约束对象：(1) 02/03 tasks.md:12 与 design.md:134/34 的 Ω 口径元句 ×4「流程性 MUST 为显式不可测裁决」——约束陈述形式；(2) 02 spec.md:131、03 spec.md:131 ×2【此子句为不可测裁决·诚实性条款】——紧邻子句均为「MUST NOT 以编译通过/单测通过/注册成功 声称…已验证 / 代替行为验证」，约束人的陈述；02 另写明「同句其余子句锚见句尾」，03 句尾亦列 03.6 grep 三标题 + `test_validation_doc_separates_evidence_classes` 锚；(3) 02 spec.md:147、03 tasks.md:3 ×2 流程条款——02 为 Requirement「探针证伪即停」的三个 MUST（只做静态分析 / 证伪或超限即停下回报 / 不自行缩减范围或转入动态分析），03 括号 span 精确覆盖「分母超限即停在 ◉ 回报」，括号后仍有 cargo test。可测产出未被吞并：02.1 为文档型叶，验证命令为具名断言链（`test -s … && grep -q 'BSXScript 3.3' … && grep -qE '分母未知|分母完整' … && ! grep -q 'Partial' …`），03.1 具 2 个 `--exact` 测试。
### F PASS — (1) 一级三文件中「零相交」措辞共 3 处：design.md:63、tasks.md:3、specs/orchestration/spec.md:25，均为「T 行级零相交」且紧随括号「文件级仅共享 PR 级相邻行，各域只追加自己的行」；无限定的「T 零相交」精确串零命中。ORCHESTRATION.md:41,44 的「T 零相交」为历史处置记录所指旧措辞，不在三文件内。(2) 19 份活文档（排除 changes/04 与 acceptance/verification）计词扫描：唯一「三份」为 proposal.md:46「三份域级规格」= 02/03/05 specs 且同句写明「`changes/04-nekopack-adapter/specs/` 随域停用，不转正」；「两域/各域/两个适配器/另一域/02–03/02/03」均指 02+03；04/nekopack 提及 8 处全为移出/证据/裁决语境（design.md:14,30；proposal.md:10,23,24,37,46；DOD.md:27；ORCHESTRATION.md:33）。无把停用域算入范围的计词。

frontier: 空

## Observations
- 1（C 邻接）两域 spec.md:105 锚声明片段 `test -z "$(git diff … upstream/main..HEAD …)"` 反引号内无 guard，仅同句文字声明「含存在性前置校验」并指明「命令内建」。非执行路径；单独复制该片段在无 `upstream/main` 的仓会空转。是否收紧为片段内建 guard 由 Ω 裁定。
- 2（口径）03 spec.md:116 Scenario「共享 crate 零改动」When 命令只列 4 crate（core/runtime/text/formats-arc），无 `--name-only`/guard/`test -z`；同文件 L105 锚与 03.2/03.5/αᶜ 命令为 9 crate。02 spec 无对应 When 命令（其对应 Scenario 为「共享缺口停点」）。
- 3（锚注）03 spec 有 3 个 Requirement 块无任何锚注、不引用测试名：L21「BOX8 脚本归档与 XOR 变换」（MUST×4，Scenario×2）、L75「脚本 VM 与 syscall 全量清单」（MUST×5，Scenario×4）、L119「crate README 记录 adopt 模式」（MUST×1，Scenario×1）。02 spec 除 L145（不可测裁决）外 8 块全有「锚：」。L75/L119 的 Scenario 可由测试名对应到 03.4/03.5/03.6 叶行；L21 的 XOR 正向 Scenario（解密首部 `AOIEV8`、逐字节相等）在 14 个具名测试中无名义对应者（`test_census_reads_synthetic_vfs_and_box` 为 census 层）——⚠️ 未从文档确认覆盖。
- 4（锚强度）03 spec.md:149–153 Scenario「真实目录分母与实测一致」Then「19 个归档、10,599 条目、40 个 BOX、352 个脚本，且游戏目录文件哈希不变」无任何命令核对：αᶜ 仅验 census exit 0 + 注册行 + 无自有解码器 + 共享 crate 零改动；L141 锚 `test_census_requires_game_dir_env` 只覆盖「未设即报错」。只读性（哈希不变）亦无命令。
- 5（E 邻接）03 spec.md:131 子句「未被样本游戏触达的清单条目 MUST 保持显式标注」无 exit 0 锚，亦未显式纳入【此子句为不可测裁决】（该标注紧邻后一子句）；仅 L137 以「Ω 复验逐条核对」承接。02 对应括号写明「同句其余子句锚见句尾」，03 未写。E 裁决不受影响。
- 6（F 邻接）design.md:7 标题「D1 路线裁决（两域互不相交）」无限定，与已限定的「T 行级零相交」用词同形；语义单元不同（路线/PR 独立性 vs 触碰集），D1 正文 L14 为「两个适配器各自独立 PR」。仅措辞风险。

observations: 6 条（原文见 ## Observations 节；Ω 逐条处置见 ORCHESTRATION 台账 r6 行）——此字段行为 Ω 应机判格式要求补入，内容仅指向审者原文
audit-envelope: changed=两域 tasks/design/spec + 05 design + 一级 design/tasks/orchestration spec; invariants=A B C D E F（见 envelope-r6.md）; exclusions=实现代码+用户WIP+历史报告+changes/04; probe-budget=每条 ≤3 且同根因合并; stop=任一不成立即 blocker
convergence: envelope-covered=yes; prior-root-causes=包络内面向 closed（A–F 全部成立；锚强度：B/C/D/E 逐名核对无缺口；口径：三锚行 tasks≡design 逐字相同、diff 路径集 8/8 = spec 9 crate）——包络外同形残留见 Observations 2/3/4（未读历史报告，无法判定是否属原 frontier 范围，留 Ω 裁定）; frontier=empty; observations=listed（1→C 邻接·Ω 裁定是否收紧密封片段；2→03 spec 口径·建议 L116 改为 9 crate 或改写为「见 L105 锚」；3→03 spec 锚注·建议补「锚：`test_…`」并确认 L21 XOR 正向 Scenario 的覆盖；4→03 αᶜ/spec·建议 αᶜ 补计数与哈希核对或把 L153 标为 Ω 复验项；5→03 spec·建议补「同句其余子句锚见句尾」；6→一级 design 标题·可选加「（路线级）」）
verdict: 放行
