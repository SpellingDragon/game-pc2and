# code-audit-recheck
verifier: 独立只读复核员（≠实施者≠前审者，无历史上下文；全程未改任何被审文件、未 commit）
scope: code-audit.md findings 修复收口 + 修复 delta 抽查
inputs: acceptance/code-audit.md、修复后代码现场（skills/pc2android/scripts/{localization_core,localization_dispatch,krkr,reallive,malie,siglus}_localization.py、pc2android.py 接线与 CLI、tests/ 与 tests/crossread/）
not-given: Ω 裁决理由与修复实施者战报未提供
commands:
- python3 -m unittest discover -s tests（run 1，cwd=/Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and，153 tests OK）→ exit 0
- python3 -m unittest discover -s tests（run 2，153 tests OK）→ exit 0
- CLAIMS_SRC=skills/pc2android/scripts bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/engine-localization-adapters f（跑两次；第二次取 C3/C4/C5 变异击杀行，C4 变异击杀 failed=5、C5 forbid 已绝 + 变异击杀 failed=1、C3 变异击杀 failed=1）→ exit 0
- find . -name "*.orig" -o -name "*.rej"（零命中，P1 残留清除实证）→ exit 0
- grep -rn -i "injected\|localized scripts" skills/pc2android/scripts/ tests/（生产代码与 docstring 零超范围宣称；命中仅 test_localization_fixtures.py:145 反向守卫与 test_krkr_localization.py:47 中性 docstring）→ exit 0
audit-envelope: changed=M1/M2/polish1-9 修复;invariants=原始档案零改写/零钩子/未命中字节保真/报告八键/编码承诺;exclusions=qlie 内部/crysirror 树/openspec 文档;probe-budget=6;stop=清单全覆盖

## 逐项核对（文件:行 证据）

### 1. M1 关闭 —— 是
- 安装接线：pc2android.py:3229-3262 `install_reallive_override`（仅新增：3253-3257 同名即 raise，`copy2` 前零覆盖路径；3250-3252 拒收外来文件）；pc2android.py:3341-3348 在 staging 的 localize 之后把覆盖目录 loose 文件装入 `destination`（暂存游戏根）。
- 测试钉住：tests/test_localization_fixtures.py:88-145（装入暂存根、覆盖产物留暂存根外、装入字节与覆盖目录逐字节相同、原始档案与整个源树零改写、报告恰为八键、REMEDIATION 含 installed 措辞且无 injected）；147-159（同名冲突 raise 且原字节保持 b'original'）；161-171（外来文件拒收且游戏根零写入）。
- 变异可杀：claims C4（command 指向 tests.test_localization_fixtures）变异击杀 failed=5，与该模块触及 `localize_game` 的 5 例精确对应，含 `test_reallive_override_installed_into_staged_root`；conflict/foreign 两例自带反例断言（特定异常+原字节保真）。
- 扫描口径一致：reallive_localization.py:753 提取仅认 12 字符 `SEENnnnn.TXT`、:925 写名 `f'SEEN{number:04d}.TXT'`；pc2android.py:3232-3234、:3347 注释与日志明指 boot 只扫游戏根 `SEENnnnn.TXT`——与前审所引 crysirror-reallive/src/adapter.rs:268-283 口径一致（crysirror 树不在本审范围，沿用前审引证）。

### 2. M2 关闭（收窄宣称）—— 是
- 无超范围宣称：探针 5 生产/测试 grep 零「injected N localized scripts」类措辞。
- 日志量纲：pc2android.py:3344-3346「({matched} translated catalog sources)」= catalog 源数；:3351-3353 非 reallive 引擎「runtime mount pending (see acceptance/device-checklist.md)」。
- 挂载未接线如实表述（产物已生成+交叉读可解析+挂载待接线）：krkr_localization.py:4-8（产物是 CrySirror reader 可解析的合法 XP3、原始档案逐字节不变、`KrkrPatch.json patchArchives` 遮蔽挂载 not wired yet）；malie_localization.py:2-8（普通 LIBP、reader 可解析、shadow 挂载 not wired yet）；siglus_localization.py:2-7（完整 Scene.pck ABI、reader 可解析、运行时挂载 not wired yet）；reallive_localization.py:3-9（已接线路径如实写明安装在 staging 层完成）；CLI help pc2android.py:4207「writes a translation override artifact (runtime mounting is a separate step…）」。

### 3. polish 1–9 逐条
- P1 ✓：find .orig/.rej 零命中（探针 4）。
- P2 ✓：`skip_override` 全仓零命中；生产 `extract_texts` 零命中（仅 tests/test_reallive_localization.py:56 测试自备）；`stats['codec']` 零命中（siglus_localization.py:345,349 的 `codec` 为 override_string_encryption 语义，非死键）；`changed_scripts/replaced_*/skipped_*` 在四适配器零命中（qlie_localization.py 内同名键属排除面）。报告八键未动：localization_core.py:12-21 `REPORT_KEYS`，tests 精确集合断言 test_localization_fixtures.py:111-114、test_malie_localization.py:157、test_reallive_localization.py:288、test_krkr_localization.py:88,363-365。
- P3 ✓（siglus 三方一致）：docstring siglus_localization.py:725-726「counts the scene chunks that carry at least one text unit」；实现 :759 `sum(1 for … if any(script.strings))`；空场景 fixture 断言 tests/test_siglus_localization.py:226-243（空场景不计入 scripts_total 但照常进覆盖包）。跨适配器残余见 observations#2。
- P4 ✓：siglus 鸭子防御删除（siglus_localization.py:601 直接 `catalog.adapter` 检查、:605 直接 `exact_map()`）；断言收紧 tests/test_siglus_localization.py:180 `assertRaisesRegex(RuntimeError, 'received a qlie catalog')`、:182 `assertRaises(AttributeError)`；TypeError 仅存于 :650 SceneEntry 真类型校验（非防御漂移）。
- P5 ✓（非恒真）：tests/test_localization_dispatch.py:22-29 `RUNTIME_SCAN` 冻结模块清单＋:76 在场断言＋:81 非空断言；claims C5 机判「forbid 已绝 runtime_translation」＋变异击杀 failed=1（mutations/C5.diff 注入 `# runtime_translation` 被杀）；行为面另有 tests/test_localization_symptom.py:32-58,83-95 兜底。
- P6 ✓：tests/localization_fixtures.py:1-7 按现状重写（四引擎由 fixtures_ 各引擎同名模块提供；缺模块仍 NotImplementedError）。
- P7 ✓：tests/crossread/common.sh 收口（:1-16 规范 env 名 CRYSIRROR_ROOT/CROSSREAD_CACHE_ROOT＋旧名一次性兼容说明；:27-30,42 默认尊重 TMPDIR；:48-55 工具链门槛从 CrySirror workspace `rust-version` 派生，MIN_MINOR 硬编码已绝；:93-95 统一恒 cargo build）；selftest 全四引擎（run_crossread.sh:55-62）；malie 清单补 `[workspace]`（tests/crossread/malie/probe/Cargo.toml.template）。残余见 observations#3。
- P8 ✓（按裁决）：siglus 源 pack 单次 `load_pack` 透传（siglus_localization.py:737-738,753；extract_scripts/build_override_pack 保留 `pack=None` 旧签名并存 :569,:640）；写盘后校验独立重读保留并注释（:734-736「builder and verifier still take their truth independently」，:687 `read_pack(path)` 读写盘产物）。
- P9 ✓：组合显式报错——parse_args 层 pc2android.py:4234-4235 `parser.error('--localization-engine cannot be combined with --localization-source hymt3')`；暂存层 :3283-3287（QLIE 游戏拒 `--localization-engine`）、:3292-3296（非 QLIE 拒 hymt3）。测试钉残余见 observations#4。

### 4. 修复 delta 抽查 —— 未见语义漂移/断言弱化
- malie report wiring：malie_localization.py:365-374 八键齐；:370 `unmatched = len(scripts) - len(changed)`（未改写脚本条目）与冻结表逐引擎钉死一致；:353-359 零匹配/零产出显式 raise；tests/test_malie_localization.py:25-32,157 键集精确断言。
- siglus 注释：siglus_localization.py:734-736 注释与实现相符（校验器 :685-698 从磁盘重读产物、逐场景比对 payload）。
- common.sh 抽取：四脚本均 source common.sh（run_crossread.sh:17、run_crossread_malie.sh:20、run_crossread_reallive.sh:25、run_crossread_siglus.sh:25）；krkr 由 `-nt` 缓存跳过改恒 build、门槛由硬编码改派生，均属 P7 既定统一项而非漂移；断言未见弱化（test_siglus 三选一断言改具体断言为收紧）。

### invariants 抽查
- 原始档案零改写：各适配器 before/after 树摘要比对（krkr_localization.py:440-441、reallive_localization.py:969-998、malie_localization.py:350,363-364、siglus_localization.py:733,755-756）＋tests 全引擎 `assertEqual(before, hash_tree)`。
- 零钩子：C5 forbid＋tests/test_localization_symptom.py:62-95（一次运行只新增覆盖产物、无运行时翻译 JSON）。
- 未命中字节保真：tests/test_siglus_localization.py:129-130 `test_siglus_extract_preserves_unmatched_bytes`＋`fx.assert_unmatched_preserved`（fixtures 通用层）。
- 报告八键：localization_core.py:25-47 严格校验（计数键拒 bool、override_path 必绝对、original_unchanged 必 True）。
- 编码承诺：各适配器 report['encoding']＋reallive 写盘后 GBK 元数据复核（reallive_localization.py:955-959）＋krkr 编码族测试（tests/test_krkr_localization.py:191 附近）。

## observations
1. [非阻断] install 日志计数含 manifest：pc2android.py:3259 把 `override-manifest.json` 计入 `installed`，:3346 「installed {len} loose scenes」将 manifest 计为一景（实际场景数+1）。仅措辞失准，M2 量纲修复（matched=catalog 源）不受影响。处置：留档待后续 polish。
2. [非阻断/latent] scripts_total 跨引擎口径残余：krkr_localization.py:362,458、reallive_localization.py:854,992、malie_localization.py:367（docstring :342 明写 count script entries）仍按条目计数；仅 siglus 实现「含文本单元」过滤。冻结表 design.md:56 措辞属排除面（openspec 文档），生产 docstring 与各自实现自洽；仅零文本脚本/场景存在时显形。处置：前审 P3 级（非阻断）留档。
3. [非阻断] run_crossread_malie.sh 渲染后缺 `@CRYSIRROR@` 占位残留检查（其余三脚本有：run_crossread.sh:107-110、run_crossread_reallive.sh:42-45、run_crossread_siglus.sh:58-61）；占位残留会以 cargo build 失败显形（exit 3，fail-loud 不变）。处置：cosmetic，留档。
4. [非阻断] P9 两条组合报错路径（pc2android.py:3283-3287、3292-3296、4234-4235）无测试钉住（tests/ 零命中对应文案）；规格只要求显式报错，行为已实证在档。处置：留档，建议后续补钉。

## convergence
envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed

verdict: 可合并
