# Proposal: 01-m2-carryover-and-render-derivation

## Why

M1：结转五台素材推导、上游既有单测与 Downloads SHA 漂移止血：清零 CrySirror 上游 crysirror-scene 既有 source_crop 单测失败、修复 Artemis 动态分卷指纹与 krkr 显式适配器优先级；在 render_evidence 为结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）实现真实引擎期望素材与全资源清单推导；补齐五台帧/资源门禁绑定与 ~/Downloads SHA 清白门禁，完成五台真机重跑闭环、同步合格 APK（含 SRPG 合并渲染版）并纠偏回归文档。

## What Changes

- `01.1`：修复 CrySirror crysirror-scene/src/layer.rs 既有 source_crop 单测失败；修复 localization_adapters._artemis_fingerprint 改为动态匹配 root.pfs* 分卷，并修复显式 localization_engine='krkr' 错落 _PACK 失抽缺陷
- `01.2`：在 render_evidence.py 为结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）实现引擎逻辑期望素材 expected_assets 与全资源清单 derive_expected_resources（不再返回 unavailable）
- `01.3`：将结转五台接入帧/资源绑定门禁与 ~/Downloads SHA 一致性清白校验（修正 WillPlus 默认路径兼容 九人-jp），重跑五台真机闭环、同步合格 APK（含合并渲染版 SRPG）至 ~/Downloads 并纠偏 docs/rendering-evidence-regression.md 过期 gap 统计

## 边界与依赖

- 依赖：无
- 被依赖方：02-qlie-krkr-census-and-gate、03-crysirror-t3-l10n-unification
- 接口面：render_evidence.expected_assets / derive_expected_resources (五台); localization_adapters._artemis_fingerprint; test_zero_open_gate Downloads SHA 绑定; docs/rendering-evidence-regression.md
- 禁止：禁止改动翻译模型或加入源语言硬编码规则；禁止复用旧 SHA 截图或留存漂移 APK 在 ~/Downloads；禁止对五台以 unavailable 放行
