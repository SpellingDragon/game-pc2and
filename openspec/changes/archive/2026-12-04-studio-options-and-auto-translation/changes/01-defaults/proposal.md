# Proposal: 01-defaults（翻译默认行为、配置文件与自动评估）

## 边界与依赖

- 依赖：D6 接口常数（启动常数）；`studio_options.DEFAULT_LOCALIZATION` / `DEFAULT_TARGET_LANGUAGE`（00-catalog 所有权，本域导入，⊘ 双真相）；fontTools 为纯 Python 新依赖（本域负责接线：`requirements.txt`、`STUDIO_PYTHON_REQUIREMENTS`、`desktop/build.py` 可选内置 wheel）。
- 被依赖方：02-rpgm-translation（`resolve_settings` 供 hymt3 行来源与缓存键；`ensure_model_chain` 供编排层）。
- 接口面：`skills/pc2android/scripts/hymt3_settings.py`（`load_settings` / `resolve_settings` / `ensure_model_chain` / `autotune_workers` / `MODEL_SOURCES` / `HYMT3_MODEL_SIZE`；默认值常数不在此——从 `studio_options` 导入）；`pc2android.py` 的 parse_args、crysirror 流水线 dry-run 门、HYMT3 提示词与校验、`ensure_hymt3_model` 换链（W3 接线单）。
- 禁止事项：不改契约；不改他域文件；不做无门真实网络测试（`PC2A_NETWORK_TEST=1` 才跑）；不删除既有 `--hymt3-*` 旗标；不在自动评估中依赖真实耗时做断言。

## 目标

1. 不指定即推荐默认（S2/S3）：`auto` 有表即翻、无表不翻、不下载；开启翻译全自动。
2. dry-run 不翻不下载。
3. 配置文件三档优先级；模型链 ModelScope 优先且全败 fail-closed（S7）。
4. workers 自动评估确定性可测。
5. 目标语言默认中文可配置，中文专用校验按语言门控。
