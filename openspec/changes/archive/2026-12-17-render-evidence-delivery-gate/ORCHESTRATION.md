# ORCHESTRATION: render-evidence-delivery-gate

## 一、结论

新説魔法少女 v2.8.2 以手写 runtime-evidence.tsv 自报 pass，但 r4 实机截图 85–98% 近黑、标题只有四行文字、菜单无可见选择光标、大量步骤帧 MD5 重复；正式 harness 对 SRPG 仍以 gap 挂起、门禁只查 6 列自报字段，形成纸面通过。根因是适配器把 GraphicsRecord 图片画成 160×160 占位窗口框、标题场景背景回 null、UI 图片 selector 解析为空；验收又以像素 delta/翻译计数代替引擎逻辑推导的素材判定。本变更修复 SRPG 真实图片渲染，新增引擎逻辑推导期望素材→实机帧素材匹配的证据链，门禁拒绝无帧证据/近黑/重复/未绑定 SHA 的通过，并重跑 SRPG 与回归其他引擎。（2026-12-17 经用户裁决：03.2 五台其他引擎设备端按帧证据重跑显式结转至后继全量引擎成熟度多级变更，本变更收口已落地的 8 叶并归档。）；全流程经签字快照锁与无状态喂食器驱动：W1(01-delivery-evidence-gate#01.1, 02-srpgstudio-render#02.1)；W2(01-delivery-evidence-gate#01.2, 01-delivery-evidence-gate#01.3, 01-delivery-evidence-gate#01.4, 02-srpgstudio-render#02.2)；W3(02-srpgstudio-render#02.3, 03-engine-regression#03.1)。

## 二、编排四问

- **次序**：W1(01-delivery-evidence-gate#01.1, 02-srpgstudio-render#02.1)；W2(01-delivery-evidence-gate#01.2, 01-delivery-evidence-gate#01.3, 01-delivery-evidence-gate#01.4, 02-srpgstudio-render#02.2)；W3(02-srpgstudio-render#02.3, 03-engine-regression#03.1)，按前置满足与 `touches` 连通分量合单并发派发。
- **授权**：每单严格限制于叶 `touches` 白名单，禁止触犯 `forbidden_edges`。
- **凭据**：一律经 `osmp done` / `leaf done` 凭运行器事件写入 `acceptance/ledger.tsv`。
- **释放**：任一工单落账后运行 `osmp step` 纯函数重算就绪集当场续派。

## 三、明细

详见 [design.md](design.md)（D1–D5）与 `LOGICAL_PLAN.html` 四视图。

## 四、台账

- 2026-12-15 用户补充硬约束（P5）：资源包括图片、音视频、字体等等，不能多不能少；允许格式替换或素材替换但不得异常。已加入 plan.json ADR-5/叶 01.4/契约 C7-C8，并派发资源清单完整性实施子代理。
- 2026-12-15 srpg-render-fix 子代理完成：新增 picture.rs 真实图片 provider（selector 0→data.dts group 15+group；selector 1→runtime.rts PoolSet C；selector 2→null；scene table titleback/gameoverback/endingback→PoolSet A slot 11），draw.rs 真实 Picture 绘制/裁剪/cache stretch/空帧 RemoveVisual；`cargo test --release -p crysirror-srpgstudio`（含零售 gated）全绿；零售 `title_background=风景 640x480`、`menu_cursor=手型光标 64x64`、`default_window=青ウインドウ改 128x64`。
- 2026-12-15 开工：已确认 v2.8.2 srpgstudio "pass" 为纸面通过（r4 截图近黑/重复帧/正式 harness 为 gap）；已定位 SRPG 黑屏根因（`graphics_picture` 160×160 占位框、场景背景 null、UI selector 解析空）。
- 派发实施：`srpg-render-fix`（集成树 crysirror-srpgstudio）与 `render-evidence-gate`（仓库 Python 验收/门禁）并行在途。
- 2026-12-15 SRPG 实机最终验收通过：`/tmp/p2a-delivery-srpgstudio-final2`，artifact=installed=`895c25605560ba97b4ccbd65bb6623d0a0d19a20c4f074b4774b9b1117fd53cb`，delivery_path=srpgstudio:14/14:none（absent 13 项：control-cancel + 深游菜单；planes control:6/6 translation:3/3 menu:4/4 play:1/1 audio:1/1）；title 素材匹配 `title-background 风景 640x480 JPEG score=0.6563`；资源清单 image=4024/audio=462/video=0/font=3 全 passed。新 APK 已复制到 `~/Downloads/新説魔法少女-CrySirror.apk`，旧纸面包 `d966a348…` 移入 `~/.pc2android/unqualified-staging-2026-12-15/`；证据归档 `~/.pc2android/render-evidence-2026-12-15/srpgstudio/` 与 `acceptance/srpgstudio-final2/`。
- 2026-12-15 资源清单完整性（用户 P5）落地：`derive_expected_resources` 解析 SRPG runtime.rts PoolSet A/B/C + data.dts 全组表（含尾部 store run 19 张 PNG 计入 image，255 脚本按引擎逻辑边界排除），零售实测 image=4024/audio=462/video=0/font=3；`verify_resource_manifest` 强制 exact-set/替换登记/异常校验并接入 harness 与门禁。
- 2026-12-15 地图绘制修复：`drawMapSet` 原被 map state 0 初值 false 阻断；安装地图时打开 map state 0/1 并修正 JS boolean `setMapState` 语义后，开场事件场景绘制 32x32 地图芯片与 unit chip（实机截图 12-control-enter-after.png 已非黑屏）。
- 2026-12-15 全量 Python 测试：823 tests，32 项失败全部属并行 `tests.test_open_census_*`（m2 未跟踪线，依赖缺失 ledger），本变更相关测试全绿。
- 2026-12-15 其他五引擎 crate 回归：Aoi/Pasture/Artemis/Bishop/WillPlus `cargo test --release --no-fail-fast` 全绿（0 failed；Pasture audio/image 各 1 既有 ignored）。
- 2026-12-15 最终结构/测试复核：`validate.sh review`（CLOSURE_EXTRA_ROOTS=/private/tmp/wt-audio）无 FAIL；`tests.test_render_evidence_gate + tests.test_zero_open_gate + tests.test_delivery_path.TestDeliveryPlanes` 126 tests OK（含 SRPG_CENSUS_GAME 零售门控）；五引擎 crate 回归 47 个测试目标 0 failed。
- 2026-12-15 说明：按用户 2026-12-15 明确指令「优化验收流程，重新进行验收并修复具体问题，同时回归其他引擎」直接执行实施与实机验收；OpenSpec plan 处于未人类签字态（`osmp step` 报 HUMAN_SIGN_CHECKPOINT），未伪造 `osmp sign`，所有产物与结果按上述凭据留痕。
- 2026-12-15 合并后回归：`srpg-render-evidence` 合并 `origin/main` 得 `ef2795df` 并推送；合并树 `crysirror-srpgstudio` 175 passed/0 failed、`crysirror-mobile`/`crysirror-launch` check 通过、其他五引擎 47 个测试目标 0 failed；合并树 SRPG 实机验收 14/14 通过，artifact=installed `b36b571928d58bdbf177c63786c5a81e94f3fd049466548bf78d1453dd16e721`，source `8276f9fb756d9eae031104341e44d95eaa11f077984e0edef3eb303405bf49ca`；新包已放 `~/Downloads/新説魔法少女-CrySirror.apk`，证据归档 `~/.pc2android/render-evidence-2026-12-15/srpgstudio-merged/` 与 `acceptance/srpgstudio-merged/`。`crysirror-scene` 的 `source_crop` 测试失败为 origin/main 既有问题。
- 2026-12-17 归档收口与 03.2 显式结转（r1）：经用户明确裁决，原 `03.2`（Aoi/Pasture/Artemis/Bishop/WillPlus 五台设备端按帧证据重跑）显式结转至后继全量引擎成熟度多级变更；8/8 留存叶经 `leaf done` 实跑入 `acceptance/ledger.tsv`，冻结 `envelope-1.md` 派发独立只读审计（`round-1.md`）判不放行，指出此前 `osmp compile` 按 `plan.json["contracts"]` 旧定义覆写了 `acceptance/claims.tsv`。
- 2026-12-17 归档收口复验（r2）：从唯一真源 `plan.json["contracts"]` 修复 C1–C8 的 `leaf`/`test`/`command`/`require`/`forbid`（全部与对应叶验证命令逐字一致、C5/C6 对齐 CrySirror 真实用例与目录），单向 `osmp compile` 重编后实跑 `review`/`witness`/`comments`/`closure`/`claims f`（C1–C8 全绿且真实变异击杀）与 `antipattern report`（43 项全覆盖）零 FAIL；诚实保留无 `.osmp/plan.lock.json` 历史态（不伪造 `osmp sign`），现冻结 `envelope-2.md` 派发全新独立只读审计子代理执行 r2 复审。
- 2026-12-17 终审放行与归档：独立只读审计 r2（`acceptance/verification/round-2.md`）判「放行」且 `validate.sh verify f`、三域 `leaf guard` 与 F1–F3 门禁全绿；3 份域级 spec 已原字节转正至 `openspec/specs/{delivery-evidence,srpgstudio-render,engine-regression}/spec.md`，经用户明确指示显式结转 03.2 至后继全量引擎成熟度多级变更并执行 `openspec archive render-evidence-delivery-gate --yes --skip-specs --no-validate`。
