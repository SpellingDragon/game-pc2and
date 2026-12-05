# Design: 05-integration

## 技术要点

- 引擎检测（`pc2android.py`）：`crysirror_signature` 的 `signatures` 表追加各条，判据来自各域探针确认的领域事实，⊘ 凭扩展名直觉：
  - `('Bishop', has('bsxx.ini') ∧ has_any('data/*.bsa'))`
  - `('SRPG Studio', has('data.dts') ∧ has('runtime.rts'))`、`('Artemis', has_any('root.pfs*'))`、`('Prison/cabi', has('system/system.dat') ∧ has_any('pic/*.tad'))`——判据已定稿（06.1/07.1/08.1 探针回报并经 Ω 复验，2026-12-05）
  - `('Aoi/AGS', has('AGS.dll') ∧ has_any('*.vfs'))`
  各条挂在 CrySirror 表内，`detect_crysirror_engine` 即返回 `crysirror`，`game_root` 下探随之生效。
- fork 集成：各份适配器分支各自 off `upstream/main`；05.2 在 fork `main`（已含 #29 降级与 #31 隧道）上 `merge --no-ff` 两分支，`launch/{Cargo.toml,core.rs,detect.rs}` 与 `NATIVE_ADAPTERS.md` 的相邻行冲突由 Ω 手工消解（保留全部各份注册行）；集成后 `cargo check --release --workspace`。
- pc2and 打包：`stage_crysirror_game` 走既有 CrySirror 流水线（fork 源 + 既有补丁链），两引擎由 `detect_engine` 自动路由，无需新分支；引擎名进 `--engine` 的既有 `crysirror` 值。
- 症状锚（D5 直译级）：`tests/test_engine_onboarding.py` 各用例各命名 `test_<engine>_apk_reaches_title`，门控 `PC2A_DEVICE_TEST=1`（无门 → Skip；有门缺设备 → Fatal；门开 → 真装真启真截）；`runtime-evidence.tsv` 登记 `source`（游戏目录哈希）、`artifact`（APK）、`installed`（`adb shell pm path` 拉回的 base.apk）三者 SHA-256，`artifact == installed` 且 `artifact mtime ≥ 全部 source`。
- 夹具级直译锚（首日红）：`test_detect_recognises_supported_engines` 用合成目录树（各引擎最小特征文件）断言 `detect_engine == 'crysirror'`——CI 可跑、不依赖用户 Downloads。
- 文档：`SKILL.md` 增两引擎段；`README.md`、`README.zh-CN.md` 支持矩阵增两行；`CHANGELOG.md` 1.9.0 四要素（内容/影响范围/触发条件/自查方法）；`desktop/VERSION` 同步。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 注册行归属 | 各适配器 PR 自含，05 只做 fork 集成消解冲突 | 上游先例 `883f732e` 单提交自含；crate-only PR 在宿主不可达 | 05 单写注册（各份 PR 变成死代码，评审面差） |
| 真机锚门控 | `PC2A_DEVICE_TEST=1` 三态门 | CI 无设备；有门缺设备必须 Fatal 而非 Skip（✗R24） | 无门静默跳过（假绿） |
| 各份 PR 的 base | `upstream/main`，互不引用 | 上游独立评审，任一被拒不拖累其余 | 一份大 PR（评审面过大，违背「一题一 PR」） |
| 共享面写者 | Ω 单写 `pc2android.py` 与 fork 集成 | 两域并行时的唯一越域者（R8/R22） | 域代理各改各的（同文件互踩，R17/R21） |

## 三锚（冻结）

- α⁺（正锚）：`tests/test_engine_onboarding.py::test_detect_recognises_supported_engines`、`test_fork_integration_registers_all_adapters` —— 验证：python3 -m unittest tests.test_engine_onboarding -v
- α⁻（负锚）：`test_device_test_gate_without_device_is_fatal`、`test_runtime_evidence_hash_mismatch_rejected`、`test_unknown_tree_stays_unknown` —— 验证：python3 -m unittest tests.test_engine_onboarding -v
- αᶜ（消费者锚）：`pc2android.py::stage_crysirror_game` 经 `detect_engine` 路由到两引擎（下列 grep 的目标是 fork `main` 的主检出 `/Users/pengweiye/Documents/codes/crysirror`——05.2 的合并落点，运行前须确认该树 `crates/crysirror-launch/` 无未提交改动；该树其它目录的用户 WIP 不在断言面内）；fork `main` 的 `crysirror-launch/src/core.rs` 含各份 `adapter::register` —— 验证：grep -n "crysirror_bishop::adapter::register\|crysirror_aoi::adapter::register" /Users/pengweiye/Documents/codes/crysirror/crates/crysirror-launch/src/core.rs
