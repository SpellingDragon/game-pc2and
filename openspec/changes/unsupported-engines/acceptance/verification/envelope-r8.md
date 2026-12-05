# 审核包络 r8（冻结于派发前，R41）—— 06/07/08 三域首次独立语义审查（S8 扩展域）

- changed: 不适用——本轮为三域落档后的首次完整审查（非修复确认轮）。审查对象为三域六件套现状：changes/06-srpgstudio-adapter/、changes/07-artemis-adapter/、changes/08-prison-adapter/（proposal/design/tasks/spec/closure.tsv/derived.tsv 全部），加一级 design.md 的 D2/D3 中三域行、一级 tasks.md 的 W2/W3/W5 中三域行、05 域 tasks.md 的 05.8–05.10 三行。
- invariants:
  - a 结构机判：三域 `bash validate.sh sub <域目录>`、`bash validate.sh closure <域目录>` 各自 exit 0（closure 中 W3 未实施项的既有红不属于本包络，见 exclusions）。
  - b 叶行三要素：三域 tasks.md 每个 `- [ ]` 叶行含「编号 + 动词开头产出 + `—— 验证：` 命令」；每条叶行验证命令中出现的测试名，须在该域设计或任务书中同域可解析（可指向域文档规定的测试文件与名）。
  - c 事实一致性（以各域 proposal「现状事实」为准，审 spec/design 不得与之矛盾）：06 = SRPG Studio 1.316 / SapphireSoft、引擎 id `srpgstudio`、`SDTS`/`SRTS` v10/`system.dat` 16 B 摘要、per-record CryptoAPI 加密且变换未定、JS 宿主 Boa 钉版自建 Context（Ω 裁决 B 与两条先例路径）；07 = Artemis Engine Rev.3083（iMel）、引擎 id `artemis`、4 个独立 `pf8` 卷（658/2234/10111/292 = 13,003 唯一名）、pad = SHA-1(index[7:7+index_size])、`.ipt` = Lua 5.1 源码、`.asb` 有 VNTranslationTools（MIT）语法参照；08 = 引擎/crate 名 `prison`（NekoPack 仅列别名）、原生逻辑移植形态（876 函数 / 294 KB 模块表）、文本表 3,642 段 / 51,997 字**不入仓**、运行期从用户 `game.exe` 只读重建并按 SHA-256 身份校验、`system.dat` = 261×u32、`save.dat` 原生导入留 `Open`（ADR 0105）、`.tad` = q 头 + PNG 串。
  - d adopt 契约不缩水（✗R29）：三域 spec/proposal 不得出现将契约限定为「样本触达子集」或弱化未知分母的措辞；未知分母须显式写「未知/未知待定」。
  - e 三锚：三域 tasks.md 与 design.md 的 α⁺/α⁻/αᶜ 定义逐字一致（可 sha 比对），且 α 测试名在域内自洽。
  - f T 面归属：三域中根 `Cargo.toml` `members`+`[workspace.dependencies]`、`Cargo.lock`、`docs/native-api/README.md` 索引（经 `tools/native_api_inventory.py` TITLES）、`docs/NATIVE_ADAPTERS.md`、launch 注册自含的归属声明与一级 D2 一致；不得出现 `crysmirror-mobile`/`crysirror-mobile` 注册点表述。
  - g 05 接线名一致性：一级 tasks.md 中 05.8/05.9/05.10 测试名与 05-integration 域 tasks/spec 中同名用例逐字一致（`test_srpgstudio_apk_reaches_title`、`test_artemis_apk_reaches_title`、`test_prison_apk_reaches_title`），且五引擎识别判据与测试夹具特征文件相符（`data.dts`+`runtime.rts` / `root.pfs` / `system/system.dat`+`pic/*.tad`）。
  - h 运行非空转：三域验证命令中采用 `cargo test` 过滤运行者，须带逐名 `^test NAME ... ok` 核对（或 `--exact` + 计数断言），⊘ 仅 `cargo test <filter>` exit 0。
- exclusions: 06/07/08 域在 /tmp 的各叶实现工作树（进行中，不作证据）；CrySirror 仓内文档与代码；01–04 域与 05 域其余行（只审上述三行）；r1–r7 报告正文（审者不得读取，避免先验偏差）；closure.tsv 中 W3 未实施导致的既有红（只核对声明与三态在场，不要求闭环全绿）。
- probe-budget: 每条不变量 ≤3 个探针，总工具调用 ≤45；若触达预算，先写报告再退出。
- stop: 任一不变量不成立即 blocker 入 frontier；全部成立则 frontier 空、verdict 放行。观察项（包络外发现）记入 observations 字段，不阻塞。
