# 渲染素材证据与六引擎回归记录（2026-12-15，2026-12-17 结转闭环更新）

本记录对应 OpenSpec 变更 `render-evidence-delivery-gate`。契约：交付验收的视觉面必须由官方 harness 产出帧证据
`delivery-frames-<engine>.tsv`（绑定 `artifact_sha`），并以引擎逻辑推导的期望素材做素材匹配；近黑帧、缺素材帧、
需变化步重复帧与无帧证据的自报 `runtime-evidence.tsv` 一律阻断。

## 1. 根因与修复范围

- 纸面通过：v2.8.2 srpgstudio pass 为手写 TSV（r4 截图 85–98% 近黑、标题仅文字、多步 MD5 重复；正式 harness
  `srpgstudio_steps()` 仍为 gap），门禁只查 6 列自报字段。
- SRPG 渲染：`graphics_picture` 占位 160×160 窗口框、`getSceneBackgroundImage` 回 null、UI GraphicsRecord selector
  解析为空；修复按零售实测映射（selector 0→data.dts bulk group 15+group；selector 1→runtime.rts PoolSet C
  slot=group；selector 2→null；场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2）。

## 2. 验证步骤（已执行结果）

- [x] Python 素材证据与门禁测试：`CRYSIRROR_SOURCE=/private/tmp/wt-audio SRPG_CENSUS_GAME="/Users/pengweiye/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" python3 -m unittest tests.test_render_evidence_gate tests.test_zero_open_gate tests.test_delivery_path.TestDeliveryPlanes -v` → `Ran 126 tests ... OK`（0 skipped）；SRPG 步骤表更新后 `TestDeliveryPlanes` 44 tests OK。
- [x] SRPG 引擎测试（cwd `/private/tmp/wt-audio`）：
      `SRPG_CENSUS_GAME="/Users/pengweiye/Downloads/新说魔法少女/L2217/L2217/新説魔法少女" cargo test --release -p crysirror-srpgstudio` → 12 个测试目标全部 ok（0 failed；title 25、picture 6、host_api 32 等）；零售 gated：title_background=风景 640x480、menu_cursor=手型光标 64x64、default_window=青ウインドウ改 128x64。
- [x] SRPG 实机（加固 harness，最终 APK SHA 绑定）：
      `CRYSIRROR_SOURCE=/private/tmp/wt-audio PC2A_L10N_HYMT3=1 PC2A_DEVICE_TEST=1 PC2A_KEEP_ARTIFACTS=1 PC2A_DELIVERY_DIR=/tmp/p2a-delivery-srpgstudio-final2 python3 -m unittest tests.test_delivery_path.TestDeliveryPath.test_srpgstudio_delivery_path -v` → `Ran 1 test ... OK`；`delivery_path=srpgstudio:14/14:none absent=control-cancel,save,load,quicksave,quickload,backlog,auto,skip,modal-overlay,return_title,choice,page,transition planes=control:6/6,translation:3/3,menu:4/4,play:1/1,audio:1/1`；artifact=installed=`895c25605560ba97b4ccbd65bb6623d0a0d19a20c4f074b4774b9b1117fd53cb`，source=`449492884b29d42719b1a8625de0cdb4e343bad4d98a9d5a81c5e6cbd5e2dc70`；素材 `title-background 风景 640x480 JPEG score=0.6563`，资源清单 `image=4024/audio=462/video=0/font=3` 全部 passed；APK 已复制到 `~/Downloads/新説魔法少女-CrySirror.apk`（旧 `d966a348…` 纸面通过包移入 `~/.pc2android/unqualified-staging-2026-12-15/`）。证据归档 `~/.pc2android/render-evidence-2026-12-15/srpgstudio/`（55MB：截图/steps/frames/resources/logcat/manifest）。
- [x] 其他引擎编码回归：各 crate `cargo test --release` + Python 门禁/host-side 测试（见 §3：47 个测试目标 0 failed；Python 门禁与 host-side 回归全绿）
- [x] 其他引擎设备回归（03.2 结转项，已于 2026-12-17 在 `t1-t3-engine-maturity-unification` 域 `01.2`+`01.3` 闭环）：Aoi/Pasture/Artemis/Bishop/WillPlus 五台及合并渲染版 SRPG Studio 全部在真机模拟器 `emulator-5554` 完成整轮重跑、`delivery-frames-<engine>.tsv` + `delivery-resources-<engine>.tsv`（`inventory_source=derived`）SHA 重绑、`~/Downloads` 六枚合格 APK 同步及旧 M2 漂移 APK 移入 staging（详见 §6）。

## 3. 其他引擎回归结果

- 全量 Python 回归（2026-12-15 基线）：`CRYSIRROR_SOURCE=/private/tmp/wt-audio SRPG_CENSUS_GAME=<retail> python3 -m unittest discover -s tests` → 823 tests；32 项失败全部来自并行未跟踪的 `tests.test_open_census_*`（依赖 m2 变更的 ledger 与本仓未落地文件，非本变更改动），本变更涉及的 render_evidence/zero_open_gate/delivery_path 测试全部通过。
- 门禁契约回归（Python）：`test_render_evidence_gate` + `test_zero_open_gate` + `TestDeliveryPlanes` 全绿；新门禁对旧归档手写 `runtime-evidence.tsv` 判 `missing-frame-evidence`/`missing-resource-evidence`，Downloads 中旧 M2 漂移包及无 `delivery-frames-*.tsv`/`inventory_source=unavailable` 包均阻断（`test_gate_downloads_staging_clean` + `test_carryover_five_engines_frame_and_resource_bound` + `test_downloads_apk_sha_matches_latest_evidence` + `test_downloads_gate_rejects_stale_m2_sha`）。
- 其他引擎步骤表现状（2026-12-17 纠偏，已全量清零过期 gap 统计）：六台引擎在 `tests/test_delivery_path.py` 中的 `gap` 计数已全部归零（`0 gap`）：`aoi` 28 活步 + 1 音频 = 29/29（6 absent：`quicksave,quickload,auto,skip,page,transition`）、`pasture` 35 活步 + 1 音频 = 36/36（5 absent：`quicksave,quickload,backlog,auto,transition`）、`artemis` 26 活步 + 1 音频 = 27/27（3 absent：`choice,page,transition`）、`bishop` 26 活步 + 1 音频 = 27/27（6 absent：`quicksave,quickload,auto,choice,transition,modal-overlay`）、`willplus` 16 活步 + 1 音频 = 17/17（0 absent）、`srpgstudio` 13 活步 + 1 音频 = 14/14（13 absent）。（旧文所记 `aoi` 2 gap、`artemis` 16 gap、`bishop` 13 gap 为 2026-12-15 前期未迁移口径，现已过时并清零。）
- 引擎 crate 测试回归：`cd /private/tmp/wt-audio && cargo test --release --no-fail-fast -p crysirror-aoi -p crysirror-pasture -p crysirror-artemis -p crysirror-bishop -p crysirror-willplus` → 全部测试目标 `0 failed`（Aoi movie/readme/sparrow/vm 等、Artemis vm 159 等、Bishop vm 89 等、Pasture 全套、WillPlus lib 11 + m1_zero_partial 30；Pasture audio/image 各有 1 个既有 ignored）。
- 结转闭环状态（2026-12-17 更新）：结转五台 + SRPG Studio 全部六台已完成设备端整轮重跑与 `delivery-frames-<engine>.tsv`/`delivery-resources-<engine>.tsv`（`inventory_source=derived`）重绑；旧 M2 2026-12-15 漂移 APK（6 枚）已移出 `~/Downloads` 归入 `~/.pc2android/unqualified-staging-2026-12-17/` 并登记 `staged-manifest.tsv`，6 枚与最新证据 `artifact_sha == installed_sha` 逐字节一致的合格 APK 已同步回 `~/Downloads`（见 §6）。


## 4. 资源清单完整性与替换异常契约（2026-12-15，未执行设备验证）

本节只记录契约与推导边界，不宣称任何设备结果；执行结果回填 §2/§3 对应项。

- 推导（`render_evidence.derive_expected_resources(engine, game_dir)`）：
  - SRPG Studio：`runtime.rts` PoolSet A（16 slots）/ C（15 slots）图片与 PoolSet B slot 1
    音频逐记录列出；`data.dts` 35 项组表逐记录解析，图片组 0/1/2/3/4/8/9/10/12/13/14/15..29，
    音频组 30（BGM）/31（SE），字库组 32（3 条名称）；计数由数据解析得出。零售 L2217 实测
    解析出 image=4024、audio=462、video=0、font=3（text=0）；关键资源 `title-background`
    = `runtime.rts:A:11:0`「风景」（640x480 基线 JPEG）、`title-menu-cursor` =
    `runtime.rts:C:10:0`「手型光标」、`message-window` = `data.dts:15:0`「青ウインドウ改」。
    `data.dts` 第 35 项表项不是 offset-indexed group，而是尾随 name-indexed store run
    （2 stores：255 脚本 + 19 PNG，`data.dts:entry34-store-run` 具名边界，19 张 PNG 计入 image 清单、255 脚本按引擎逻辑排除）
    offset 组资源计数；标题菜单 JS 键 `commandselect`/`operationblock` 与 sound 表记录的
    映射未推导，`unassigned_roles.audio` 具名 `unassigned`。
  - 其他五台结转引擎（2026-12-17 `01.2` 已落地真实容器解析）：`aoi`、`pasture`、`artemis`、`bishop`、`willplus` 均已实现真实零售容器解析（`expected_assets` 与 `derive_expected_resources` 均返回 `inventory_source=derived`，`verify_resource_manifest(..., game_dir=game)` 与门禁对上述六台均强制拒收 `unavailable`）。未纳入真实推导的其他引擎若无 `PC2A_EXPECTED_ASSETS` 清单仍返回 `inventory=unavailable`。
- 判定（`verify_resource_set` / `verify_resource_manifest`）：
  - 集合精确相等（不能多不能少）：`resource-missing:<kind>:<name>`、
    `resource-unexpected:<kind>:<name>`、`resource-inventory-mismatch:<engine>:<kind>:...`。
  - 替换登记：仅允许 expected 项 `allowed_substitutions` 声明的 `format`（JPEG→PNG、音频
    转码、视频转码）与 `asset`（字体回退/素材替换，字库默认仅 `asset`）；未登记/不允许/
    `from` 不符 → `resource-substitution-unregistered:<kind>:<name>[:why]`。
  - 替换异常：解码失败、黑帧/画面不匹配、静音或音频 Open、`missing_glyphs>0`、视频不可
    解码 → `resource-substitution-anomaly:<kind>:<name>:<why>`；非替换观测失败 →
    `resource-verdict-failed:<kind>:<name>:<why>`。
- 证据文件 `<evidence>/delivery-resources-<engine>.tsv`：
  - 头部 `# engine=`、`# artifact_sha=<apk sha256>`、`# inventory_source=derived|manifest|unavailable`；
  - 列 `engine state kind name expected observed substitution verdict detail`；
  - `state=category`：image/audio/video/font 每类一行，verdict 全 passed，counts 与派生
    清单及资源行数一致（unavailable 时 expected=`-`，observed 为观测行数）；
  - `state=resource`：每条资源一行，name 唯一，substitution 为 `none` 或
    `format:<from>-><to>` / `asset:<from>-><to>`，detail 记 source 与检查结果；
  - `write_resources_manifest` 原子写（临时文件 + rename）、失败行保留；
  - gate：`verify_resource_manifest` / `evaluate_resource_evidence_bound`（生产入口
    `pc2android.evaluate_resource_evidence_bound`）与 `evaluate_frame_evidence_bound` /
    `evaluate_engine_delivery_bound` / `_is_qualified_downloads_apk` 同源；缺失
    （`missing-resource-evidence`）、未绑定（`resource-sha-mismatch`）、清单不一致、替换
    未登记/异常均 blocker。


## 5. 合并 origin/main 后回归（2026-12-15）

- Merge commit：`ef2795df`（`origin/srpg-render-evidence`，源 `/private/tmp/wt-srpg-evidence`）；相对 `origin/main` 仅 SRPG Studio 渲染修复 14 文件，无冲突。
- 合并树 SRPG crate 测试：`SRPG_CENSUS_GAME=<retail> cargo test --release -p crysirror-srpgstudio` → 175 passed，0 failed；`cargo check --release -p crysirror-mobile -p crysirror-launch` 通过；其他五引擎 `cargo test --release --no-fail-fast` 47 个测试目标 0 failed。
- 合并树 SRPG 交付验收（加固 harness）：`Ran 1 test ... OK`，`delivery_path=srpgstudio:14/14:none`（control:6/6, translation:3/3, menu:4/4, play:1/1, audio:1/1；absent 13 项）；artifact=installed=`b36b571928d58bdbf177c63786c5a81e94f3fd049466548bf78d1453dd16e721`，source=`8276f9fb756d9eae031104341e44d95eaa11f077984e0edef3eb303405bf49ca`；title-background 素材匹配 0.6563，资源清单 image=4024/audio=462/video=0/font=3 全 passed。证据：`~/.pc2android/render-evidence-2026-12-15/srpgstudio-merged/` 与 `acceptance/srpgstudio-merged/`；新 APK 当时替换到 `~/Downloads/新説魔法少女-CrySirror.apk`（旧 `895c2560…` 移入 `~/.pc2android/unqualified-staging-2026-12-15/`）。
- 共享场景 crate 既有失败（已于 `01.1` 修复）：`cargo test --release -p crysirror-scene` 的 `crop_remaps_atlas_uvs_before_rotation_and_preserves_children_and_content_size` 已在 `t1-t3-engine-maturity-unification` 叶 `01.1` 中于 `~/.pc2android/crysirror/crates/crysirror-scene/tests/source_crop.rs` 修复（补齐子节点 `child.rect[1]=0.` 与四顶点断言），不再为悬留失败。

## 6. 2026-12-17 结转五台 + SRPG 真机闭环与 Downloads SHA 对齐（`01.3`）

在在线 ARM64 模拟器 `emulator-5554`（`Android_SDK_built_for_arm64`）上串行完成结转五台（`aoi`/`pasture`/`artemis`/`bishop`/`willplus`，源树 `~/.pc2android/crysirror` HEAD `6dabab0e` + `01.1` `source_crop.rs` 修复）及合并渲染版 `srpgstudio`（源树 `/private/tmp/wt-srpg-evidence` HEAD `ef2795df`）全量真机闭环。

> 核查注记：
> 1. 核对 2026-12-17 前的 `~/Downloads/*-CrySirror.apk` 发现 6 枚均为 2026-12-15 旧 M2 构建（含 `新説魔法少女-CrySirror.apk` 为 `b467095251a66c4410dca156278b5cfb14469df22515b39653fb559ce0488a41`，本机已无 `b36b5719…` 留存）。全部 6 枚漂移旧包已移入 `/Users/pengweiye/.pc2android/unqualified-staging-2026-12-17/` 并登记 `staged-manifest.tsv`。
> 2. 以 `~/.pc2android/crysirror`（HEAD `6dabab0e`）直跑 SRPG 探针复现标题近黑（`title-background` `score=0.0091`，探针证据留存于 `/Users/pengweiye/.pc2android/render-evidence-2026-12-17/srpgstudio-6dabab0e-probe/`），确认 `6dabab0e` 尚未合入 `srpg-render-evidence` 渲染修复；改以合并渲染树 `/private/tmp/wt-srpg-evidence`（HEAD `ef2795df`）干净重编（无旧 target 缓存混用）后在真机跑通 14/14，产物同步至 `~/Downloads/新説魔法少女-CrySirror.apk`。
> 3. 本轮白名单兼容改进：`tests/test_delivery_path.py` 修正 WillPlus 默认路径解析兼容 `~/Downloads/九人-jp` 与 `~/Downloads/九人`，补齐静态改写包（rewrite）设备字体字形审计（消除 WillPlus 零日志误判缺字）及 play 面非 `play-*` 步骤 ID 帧行记录；`tests/test_zero_open_gate.py` 新增冻结三锚（`test_carryover_five_engines_frame_and_resource_bound`、`test_downloads_apk_sha_matches_latest_evidence`、`test_downloads_gate_rejects_stale_m2_sha`）并接通 `test_gate_downloads_staging_clean`。

### 6.1 六台实机闭环汇总表

| 引擎 | 交付步数（0 gap） | `title-background` 分数 | 派生资源清单（`inventory_source=derived`） | `source_sha` | `artifact_sha == installed_sha` | Downloads APK |
| --- | --- | --- | --- | --- | --- | --- |
| `aoi` | 29/29（control 7/7, menu 17/17, translation 3/3, play 1/1, audio 1/1；6 absent） | `0.6891` | image=2071, audio=8024, video=4, font=0（全 passed） | `945b5d2812911fa2ccd868b2fdaab378116a7958e1c6edba73a3af061d49f740` | `d494c02f26b2121f17316363c41682c4ab24326e2372d94d67668def1a519832` | `Dragon-CrySirror.apk` |
| `pasture` | 36/36（control 7/7, menu 24/24, translation 3/3, play 1/1, audio 1/1；5 absent） | `0.8073` | image=7727, audio=674, video=0, font=0（全 passed） | `945b5d2812911fa2ccd868b2fdaab378116a7958e1c6edba73a3af061d49f740` | `4c64a6b3f17e0950993f95aae01961707475c9c0a95a544bd6880fafd25a45b4` | `被隔离的人们-CrySirror.apk` |
| `artemis` | 27/27（control 7/7, menu 16/16, translation 3/3, play 1/1, audio 1/1；3 absent） | `0.8808` | image=1858, audio=10232, video=159, font=1（全 passed） | `945b5d2812911fa2ccd868b2fdaab378116a7958e1c6edba73a3af061d49f740` | `038ae27f0affe0295431864c8beb057308be9c7fb9504b6ae08daf714954da39` | `七人の孕女-CrySirror.apk` |
| `bishop` | 27/27（control 7/7, menu 15/15, translation 3/3, play 1/1, audio 1/1；6 absent） | `0.9612` | image=5320, audio=13714, video=2, font=1（全 passed） | `945b5d2812911fa2ccd868b2fdaab378116a7958e1c6edba73a3af061d49f740` | `a8febe410ac08f7a1ce4b2f78dc60c05601d076bd4174f59f005736c7fd717c4` | `黒の教室-CrySirror.apk` |
| `willplus` | 17/17（control 7/7, menu 5/5, translation 3/3, play 1/1, audio 1/1；0 absent） | `0.5040` | image=1824, audio=8154, video=223, font=0（全 passed） | `945b5d2812911fa2ccd868b2fdaab378116a7958e1c6edba73a3af061d49f740` | `e20064c935ac6342f59683ce01b3a133741c65c233c6f1e0af1d36c9f89ea253` | `九人-CrySirror.apk` |
| `srpgstudio` | 14/14（control 6/6, menu 4/4, translation 3/3, play 1/1, audio 1/1；13 absent） | `0.6563` | image=4024, audio=462, video=0, font=3（全 passed） | `ef81daeed9f8220f50c135f724657ecbcf91f4c517def55999bac492cc15f1a6` | `c4bf502717f847fbf597c8aea95bb0b2d6f084dea75f56c39737bb88529220a2` | `新説魔法少女-CrySirror.apk` |

### 6.2 归档路径与旧包移出记录

- 仓内验收汇总证据：`/Users/pengweiye/Documents/codes/game-pc2and/openspec/changes/t1-t3-engine-maturity-unification/acceptance/carryover-delivery/`（含 `runtime-evidence.tsv` 及六台 `delivery-frames-<engine>.tsv`、`delivery-resources-<engine>.tsv`、`delivery-steps-<engine>.tsv`）。
- 本机完整真机截图/日志/清单归档：`/Users/pengweiye/.pc2android/render-evidence-2026-12-17/<engine>/`（`aoi`/`pasture`/`artemis`/`bishop`/`willplus`/`srpgstudio`，均不含大体积 APK 副本）。
- 旧 M2 漂移 APK 移出目录：`/Users/pengweiye/.pc2android/unqualified-staging-2026-12-17/`（`staged-manifest.tsv` 登记 6 枚 2026-12-15 旧包：`Dragon` `9ab25855…`、`被隔离的人们` `f0745f9a…`、`七人の孕女` `02d2b560…`、`黒の教室` `edb9da75…`、`九人` `f9627a70…`、`新説魔法少女` `b4670952…`）。非本单范围的 `~/Downloads/膣内の異物-CrySirror.apk` 未改动（该旧包于 2026-12-18 域 `02.3` 移入 staging，见 §7）。

## 7. 2026-12-18 QLIE 与 KiriKiri 真机闭环、派生资源与 8 台统一门禁（`02.3`）

在在线 ARM64 模拟器 `emulator-5554` 上以 `CRYSIRROR_SOURCE=/Users/pengweiye/.pc2android/crysirror` 串行完成 `qlie`（上老王论坛当老王-催眠游戏）与 `krkr`（膣内の異物）真机五平面交付闭环；两者均由构建期 hymt3 全表译文回写（QLIE 105 script files 进 `GameData/data8.pack`；KiriKiri 32 KAG scripts 进 1 XP3 归档），设备系统字体 `NotoSansCJK-Regular.ttc` cmap 核验 `missing_glyphs=0`，运行时无覆盖表、logcat 无 `P2ATranslation` 行。

### 7.1 两台实机闭环汇总表

| 引擎 | 交付步数（0 gap） | `title-background` 分数 | 派生资源清单（`inventory_source=derived`） | `source_sha` | `artifact_sha == installed_sha` | Downloads APK |
| --- | --- | --- | --- | --- | --- | --- |
| `qlie` | 13/13（control 7/7, menu 7/7, translation 3/3, play 1/1, audio 1/1） | `0.9238` | image=1924, audio=7550, video=3, font=1（全 passed） | `ed49b6b7360eb5c5c6ac0ffc948b96e02a50967cc9bba36a2fef38f455c16c2d` | `a0f6c2b5ebad0afafc20425cc222073e25fb3a9c581c98f760bd8c43dfe73af6` | `上老王论坛当老王-催眠游戏-CrySirror.apk` |
| `krkr` | 19/19（control 7/7, menu 13/13, translation 3/3, play 1/1, audio 1/1） | `0.9494` | image=369, audio=1527, video=18, font=0（全 passed） | `ed49b6b7360eb5c5c6ac0ffc948b96e02a50967cc9bba36a2fef38f455c16c2d` | `87a18a01f49e5e6babbd9a0d1effda363ad0af30aecbe980d29aab26645060f1` | `膣内の異物-CrySirror.apk` |

- QLIE 标题素材：`render_evidence.qlie_expected_assets` 只取 `Script\Title\Back.b` 的 Back JPEG 层；`tests/test_delivery_path.py` 新增 `_qlie_title_alternate`，按 ABMP `abdata13` 动画元数据与 `abimage10` 成员（Back/Chara/Black/Logo/Copyright）在 160×90 RGB 合成引擎实际标题帧，作为同一 `title-background` 期望的 alternate（匹配阈值 0.45 不变），真机标题帧得分 `0.9238`。
- KiriKiri 标题素材：`image/title_bg.png`（800×600 PNG），真机标题帧得分 `0.9494`。
- 译文回写证据：QLIE `build.log` `wrote 105 localized script files into GameData/data8.pack (2961119 bytes)`（table 40759 行）；KiriKiri `wrote 32 localized KAG scripts into 1 XP3 archive(s)`（table 12415 行）；两轮设备字形审计 `missing_glyphs=0`。
- 输入面注记：QLIE 按钮 widget 需要指针 DOWN 跨越引擎帧，交付步骤使用 `('press', x, y, 300)`（`input swipe x y x y 300` 同点按住）避免快 `tap` 仅落 hover；KiriKiri 点击区域图用 `input tap` 稳定命中。探索阶段实测 QLIE `sys r` 重置落宿主 `Stopped`，KiriKiri 点读档槽触发 `KAGParser.restore is not supported ... requires native active call/macro save mapping` 具名停点；交付路径因此以 QLIE 设置屏+嵌套重置确认模态/退出确认模态、KiriKiri 设置屏切换+退出确认模态+存档屏写槽/确认层/返回+读档屏开关（不点槽）覆盖菜单与模态浮层闭环面，不把未支持的恢复动作混入 passed 步。

### 7.2 归档路径与 Downloads / staging 对齐

- 仓内验收汇总证据：`/Users/pengweiye/Documents/codes/game-pc2and/openspec/changes/t1-t3-engine-maturity-unification/acceptance/carryover-delivery/`（`runtime-evidence.tsv` 8 行 + `delivery-{frames,resources,steps}-{qlie,krkr}.tsv`）。
- 本机完整真机截图/日志/清单归档：`/Users/pengweiye/.pc2android/render-evidence-2026-12-17/{qlie,krkr}/`（不含 APK 与 source tar）。
- `~/Downloads` 现含 8 枚 CrySirror APK 与最新证据 `artifact_sha` 逐字节一致；旧 Dec 15 `膣内の異物-CrySirror.apk`（`e335cbef…`，940497598 bytes）已移入 `/Users/pengweiye/.pc2android/unqualified-staging-2026-12-17/` 并登记 `staged-manifest.tsv`（第 7 行，`krkr`）。
- 统一门禁：`APK_ENGINE_MAP` 8 台、`DERIVED_DELIVERY_ENGINES` 含 `qlie`/`krkr`，`test_delivery_qlie_and_krkr_registered_and_gate_bound` 与负锚 `test_delivery_qlie_krkr_rejects_missing_frame_manifest` 绑定 `pc2android.evaluate_render_evidence_bound` / `evaluate_resource_evidence_bound`。

## 8. T1–T3 成熟度拉齐与全量真机总验闭环（2026-12-18，t1-t3-engine-maturity-unification）

本节汇总 OpenSpec 变更 `t1-t3-engine-maturity-unification`（M1–M6）的全量真机核验、本机 WebView 样本（RMMZ / Electron）实机闭环、11 台 CrySirror 引擎零未裁定清册与 T3 / RGSS1–3 / Godot 3–4–C# 统一门禁证据。

### 8.1 既有 8 枚 CrySirror 交付 APK 零漂移复核表（`~/Downloads` vs `acceptance/carryover-delivery/runtime-evidence.tsv`）

2026-12-18 只读复算 `~/Downloads/*-CrySirror.apk` 全量 8 枚交付 APK 的 SHA-256，与仓内 `openspec/changes/t1-t3-engine-maturity-unification/acceptance/carryover-delivery/runtime-evidence.tsv` 及 `/Users/pengweiye/.pc2android/render-evidence-2026-12-17/` 归档 100% 逐字节零漂移：

| 引擎 | `~/Downloads` 合格交付 APK | `artifact_sha == installed_sha` | 标题匹配分 | 推导资源计数（image/audio/video/font） | 判定 |
| --- | --- | --- | --- | --- | --- |
| `aoi` | `Dragon-CrySirror.apk` | `d494c02f26b2121f17316363c41682c4ab24326e2372d94d67668def1a519832` | `0.6891` | `2071 / 8024 / 4 / 0` | `pass`（29/29） |
| `pasture` | `被隔离的人们-CrySirror.apk` | `4c64a6b3f17e0950993f95aae01961707475c9c0a95a544bd6880fafd25a45b4` | `0.8073` | `7727 / 674 / 0 / 0` | `pass`（36/36） |
| `artemis` | `七人の孕女-CrySirror.apk` | `038ae27f0affe0295431864c8beb057308be9c7fb9504b6ae08daf714954da39` | `0.8808` | `1858 / 10232 / 159 / 1` | `pass`（27/27） |
| `bishop` | `黒の教室-CrySirror.apk` | `a8febe410ac08f7a1ce4b2f78dc60c05601d076bd4174f59f005736c7fd717c4` | `0.9612` | `5320 / 13714 / 2 / 1` | `pass`（27/27） |
| `willplus` | `九人-CrySirror.apk` | `e20064c935ac6342f59683ce01b3a133741c65c233c6f1e0af1d36c9f89ea253` | `0.5040` | `1824 / 8154 / 223 / 0` | `pass`（17/17） |
| `srpgstudio` | `新説魔法少女-CrySirror.apk` | `c4bf502717f847fbf597c8aea95bb0b2d6f084dea75f56c39737bb88529220a2` | `0.6563` | `4024 / 462 / 0 / 3` | `pass`（14/14） |
| `qlie` | `上老王论坛当老王-催眠游戏-CrySirror.apk` | `a0f6c2b5ebad0afafc20425cc222073e25fb3a9c581c98f760bd8c43dfe73af6` | `0.9238` | `1924 / 7550 / 3 / 1` | `pass`（13/13） |
| `krkr` | `膣内の異物-CrySirror.apk` | `87a18a01f49e5e6babbd9a0d1effda363ad0af30aecbe980d29aab26645060f1` | `0.9494` | `369 / 1527 / 18 / 0` | `pass`（19/19） |

### 8.2 本机 WebView 实样真机验收（RMMZ 影堕 & Electron 苦甜终末，2026-12-18）

两份样本均保持原始游戏目录（`/Users/pengweiye/Downloads/影堕`、`/Users/pengweiye/Downloads/苦甜终末`）全程只读零改写，在在线 Android 36 模拟器 `emulator-5554`（`CrySirror_API36 -gpu host`，Chromium WebView `133.0.6943.137`）上安装最终 APK 并以 `pm path` + `sha256sum` 实测 `installed_sha == artifact_sha`，全部使用真实设备截屏（`allow_synthetic_frames=False`）经 `webview_delivery_evidence` 生成仓外证据：

| 引擎 | 样本与包名 | `artifact_sha == installed_sha` | 实测标题匹配分 | 推导资源计数（image/audio/video/font） | 音频实测 | 门禁结果与产物去向 |
| --- | --- | --- | --- | --- | --- | --- |
| `rmmz` | `影堕`（`com.pc2android.g03b7202cf6`，1,341,247,845 B） | `a7fb564b0589148a05ae675ed12be9197698a5b4eb9c686ae41379af69a04e87` | `0.8297`（`img/titles1/title1.png_`） | `2045 / 726 / 0 / 3` | `non-silent`（`-45.9..-54.0 dB`） | **`pass`**（五重门禁全返 `[]`）；已原子同步至 `~/Downloads/影堕-WebView.apk` |
| `electron` | `苦甜终末`（`com.pc2android.g29b36f220f`，947,268,891 B） | `e11c780b069beb2d50235f7c93987ddf36eb88790a2f1b1ab794cb8689b47f8e` | `0.7737`（`Data/resources/base.asar!Assets/Title_base.png`，WebP 解码） | `630 / 146 / 360 / 1` | `non-silent`（`-45.0..-50.0 dB`） | **`pass`**（五重门禁全返 `[]`）；已原子同步至 `~/Downloads/苦甜终末-WebView.apk` |

- **RMMZ `影堕` 实测注记**：
  - 证据目录：`/Users/pengweiye/.pc2android/render-evidence-2026-12-18/rmmz/`（`delivery-frames-rmmz.tsv`、`delivery-resources-rmmz.tsv`、`runtime-evidence.tsv` 及 4 帧实拍图 `rmmz-title.png`、`rmmz-menu-open.png`、`rmmz-menu-closed.png`、`rmmz-play-after.png`）。
  - `emulator-5554` 虚拟驱动 `Android Emulator OpenGL ES Translator` 在默认 WebView 133 上触发 `ContextResult::kFatalFailure: WebGL1 blocklisted`；验收期间使用 Android WebView 官方调试开关 `/data/local/tmp/webview-command-line`（`_ --ignore-gpu-blocklist`）启用宿主 GPU WebGL 后首帧即渲染标题并命中 `title-background=0.8297`，依次完成打开 `SYSTEM` 设置浮层 → 虚拟 `ESC` 键闭环回标题 → 点 `はじまり` 进入首场景演出，实测后已清理还原 `/data/local/tmp/webview-command-line`。
  - 自动修复记录：`remapped MessageSkip auto key A->M to avoid MZ3D movement conflict`。
  - 五重门禁校验全返 `[]`：`render_evidence.verify_frames_manifest`、`render_evidence.verify_resource_manifest`、`pc2android.evaluate_render_evidence_bound`、`pc2android.evaluate_resource_evidence_bound`、`webview_delivery_gate`。
- **Electron `苦甜终末` 实测注记**：
  - 证据目录：`/Users/pengweiye/.pc2android/render-evidence-2026-12-18/electron/`（`delivery-frames-electron.tsv`、`delivery-resources-electron.tsv`、`runtime-evidence.tsv` 及实拍图 `electron-title.png`、`electron-menu-open.png`、`electron-options-zh.png`、`electron-title-zh.png`、`electron-play-after.png`）。
  - 在 `emulator-5554` 默认环境五平面实机运行流畅（R18 免责提示 → 标题画 → 打开「設定 OPTIONS」模态浮层切简体中文 → 点「× 閉じる」关闭回标题 → 点开始游戏穿越序幕进入王都周边地图；`dumpsys media.audio_flinger` 实测持续 `-45.0..-50.0 dB` 非静音 BGM）。
  - WebP 解码闭环与门禁通过：`Data/resources/base.asar!Assets/Title_base.png` 扩展名为 `.png` 而实际载荷为 WebP（`RIFF....WEBPVP8 `）；`render_evidence.py` 补齐 WebP 图像载荷解码（兼容 `.webp` 与伪 `.png` 扩展名的 `RIFF....WEBP`）及图标路径排除后，精确推导出 `Data/resources/base.asar!Assets/Title_base.png`（`kind='webp'`，`1448x1086`），与真机实拍帧 `electron-title.png` 匹配得分 **`0.7737 >= 0.45`**；推导资源 `image=630, audio=146, video=360, font=1` 全 `passed`，`installed_sha == artifact_sha == e11c780b069beb2d50235f7c93987ddf36eb88790a2f1b1ab794cb8689b47f8e`，五重门禁校验（`render_evidence.verify_frames_manifest`、`render_evidence.verify_resource_manifest`、`pc2android.evaluate_render_evidence_bound`、`pc2android.evaluate_resource_evidence_bound`、`webview_delivery_gate`）全返 `[]`，`runtime-evidence.tsv` 判定 **`pass`**。最终 APK 已原子同步至 `~/Downloads/苦甜终末-WebView.apk`（逐字节 SHA-256 100% 一致）；至此 10/10 真机样本（8 枚 CrySirror + `影堕-WebView.apk` + `苦甜终末-WebView.apk`）全部通过统一门禁并零漂移入 `~/Downloads`，原游戏目录零改写。

### 8.3 11 台零未裁定清册、T3 / RGSS1–3 / Godot 闭环与首日症状锚总验

- **11 台 CrySirror 引擎 `open_census` 零未裁定**：`pc2android.CRYSIRROR_CENSUS_ENGINES` 与 `open_census.MANAGED_ENGINES` 均纳管全部 11 台引擎；2026-12-18 对 `~/.pc2android/crysirror` 全量扫描均返 `unadjudicated=0, errors=[]`：
  `aoi`（50 行）、`pasture`（13 行）、`srpgstudio`（73 行）、`artemis`（75 行）、`bishop`（697 行）、`willplus`（0 行全 Handled）、`qlie`（27 行）、`krkr`（129 行）、`reallive`（48 行）、`malie`（39 行）、`siglus`（81 行），总计 1,232 条终态裁定、0 未裁定。
- **T3（RealLive / Malie / Siglus）**：接入标准 `extract_units`、`hymt3`/Studio、原生运行时覆盖包挂载（RealLive 散装 `SEENnnnn.TXT`、Malie `*-loc.pack`、Siglus `Scene-loc.pck`）与 `render_evidence` 统一 TSV 推导（零 mock 合成夹具闭环 `tests/test_t3_l10n_unification.py`、`tests/test_open_census_t3.py`）。
- **RGSS1 / RGSS2 / RGSS3**：`rgss3_archive.py` 支持 RGSSAD v1/v2/v3 及散装 `Data/`；`studio_options` 全版本暴露 `cheat` 与翻译；`pipeline_state` 接入断点续跑；`tools/rgss3_runtime_evidence.py` 输出兼容统一门禁的 `delivery-frames-rgss*.tsv` / `delivery-resources-rgss*.tsv` / `runtime-evidence.tsv`（`tests/test_rgss3_pack.py`、`tests/test_rgss3_localization.py`、`tests/test_rgss3_device.py`）。
- **Godot 3 / 4 / C#**：`godot_backend.py` 扩展支持 Godot 4（本机已验证 Godot `4.7.2` 导出环境）、Godot 3（GLES2/GLES3、`.import/`、`--no-window`）与 Godot 3/4 C#（Mono/.NET 工具链前置具名检查）、通用触屏 Autoload 模板；`godot_localization.py` 实现 `.po`/`.csv`/`.tscn`/`.tres`/`.gd`/`.cs` 抽取回写与 `TranslationServer` 注册及中文字体回退并接入 `render_evidence` 统一 TSV 门禁（零 mock 闭环 `tests/test_godot_multi_version.py`、`tests/test_godot_l10n_and_gate.py`）。
- **首日直译症状锚全绿**：`tests/test_engine_maturity_unification.py` 四个冻结症状锚与 `tests/test_engine_tiers.py::test_l1_passthrough_not_labeled_tier1` 零 mock 全绿。

