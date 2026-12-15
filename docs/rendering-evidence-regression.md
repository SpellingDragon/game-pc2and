# 渲染素材证据与六引擎回归记录（2026-12-15）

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
- [ ] 其他引擎编码回归：各 crate `cargo test --release` + Python 门禁/host-side 测试（运行中/结果待回填）
- [ ] 其他引擎设备回归：按加固 harness 对最终 APK 重跑并绑定 `delivery-frames-<engine>.tsv`（记录实际跑法与结果）

## 3. 其他引擎回归结果

- 全量 Python 回归：`CRYSIRROR_SOURCE=/private/tmp/wt-audio SRPG_CENSUS_GAME=<retail> python3 -m unittest discover -s tests` → 823 tests；32 项失败全部来自并行未跟踪的 `tests.test_open_census_*`（依赖 m2 变更的 ledger 与本仓未落地文件，非本变更改动），本变更涉及的 render_evidence/zero_open_gate/delivery_path 测试全部通过。
- 门禁契约回归（Python）：`test_render_evidence_gate` + `test_zero_open_gate` + `TestDeliveryPlanes` 全绿（见 §2 第一条）；新门禁对旧归档手写 `runtime-evidence.tsv` 判 `missing-frame-evidence`/`missing-resource-evidence`，Downloads 中无 `delivery-frames-*.tsv` 的旧包均判未通过素材级验收（`test_gate_downloads_staging_clean`）。
- 其他引擎步骤表现状：`aoi` 仍有 2 个 gap（page/transition）、`artemis` 16 个 gap、`bishop` 13 个 gap（旧黑屏/无光标时代缺口，尚未迁移为真实渲染断言或 absent）；`pasture`/`willplus` 无 gap，但其现有 Downloads APK 无帧/资源证据清单，需按新门禁整轮重跑后才能重新进入交付目录。
- 引擎 crate 测试回归：`cd /private/tmp/wt-audio && cargo test --release --no-fail-fast -p crysirror-aoi -p crysirror-pasture -p crysirror-artemis -p crysirror-bishop -p crysirror-willplus` → 全部测试目标 `0 failed`（Aoi movie/readme/sparrow/vm 等、Artemis vm 159 等、Bishop vm 89 等、Pasture 全套、WillPlus lib 11 + m1_zero_partial 30；Pasture audio/image 各有 1 个既有 ignored）。
- 未完成项：其他五台引擎的设备端整轮重跑与 `delivery-frames-<engine>.tsv`/`delivery-resources-<engine>.tsv` 重绑尚未执行；在完成前它们不满足新契约的交付证据要求（旧包仍留于 `~/Downloads` 供用户处置，未移动）。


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
  - 其他引擎：`PC2A_EXPECTED_ASSETS` manifest 支持 `resources: [{kind,name,format,
    substitutions}]`；无清单返回 `inventory=unavailable`（`no-derived-resources:<engine>`），
    harness 只写 image/audio/font 基础观测行，不臆造资源名。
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


## 4. 合并 origin/main 后回归（2026-12-15）

- Merge commit：`ef2795df`（`origin/srpg-render-evidence`，源 `/private/tmp/wt-srpg-evidence`）；相对 `origin/main` 仅 SRPG Studio 渲染修复 14 文件，无冲突。
- 合并树 SRPG crate 测试：`SRPG_CENSUS_GAME=<retail> cargo test --release -p crysirror-srpgstudio` → 175 passed，0 failed；`cargo check --release -p crysirror-mobile -p crysirror-launch` 通过；其他五引擎 `cargo test --release --no-fail-fast` 47 个测试目标 0 failed。
- 合并树 SRPG 交付验收（加固 harness）：`Ran 1 test ... OK`，`delivery_path=srpgstudio:14/14:none`（control:6/6, translation:3/3, menu:4/4, play:1/1, audio:1/1；absent 13 项）；artifact=installed=`b36b571928d58bdbf177c63786c5a81e94f3fd049466548bf78d1453dd16e721`，source=`8276f9fb756d9eae031104341e44d95eaa11f077984e0edef3eb303405bf49ca`；title-background 素材匹配 0.6563，资源清单 image=4024/audio=462/video=0/font=3 全 passed。证据：`~/.pc2android/render-evidence-2026-12-15/srpgstudio-merged/` 与 `acceptance/srpgstudio-merged/`；新 APK 已替换到 `~/Downloads/新説魔法少女-CrySirror.apk`（旧 `895c2560…` 移入 `~/.pc2android/unqualified-staging-2026-12-15/`）。
- 共享场景 crate 既有失败：`cargo test --release -p crysirror-scene` 的 `crop_remaps_atlas_uvs_before_rotation_and_preserves_children_and_content_size` 在 `origin/main` 已存在（该测试文件被标记为 `15d4f628 unity support` 引入；本次 merge 未改 `crysirror-scene` 源码，仅记为既有问题，待单独修复）。
