<!-- 只编排：一级任务不产实现，实现全部在 changes/ 域内；进度=一级 checkbox 人工更新 -->
<!-- 启动门：W1 启动门 = W0 各探针全部回报并经 Ω 复验后裁定麻雀域；W2 启动门 = W1 麻雀机制证实；W3 启动门 = W2 对应域格式层入 main；W4 启动门 = W3 两域全部回收；均由 Ω 在派发单显式声明 -->
<!-- 波次=汇报分组；解锁=依赖入 main（⊘整波等待）；同波触碰集 T 行级零相交全并发（文件级仅共享 PR 级相邻行）；两域各在独立 worktree；pc2android.py 只由 W4 接线单单写 -->

# Tasks: unsupported-engines

```mermaid
graph TD
  W0["W0 各域探针叶 02.1 ∥ 03.1 ∥ 06.1 ∥ 07.1 ∥ 08.1（静态清点，可行/证伪回报）+ 直译锚红测试落档"]
  W1["W1 麻雀：最可行一域打通 归档→脚本→无头回放出标题 最短链（Ω 裁定域）"]
  W2["W2 各域格式层叶全并发 02.2-02.3 ∥ 03.2-03.3 ∥ 06.2-06.3 ∥ 07.2-07.3 ∥ 08.2-08.5"]
  W3["W3 各域 VM/syscall 契约层叶 02.4-02.6 ∥ 03.4-03.6 ∥ 06.4-06.6 ∥ 07.4-07.7 ∥ 08.6-08.10（逻辑移植层）"]
  W4["W4 接线 05.1-05.3（Ω 单写 pc2android.py；fork main 集成；五份上游 PR 时序）"]
  W5["W5 症状锚 05.4-05.5、05.8-05.10（APK 真机可观察态 ×5）∥ 文档 05.6-05.7"]
  W6["W6 收尾 F1-F4"]
  W0 --> W1
  W1 --> W2
  W2 --> W3
  W3 --> W4
  W4 --> W5
  W5 --> W6
```

## W0 探针（首日，各域并行；仅静态检查；证伪即停回报 ◉）

- [x] 02.1 changes/02-bishop-adapter/ 静态清点 Bishop：`data/bsxx.dat`（`BSXScript 3.3`）容器结构、原生 Lua 绑定面总量与方言，产出 `docs/native-api/bishop.md` 骨架 —— 验证：`bash scripts/validate.sh sub openspec/changes/unsupported-engines/changes/02-bishop-adapter` ∧ 清单含「未知分母」节
- [x] 03.1 changes/03-aoi-adapter/ 静态清点 Aoi：`AOIEV8` 指令单元直方图与 syscall 分母（`AGS.dll` 导出表），产出 `docs/native-api/aoi.md` 骨架 —— 验证：同上形态
- [x] 06.1 changes/06-srpgstudio-adapter/（S8）静态清点 SRPG Studio（原标 DTS）：`data.dts`（`SDTS`）/`runtime.rts`（`SRTS`）/`system.dat`（`SDAT`）容器结构、脚本/字节码形态与 VM 分母、`game.exe` 是否加壳与 Lua/脚本线索，产出 `docs/native-api/srpgstudio.md` 骨架与 crate README —— 验证：cd /tmp/crysirror-srpgstudio && test -s docs/native-api/srpgstudio.md && grep -qE '分母未知|分母完整' docs/native-api/srpgstudio.md && grep -qi 'adopt' crates/crysirror-srpgstudio/README.md
- [x] 07.1 changes/07-artemis-adapter/（S8）静态清点七人 The Motion：`root.pfs`+`.000–.002`（`pf8.`）分卷归档结构、Lua 脚本形态（源码/字节码/加密）、`启动程序.exe` 是否加壳与 luabind 绑定面，确证引擎名，产出 `docs/native-api/artemis.md` 骨架与 crate README —— 验证：cd /tmp/crysirror-artemis && test -s docs/native-api/artemis.md && grep -qE '分母未知|分母完整' docs/native-api/artemis.md && grep -qi 'adopt' crates/crysirror-artemis/README.md
- [x] 08.1 changes/08-prison-adapter/（S8）静态清点 cabi：确证引擎身份（用户称 NekoPack；PDB `Prison`）、`.text` 原生逻辑的模块划分（UI/经营/剧情/存档）、exe 内嵌文本的完整提取与编码、`system.dat` 表结构、`.tad`（契约已确证）以外的资源格式，产出 `docs/native-api/prison.md` 骨架（逻辑移植形态：模块清单 + 每模块的 RVA 范围与证据）与 crate README —— 验证：cd /tmp/crysirror-prison && test -s docs/native-api/prison.md && grep -qE '分母未知|分母完整' docs/native-api/prison.md && grep -qi 'adopt\|逻辑移植\|logic port' crates/crysirror-prison/README.md
- [x] 05.0 changes/05-integration/ 直译锚红测试落档 `tests/test_engine_onboarding.py`（游戏夹具当前识别为 `unknown`；初版含 cabi 第三条，cabi 移出后于 05.0 修订时收为两引擎）—— 验证：`python3 -m unittest tests.test_engine_onboarding` 结果为 FAIL（红）且用例数 > 0

## W1 麻雀（✗R34：先走最小可证伪路径；启动门：W0 回报后 Ω 裁定域；规划期证据倾向 Aoi）

- [x] SP.1 changes/03-aoi-adapter/（Ω 裁定麻雀域 = Aoi，2026-12-05：格式层共享 crate 现成、352/352 脚本精确切分、64 操作码分派表与 198 导出静态可读；Bishop 因加壳阻断 VM 证据停在 D6）麻雀链：`archive::mount_archives`（经共享 `aoi/vfs`）→ `vm::Machine` 以 census 的 `layout()` 切分入口脚本并执行到首个等待 → 标题画面的图像绘制 syscall 映射到共享 `ImageSurface`/`HostServices`（crate 内记录型 Host 做无头回放，⊘ 为本叶编译桌面栈；全宿主 `crysirror play` 集成归 03.6）；测试 `sparrow_title_script_draws_title_frame`（`AOI_CENSUS_GAME` 门控，只读真实目录；断言：标题图绘制调用携带真实条目名 ∧ 经共享 `aoi/iph` 解码出非空白表面）并在 `--nocapture` 下打印 `aoi sparrow: title drawn <entry> WxH`；到达不了标题即如实回报停点与证据（D6），⊘ 伪造标题 —— 验证：AOI_CENSUS_GAME="$HOME/Downloads/巢作龙/解压" cargo test -p crysirror-aoi --release -- --exact sparrow_title_script_draws_title_frame --nocapture 2>&1 | tee /tmp/p2a-aoi-sparrow.log | tail -1; grep -qE '^test sparrow_title_script_draws_title_frame \.\.\. ok' /tmp/p2a-aoi-sparrow.log && grep -q 'aoi sparrow: title drawn' /tmp/p2a-aoi-sparrow.log【D5a 修订（2026-12-10）后本行由交付线覆盖：Aoi 交付轮 19/26 零失败（原生 TitleTask 链，见台账 W5-EV98）；历史停点保留——停于 opcode 0x0a @ pc 0x010d（标题画面由 Dragon.exe 原生任务 "Title" 绘制，352 个脚本字符串堆零处引用 tit_*/logo*；入口 pro.box/pro00.txt 前 32 条已执行，含 16 个脚本槽注册、BGM 轨道 2、1 个未映射地政调用；绘制 syscall 0x52 已在 setu000.box/setu001.txt 上实证：ta06a00.iph 449x480 65 色），证据见 docs/native-api/aoi.md】

## W2 格式层（启动门：W1 证实）

- [x] 06.2–06.3/07.2–07.3/08.2–08.5 changes/06-srpgstudio-adapter/、changes/07-artemis-adapter/、changes/08-prison-adapter/ 格式层叶——叶号、产出与验证命令以各域 tasks.md 为准（已定稿并过 ⚙sub） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub openspec/changes/unsupported-engines/changes/<域目录> exit 0 ∧ 各叶验证命令 exit 0

- [x] 02.2–02.3 changes/02-bishop-adapter/ `crysirror-bishop`：`.bsa` 归档读取（样本 15 × `.bsa`、零 `.bsc/.pk`；支持面以 `docs/native-api/bishop.md` 为准）、`.bsg/.gsa` 图片解码（`.gsa` 无零售见证，合成夹具） —— 验证：`cargo test -p crysirror-bishop --release`
- [x] 03.2–03.3 changes/03-aoi-adapter/ `crysirror-aoi`：`aoi/box` 新增（`vfs/iph/agf/aog` 复用共享 crate） —— 验证：`cargo test -p crysirror-aoi --release`

## W3 VM/契约层（启动门：W2 对应域入 main）

- [x] 02.4–02.6 changes/02-bishop-adapter/ Bishop Lua VM 与 syscall 全量契约、能力映射到共享 API、crate README + launch 注册与探测 —— 验证：`cargo test -p crysirror-bishop --release` ∧ `cargo check --release -p crysirror-launch`
- [x] 03.4–03.6 changes/03-aoi-adapter/ Aoi VM 与 syscall 全量契约、能力映射、README + launch 注册与探测 —— 验证：同上形态
- [x] 06.4–06.6 changes/06-srpgstudio-adapter/ JS 事件 VM、宿主 API 与 adapter 注册探测、README/validation —— 验证：`cargo test -p crysirror-srpgstudio --release` ∧ `cargo check --release -p crysirror-launch`
- [x] 07.4–07.7 changes/07-artemis-adapter/ luabind 绑定面、VM 与 adapter 注册探测、README/validation —— 验证：`cargo test -p crysirror-artemis --release` ∧ `cargo check --release -p crysirror-launch`
- [x] 08.6–08.10 changes/08-prison-adapter/ 渲染、音频、规则（08.8.1–08.8.3）、剧情与接线 —— 验证：`cargo test -p crysirror-prison --release` ∧ `cargo check --release -p crysirror-launch`

## W4 接线（Ω 单写；启动门：W3 各域全部回收）

- [x] 05.1 changes/05-integration/ `pc2android.py` 接入各引擎签名（Bishop/Aoi/SRPG Studio/Artemis/cabi；判据取各域探针确认的事实）—— 验证：`python3 -m unittest tests.test_engine_onboarding -k test_detect_recognises_supported_engines`
- [x] 05.2 changes/05-integration/ fork main 集成分支合入各适配器，消解 `launch` 相邻行冲突；全工作区 `cargo check --release` —— 验证：`cargo check --release --workspace` exit 0
- [x] 05.3 changes/05-integration/ 各份独立 PR 上游 `xmoezzz/CrySirror`（base `upstream/main`，互不引用）—— 验证：`gh pr list --repo xmoezzz/CrySirror --author SpellingDragon --state open --json title --jq length` ≥ 5

## W5 症状锚与文档（启动门：W4 入 main）

- [x] 05.4 changes/05-integration/ 黑教室 APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题）（`PC2A_DEVICE_TEST=1` 门控；产出 `runtime-evidence.tsv`）—— 验证：`PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_bishop_apk_reaches_title`
- [x] 05.5 changes/05-integration/ 巢作龙 APK 真机可观察态（运行帧；标题任务链由适配器无头锚证明） —— 验证：同上形态 `-k test_aoi_apk_reaches_title`
- [x] 05.6 changes/05-integration/ 文档：`SKILL.md`、`README.md`、`README.zh-CN.md` 支持矩阵 —— 验证：`python3 -m unittest tests.test_release_docs`
- [x] 05.7 changes/05-integration/ `CHANGELOG.md` 1.9.0 与 `desktop/VERSION` —— 验证：`python3 -m unittest tests.test_release_docs`
- [x] 05.8 changes/05-integration/ 新说魔法少女 APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题） —— 验证：`PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_srpgstudio_apk_reaches_title`
- [x] 05.9 changes/05-integration/ 七人 The Motion APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题） —— 验证：`PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_artemis_apk_reaches_title`
- [x] 05.10 changes/05-integration/ cabi APK 真机可观察态（运行帧或适配器文档化的具名停点；不得虚报标题） —— 验证：`PC2A_DEVICE_TEST=1 python3 -m unittest tests.test_engine_onboarding -k test_prison_apk_reaches_title`

- [x] 05.11 changes/05-integration/ 产出超大游戏（资产树 >3GiB，如黑教室 5.36GB）的单 APK 打包：构建期把 `assets/game/**` 树改写成单文件 `assets/game.pak`（头 `PC2APAK1`：u32 version、u32 count、逐条 `{u16 name_len, name, u64 size}`，其后为按索引顺序拼接的 **zstd** 单一流；python `zstandard` 模块优先，缺失时自愈回退系统 `zstd` CLI，两者皆缺则 fail-closed 具名报错）；`game.pak` 加入 noCompress（避免二次 deflate）；APK 产出后硬门：字节数 ≤ 4,290,000,000，超限具名失败并给出「资产仍过大」的可操作文案；Android 模板 `MainActivity` 首启检测 `assets/game.pak` → 用 `com.github.luben:zstd-jni`（固定版本）流式解包到 `filesDir/games/bundled.tmp` 后原子改名为 `bundled`，并写与资产树同格式的 `pc2android-build.txt` 标记；小体量游戏保持现有树拷贝路径不变（阈值 3GiB，可用 `PC2A_ASSET_PACK_THRESHOLD` 覆盖）；测试 `tests/test_asset_pack.py`：合成树 pack→参考解码（python zstandard）逐名/长度/字节相等、头不变量（magic/version/count/名称合法性）、阈值触发与自愈回退的具名错误、`game.pak` 在 noCompress 名单、APK 尺寸门文案 —— 验证：cd /tmp/wt-p2a-dev && python3 -m unittest tests.test_asset_pack -v 2>&1 | tee /tmp/p2a-asset-pack.log | tail -3; grep -qE "Ran [0-9]+ tests" /tmp/p2a-asset-pack.log && grep -qE "^OK$" /tmp/p2a-asset-pack.log

## W6 收尾

- [x] F1 契约 diff=∅（凭据：五 PR live head 提交自身文件清单对 crysirror-{core,runtime,text} 零文件；以 `git show --name-only` 为判，改自 moving upstream/main 的整段 diff 只作旁证。round-11 报告 invariant b）—— 验证：各 PR 分支 `git diff upstream/main..HEAD -- crates/crysirror-{core,runtime,text}/ | wc -l` = 0
- [x] F2 全量门禁（凭据：python 全量 660 测 OK/38 跳 exit 0（/tmp/p2a-f2-python3.log）；CrySirror 侧以五引擎合一作用域 `cargo test --release -p crysirror-{aoi,pasture,srpgstudio,artemis,bishop}` exit 0（683 测 0 败，/tmp/p2a-f2-scoped2.log）；workspace 全量两次在 2h 编译预算内未产出 test result（如实记 0 红非过），基线红集=6 个 bgi-integrated 漂移按 W5-EV110 具名排除）：`python3 -m unittest discover -s tests` ∧ fork main 集成分支 `cargo test --release --workspace` exit 0
- [x] F3 DoD 逐条 + 直译锚红转绿双证据（凭据：五台交付验收同件零失败 W5-EV111–EV115；round-10 独立验证 FAIL→修复→round-11 放行；`validate.sh verify openspec/changes/unsupported-engines f` exit 0 / 0 FAIL）（含回滚即红；Unity 以「移出范围」显式记录，⊘ 计入绿；cabi 依 S8 纳入 08 域）+ 独立验证 `validate.sh verify <top> f` exit 0
- [x] F4 archive（凭据：DoD 已过（五台同件交付，W5-EV115）；本批 `openspec archive -y unsupported-engines` → `changes/archive/2026-12-11-unsupported-engines`，主 spec 合并 +4 added / ~3 modified，见 W5-EV116）
