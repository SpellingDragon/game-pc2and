# Proposal: render-evidence-delivery-gate

## Why

新説魔法少女 v2.8.2 以手写 runtime-evidence.tsv 自报 pass，但 r4 实机截图 85–98% 近黑、标题只有四行文字、菜单无可见选择光标、大量步骤帧 MD5 重复；正式 harness 对 SRPG 仍以 gap 挂起、门禁只查 6 列自报字段，形成纸面通过。根因是适配器把 GraphicsRecord 图片画成 160×160 占位窗口框、标题场景背景回 null、UI 图片 selector 解析为空；验收又以像素 delta/翻译计数代替引擎逻辑推导的素材判定。本变更修复 SRPG 真实图片渲染，新增引擎逻辑推导期望素材→实机帧素材匹配的证据链，门禁拒绝无帧证据/近黑/重复/未绑定 SHA 的通过，并重跑 SRPG 与回归其他引擎。（2026-12-17 经用户裁决：03.2 五台其他引擎设备端按帧证据重跑显式结转至后继全量引擎成熟度多级变更，本变更收口已落地的 8 叶并归档。）

### 用户原话症状

- **P1**：「不应该有纸面通过，能纸面通过说明交付验收流程存在问题。」
- **P2**：「通过引擎逻辑推导需要渲染的素材，做素材判断。」
- **P3**：「优化验收流程，重新进行验收并修复具体问题，同时回归其他引擎」
- **P4**：「新说魔法少女通过交付验收了吗？大量黑屏，几乎不可玩，操作也有循环路径，是模拟器实际操作验收的吗？」
- **P5**：「刚刚提到的资源包括图片、音视频、字体等等，不能多不能少，可以做格式替换或者素材替换，但是不能异常」

### 必答一问

- 问：本变更完成后，近乎纯黑/缺素材/控制无可见变化的实机帧还能凭手写 TSV 或自报口径通过交付验收吗？
- 答：不会——官方 harness 必须产出并绑定 artifact SHA 的 delivery-frames-<engine>.tsv；title/场景帧必须命中引擎逻辑推导的期望素材（SRPG 场景表 titleback→runtime.rts PoolSet A slot 11 record 0 等），近黑帧、重复帧、无素材证据一律阻断；SRPG 真实图片渲染修复后重跑实机验收，其余引擎按新门禁回归。

## What Changes

- **01-delivery-evidence-gate**（W1 素材级帧证据与门禁去纸面化）：新增引擎逻辑推导期望素材与帧素材匹配工具；官方 harness 写 delivery-frames-<engine>.tsv 并在近黑/缺素材/重复帧判红；runtime-evidence 门禁绑定帧证据并拒绝自报通过；更新 README/CHANGELOG。
- **02-srpgstudio-render**（W2 SRPG Studio 真实图片渲染修复与重建验收）：在集成树 /private/tmp/wt-audio 修复 crysirror-srpgstudio：解析 selector 0/1 与场景表背景真实图片资源，替换 graphics_picture 占位窗口框为真实上传 Sprite，修复空帧残留与缓存拉伸，使标题背景/选择光标/窗口真实渲染；重建 APK 并用加固 harness 重跑五平面验收。
- **03-engine-regression**（W3 其他引擎回归与交付收口）：按加固后的素材级帧证据门禁完成六引擎编码与门禁 host-side 回归（03.1），更新回归文档；原 03.2（Aoi/Pasture/Artemis/Bishop/WillPlus 五台设备端按帧证据重跑）经用户 2026-12-17 明确裁决显式结转至后继全量引擎成熟度多级变更。
