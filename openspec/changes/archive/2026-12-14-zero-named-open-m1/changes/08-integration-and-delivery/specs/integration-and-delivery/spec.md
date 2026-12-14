# Spec: integration-and-delivery

## Requirements

### Requirement: 六台逐台集成与五平面真机达标放行 [C33]

每台目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）在放入 `~/Downloads` 正式交付前 MUST 完成 `--release` 全套单测/零售测通过、重建 APK、五平面真机验收（含音频实机非静音且引擎侧 `gap == 0`）以及 `validate.sh runtime-evidence` SHA-256 绑定校验。

#### Scenario: 任意一台缺音频实证或 SHA-256 不一致被拒绝放行

- Given 新建 APK 与已安装 APK SHA-256 不一致或五平面证据中音频面未通过
- When 运行 `08` 域放行门禁校验
- Then 门禁返回失败，禁止将该 APK 移入 `~/Downloads`

### Requirement: 变更全部达标后统一更新发布文档与冻结 M2 清册 [C34]

只有在 `08.1`–`08.6` 六台全部通过五平面真机验收后，`08.7` 方可更新 `skills/pc2android/CHANGELOG.md`（含 `v2.8.1` 勘误与新版达标四要素）并冻结六台 M2 结转总清册。

#### Scenario: 六台全部过门后文档与 M2 清册同步落盘

- Given `08.1`–`08.6` 全部勾选且 `runtime-evidence.tsv` 六台 SHA-256 齐备
- When 执行 `08.7` 文档与清册收口
- Then `CHANGELOG.md` 包含四要素与六台最终 SHA-256，且 M2 结转清册完整记录每台未纳入 M1 的长尾分母
