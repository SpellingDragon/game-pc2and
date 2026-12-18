# Proposal: 01-delivery-evidence-gate

## Why

W1 素材级帧证据与门禁去纸面化：新增引擎逻辑推导期望素材与帧素材匹配工具；官方 harness 写 delivery-frames-<engine>.tsv 并在近黑/缺素材/重复帧判红；runtime-evidence 门禁绑定帧证据并拒绝自报通过；更新 README/CHANGELOG。

## What Changes

- `01.1`：新增 skills/pc2android/scripts/render_evidence.py：SRTS/期望素材推导、近黑/重复帧检测、素材匹配与 delivery-frames manifest 读写；配套 tests/test_render_evidence_gate.py 正负锚
- `01.2`：tests/test_delivery_path.py 接入 render_evidence：title/步骤帧记录 sha256+素材匹配+近黑/重复帧判红，产出 delivery-frames-<engine>.tsv 绑定 artifact SHA
- `01.3`：门禁加固：evaluate_runtime_evidence_bound/Downloads 清白判定绑定 delivery-frames 的 engine+artifact_sha+asset verdict，拒绝缺帧证据/缺资源清单/未登记或异常替换或手写自报 pass；README/CHANGELOG 契约同步
- `01.4`：资源清单完整性与替换异常校验：期望资源按图片/音频/视频/字体等分类由引擎逻辑推导，集合与数量不能多不能少；允许登记 format/asset 替换但必须通过解码/画面匹配/音频非静音/字形无缺失等异常校验，缺失/多余/未登记替换/异常替换阻断；harness 落 delivery-resources-<engine>.tsv，gate 绑定校验

## 边界与依赖

- 依赖：无
- 被依赖方：03-engine-regression
- 接口面：skills/pc2android/scripts/render_evidence.py derive_expected_assets/match_asset/write_frames_manifest/verify_frames_manifest；tests/test_delivery_path.py 输出 delivery-frames-<engine>.tsv；tests/test_zero_open_gate.py evaluate_runtime_evidence_bound 扩展帧证据绑定
- 禁止：禁止只查 runtime-evidence 6 列自报字段放行；禁止以翻译计数/像素 delta 单独冒充视觉面通过；禁止 harness 外手写帧证据通过门禁
