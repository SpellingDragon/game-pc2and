# Proposal: 03-engine-regression

## Why

W3 其他引擎回归与交付收口：按加固后的素材级帧证据门禁回归其他引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri）：统一套件测试、门禁测试、设备 harness 证据绑定最终产物 SHA；更新交付文档与 CHANGELOG。

## What Changes

- `03.1`：六引擎编码回归：crysiro-r-* 六台适配器 --release 测试与 Python 门禁/交付 host-side 测试全绿，回归新门禁契约
- `03.2`：五台其他引擎设备回归与交付收口：按新门禁重跑/重绑最终 APK 的 delivery-frames 与 runtime-evidence，确认 Downloads 无未达标包，更新 README/CHANGELOG/回归文档

## 边界与依赖

- 依赖：01-delivery-evidence-gate#01.3
- 被依赖方：无
- 接口面：六引擎 runtime-evidence 行 + delivery-frames-<engine>.tsv + docs/rendering-evidence-regression.md
- 禁止：禁止复用旧包部分验收结果；禁止对 SHA 变化的包沿用旧证据；禁止改翻译/术语/模型代码
