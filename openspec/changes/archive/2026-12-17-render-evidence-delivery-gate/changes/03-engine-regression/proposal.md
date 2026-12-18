# Proposal: 03-engine-regression

## Why

W3 其他引擎回归与交付收口：按加固后的素材级帧证据门禁完成六引擎编码与门禁 host-side 回归（03.1），更新回归文档；原 03.2（Aoi/Pasture/Artemis/Bishop/WillPlus 五台设备端按帧证据重跑）经用户 2026-12-17 明确裁决显式结转至后继全量引擎成熟度多级变更。

## What Changes

- `03.1`：六引擎编码回归：crysiro-r-* 六台适配器 --release 测试与 Python 门禁/交付 host-side 测试全绿，回归新门禁契约

## 边界与依赖

- 依赖：01-delivery-evidence-gate#01.3
- 被依赖方：无
- 接口面：六引擎 runtime-evidence 行 + delivery-frames-<engine>.tsv + docs/rendering-evidence-regression.md
- 禁止：禁止复用旧包部分验收结果；禁止对 SHA 变化的包沿用旧证据；禁止改翻译/术语/模型代码
