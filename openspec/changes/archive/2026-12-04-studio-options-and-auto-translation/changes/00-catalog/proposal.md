# Proposal: 00-catalog（选项目录与界面适配）

## 边界与依赖

- 依赖：无（本变更为最底层）；D6 接口常数为启动常数，不等他域产物。
- 被依赖方：01-defaults（`localization` 选项的默认值常数）、02-rpgm-translation（`workbook` 字段由 `workbook_template.find_workbook` 供数——接口常数，开发可并行，集成在 W3 接线单）。
- 接口面：`skills/pc2android/scripts/studio_options.py`（`build_options` / `flag_for`，`OPTION_IDS`，默认值常数 `DEFAULT_LOCALIZATION`/`DEFAULT_TARGET_LANGUAGE`；校验不在此——归适配层）；`pc2android.py::studio_inspect` 载荷新增 `options` / `backend_version` / `workbook` / `qlie` 四字段；`desktop/Launch.py`（`option_catalog` / `validate_selection` / `build_flags_from_options` / `split_studio_options`，`LEGACY_OPTIONS` 回退）；`desktop/Studio.ps1` 动态控件渲染与历史记录通用映射。
- 禁止事项：不改契约版本号（`CONTRACT` / `STUDIO_CONTRACT_VERSION` 保持 1）；不改他域文件；`pc2android.py` 只允许 `studio_inspect` 接线（W1，Ω）与作弊警告（W3 接线单）两处；不写“WPF 本地验证通过”（本机无 Windows）。

## 目标

1. 选项按本次游戏条件出现（S1）：作弊仅 WebView 四引擎；翻译组按引擎能力出现（rmmv/rmmz 或 crysirror+qlie，与有无对照表无关，无表可开本地模型翻译）。
2. 旧后端不被中断（S5）：无 `options` 字段回退现有 4 项，旗标与今日逐字相同。
3. 界面由目录生成控件；历史记录改为通用 id→值 映射，旧条目可回放。
4. 作弊范围表述与代码一致（S1 追问）：help 文案与非 WebView 引擎警告。
