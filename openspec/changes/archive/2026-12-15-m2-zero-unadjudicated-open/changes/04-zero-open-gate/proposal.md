# Proposal: 04-zero-open-gate

## Why

M2-04 门禁单层零未裁定切换：通用清册扫描器与单层零未裁定门禁测试、资源预处理替代绑定、delivery_gate 接入、发布文档与真机证据绑定

## What Changes

- `04.1`：新增通用清册扫描器 skills/pc2android/scripts/open_census.py：五类终态（已实现/Unsupported/宿主替代/静态不可达/资源预处理替代）分类、账本加载与未裁定计数，含夹具单测；拒收负锚钉死真实拒收错误（不得被 NotImplementedError 空转通过）
- `04.2`：单层零未裁定门禁：对 fork 基线 live 扫描六台清册断言未裁定=0，且禁止 M2 分层豁免回流（拒绝 tier_exempt 配置）
- `04.3`：资源预处理替代类别绑定：census 校验 preprocess-substitute 行的转换依据在 resource_preprocess 真实存在，补齐缺失转换
- `04.4`：delivery_gate 切换实质零 Open 单层规则：stage 步骤产出 open-census 行，evaluate_delivery_steps_zero_open 拒绝任何未裁定或豁免配置
- `04.5`：发布文档与口径更新：README 质量契约与 CHANGELOG 记录单层零未裁定门禁与五类裁定口径
- `04.6`：真机证据当前构建绑定：六台 APK 与 KiriKiri 证据行重绑最终构建 SHA，artifact==installed 且 gap=0（含五平面验收 harness 步骤裁决对齐：已修复项转通过、原游戏确无项转具名 absent 并附实证）

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：skills/pc2android/scripts/open_census.py scan_engine/unadjudicated 与 tests/test_open_census_core.py
- 禁止：禁止保留 M2 分层豁免分支；禁止以固定字符串清单替代通用清册扫描
