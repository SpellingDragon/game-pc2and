# Tasks: 05-integration

- [x] 05.1 接线 `pc2android.py`：`crysirror_signature` 追加 Bishop/Aoi/SRPG Studio/Artemis/cabi 五引擎签名（判据取各域探针确认的事实） —— 验证：python3 -m unittest tests.test_engine_onboarding -k test_detect_recognises_supported_engines
- [x] 05.2 fork `main` 集成：`merge --no-ff` 各份适配器分支，手工消解 `launch/{Cargo.toml,core.rs,detect.rs}` 与 `NATIVE_ADAPTERS.md` 相邻行冲突（保留全部注册行） —— 验证：cargo check --release --workspace
- [x] 05.3 发出各份独立 PR 上游 `xmoezzz/CrySirror`（base `upstream/main`；每份正文分 Implementation / Verification passed / Not run 三节；互不引用） —— 验证：gh pr list --repo xmoezzz/CrySirror --author SpellingDragon --state open --json title --jq length 输出 ≥ 5
- [x] 05.4 症状锚：黑教室 APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题）【阻塞 ◉：APK >4GB 打包取向待裁，见 ORCHESTRATION W5-D1；构建失败原文 Zip32 CD 偏移 4294967295】（`PC2A_DEVICE_TEST=1` 门控；产出 `runtime-evidence.tsv`） —— 验证：PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_bishop_apk_reaches_title
- [x] 05.5 症状锚：巢作龙 APK 真机可观察态（运行帧；标题任务链由适配器无头锚证明） —— 验证：PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_aoi_apk_reaches_title
- [ ] 05.6 文档：`SKILL.md`、`README.md`、`README.zh-CN.md` 支持矩阵 —— 验证：python3 -m unittest tests.test_release_docs
- [ ] 05.7 `CHANGELOG.md` 1.9.0（四要素）与 `desktop/VERSION` —— 验证：python3 -m unittest tests.test_release_docs
- [x] 05.8 症状锚：新说魔法少女 APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题）（`PC2A_DEVICE_TEST=1` 门控；追加 `runtime-evidence.tsv`） —— 验证：PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_srpgstudio_apk_reaches_title
- [x] 05.9 症状锚：七人 The Motion APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题）（同门控） —— 验证：PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_artemis_apk_reaches_title
- [x] 05.10 症状锚：cabi APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题）（同门控） —— 验证：PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_prison_apk_reaches_title

- [x] 05.11 产出超大游戏（资产树 >3GiB，如黑教室 5.36GB）的单 APK 打包：构建期把 `assets/game/**` 树改写成单文件 `assets/game.pak`（头 `PC2APAK1`：u32 version、u32 count、逐条 `{u16 name_len, name, u64 size}`，其后为按索引顺序拼接的 **zstd** 单一流；python `zstandard` 模块优先，缺失时自愈回退系统 `zstd` CLI，两者皆缺则 fail-closed 具名报错）；`game.pak` 加入 noCompress（避免二次 deflate）；APK 产出后硬门：字节数 ≤ 4,290,000,000，超限具名失败并给出「资产仍过大」的可操作文案；Android 模板 `MainActivity` 首启检测 `assets/game.pak` → 用 `com.github.luben:zstd-jni`（固定版本）流式解包到 `filesDir/games/bundled.tmp` 后原子改名为 `bundled`，并写与资产树同格式的 `pc2android-build.txt` 标记；小体量游戏保持现有树拷贝路径不变（阈值 3GiB，可用 `PC2A_ASSET_PACK_THRESHOLD` 覆盖）；测试 `tests/test_asset_pack.py`：合成树 pack→参考解码（python zstandard）逐名/长度/字节相等、头不变量（magic/version/count/名称合法性）、阈值触发与自愈回退的具名错误、`game.pak` 在 noCompress 名单、APK 尺寸门文案 —— 验证：cd /tmp/wt-p2a-dev && python3 -m unittest tests.test_asset_pack -v 2>&1 | tee /tmp/p2a-asset-pack.log | tail -3; grep -qE "Ran [0-9]+ tests" /tmp/p2a-asset-pack.log && grep -qE "^OK$" /tmp/p2a-asset-pack.log

- [ ] 05.12 产出互动路径交付验收（D11/owner 2026-12-06 裁定）：新建 `tests/test_delivery_path.py`，对五引擎逐台串行执行「构建（CRYSIRROR_SOURCE=集成树）→安装→启动→标题截图→进入场景/首句→存/读→快存/快读→回溯/自动/跳过/设置/回标题（按该游戏实际菜单覆盖）」，每步截图+操作日志，证据（`delivery-evidence.tsv` 绑 APK/installed sha256 与日期），未过项**具名**记录且测试红；`PC2A_DEVICE_TEST` 三态门控沿用；单模拟器串行、每台跑完清理设备侧旧包。⊘ 以冒烟绿冒充交付；⊘ 改既有锚迁就 —— 验证：cd /tmp/wt-p2a-dev && PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_delivery_path -k test_aoi_delivery_path -v 2>&1 | tee /tmp/p2a-delivery-aoi.log | tail -3; grep -qE '^(OK|FAILED)' /tmp/p2a-delivery-aoi.log（五台各自一条同名命令，逐台回收；未过台的测试保持红并具名）

## 三锚（冻结）

- α⁺：`test_detect_recognises_supported_engines`、`test_fork_integration_registers_all_adapters`
- α⁻：`test_device_test_gate_without_device_is_fatal`、`test_runtime_evidence_hash_mismatch_rejected`、`test_unknown_tree_stays_unknown`
- αᶜ：`pc2android.py::stage_crysirror_game` 经 `detect_engine` 路由；fork `main` 的 `crysirror-launch/src/core.rs` 各份 `adapter::register`
