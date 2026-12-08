# DoD: unsupported-engines

每条有判定方式；⊘ 以自述代凭据。

## D1 直译锚红转绿（✗R33）
- 判定：`tests/test_engine_onboarding.py::test_detect_recognises_supported_engines` 由红转绿；首日红日志 `acceptance/red/day1-engine-onboarding.log` 在档；回滚本变更的 `pc2android.py` 签名改动后该测试必红（双证据）。

## D2 真机冒烟锚（内部验证件，不等于交付）
> Ω/owner 裁定（2026-12-06）：本项仅证明构建/安装/启动与可观察态，属**冒烟级内部验证件**；交付判定以 D11 为准。
- 判定：`PC2A_DEVICE_TEST=1` 下 `test_bishop_apk_reaches_title` 与 `test_aoi_apk_reaches_title` 各绿一次；`runtime-evidence.tsv` 经 `validate.sh runtime-evidence` exit 0，artifact == installed ∧ artifact mtime ≥ 全部 source。

## D3 adopt 契约清单如实（✗R29：追认不得缩小）
- 判定：`docs/native-api/{bishop,aoi}.md` 各含操作码/syscall 全量清单，每条标 `Handled` / `Open` / `OriginalNoop`，并有「未知分母」节；`Open` 条目在运行时具名可见失败（负锚绿）。⊘ 以“样本游戏触达的子集”冒充全量。

## D4 共享 crate 零改动
- 判定：两份 PR 分支各自 `git diff upstream/main..HEAD -- crates/crysirror-{core,runtime,text}/` 为空。

## D5 上游 PR
- 判定：两份独立 PR 已发向 `xmoezzz/CrySirror`（base `upstream/main`，互不引用，各自含注册行）；正文分 Implementation / Verification passed / Not run 三节。

## D6 独立验证（✗R39/R41）
- 判定：`acceptance/verification/` 含 round-1…N 报告，末轮 frontier 空 + verdict 放行；`validate.sh verify <top> f` exit 0。

## D7 全量门禁
- 判定：game-pc2and `python3 -m unittest discover -s tests` exit 0；fork main 集成分支 `cargo check --release --workspace` exit 0。

## D8 范围收缩有据且可逆
- 判定：Unity（用户裁决 S4′）在 proposal 留有逐字裁决；cabi 的"非脚本化"探针结论（四论断经 Ω 复验）留档于 `changes/04-prison-adapter/`，并依 S8 以逻辑移植形态在 08 域重新接入（范围收缩有据、再纳入亦有据）。

## D9 「支持」的语义边界（必答一问的落点）
- 判定：CHANGELOG 1.9.0 与 README 支持矩阵对本变更的各引擎**明示**：“可构建 APK 并启动到标题画面；脚本系统按 adopt 契约实现，`Open` 条目见 `docs/native-api/`；⊄ 可玩性保证”。⊘ 让“支持”被读成“可玩”。
- 触发后续变更的条件：任一引擎的 `Open` 清单非空且用户需要继续游玩 → 另立变更补齐契约，不以本变更的名义扩 scope。

## D11 交付验收（互动路径，完成定义；owner 2026-12-06 裁定）
- 判定：按 `skills/pc2android/README.md`「验收与证据/交付门槛」执行——每台引擎的构建须通过**互动路径验收**方可视为「接入完成」：路径只看控制面（实机输入逐键生效）、菜单面（打开菜单并完成菜单内操作，优先存/读；验收点位不可达的菜单项具名记「不可达」）与翻译（中文渲染与译文落位），游玩深度止于跨过一个场景（owner 2026-12-08 裁定）；逐项截图与操作，证据绑定构建 sha 与日期；未过项与不可达项显式记录。
- 状态口径：D11 未过的构建只是内部验证件（⊘ 进入交付目录/对外发布）；本变更的「接入完成」逐引擎以 D11 绿为准。
- 判定命令：`PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_delivery_path -k test_<engine>_delivery_path`（叶 05.12 冻结）。

## D10 负结果条款
- 判定：探针若证伪（Bishop `bsxx.dat` 不可静态解码 / Aoi 操作码分母不可静态恢复），证伪证据与已尝试手段入 `docs/native-api/<engine>.md` 的 Evidence 节并在台账留结论行；run 不删。
