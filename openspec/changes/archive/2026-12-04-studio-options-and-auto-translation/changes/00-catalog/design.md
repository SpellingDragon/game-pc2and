# Design: 00-catalog

## 技术要点

- `build_options(info)` 是 `info` 的纯函数：输入 `engine`、`qlie`（bool）、`workbook`（dict 或 null），输出有序选项列表；条件与 `requires` 全部在此解析，界面不实现业务判断（单一真相）。
- 选项条目字段：`id, flag, type(bool|choice), label, help, default, group(build|localize)`；choice 带 `choices: [{value, label}]`；`requires: {option_id: value}` 只做同组显隐；`localization` 条目在有对照表时附 `workbook: {path, entries}`。
- `studio_inspect` 的 `workbook` 字段：W1 先用 `studio_workbook_info`（根目录候选）占位（`path`/`entries`），W3 接线单换成 `workbook_template.find_workbook`（递归）。接口形状不变。
- Launch.py：`options` 在场 → 适配层自带的 `validate_selection` 按目录通用校验（未知 id/类型/取值抛 ValueError，消息含 id；适配层不得 import 后端模块——desktop/README 契约纪律）→ `build_flags_from_options` 映射；不在场 → `LEGACY_OPTIONS`，输出与今日逐字相同。Studio.ps1 以 `--studio-options <json>` 传选择（`split_studio_options` 解析），旧版 Studio.ps1 继续传原始旗标。
- Studio.ps1：`Render-Options($payload)` 按 `options` 生成 CheckBox/ComboBox，`Name` 统一 `Opt_<id>`；`requires` 变更时显隐；提交时收集为 id→值 JSON 经 `--studio-options` 传给 Launch.py；历史条目改存 `options` 哈希表（`ConvertTo-Json`），读取时无 `options` 键的旧条目按 `keep/dry/cheat` 字段回放。本机无 pwsh，验证为文本契约测试 + CI `windows-smoke` 解析 + 真机清单。
- 作弊：argparse help 改为“价格/经验作弊（RPG Maker 数据 + HTML5 GameData）”；新增 `warn_cheat_inapplicable(engine, cheat)`（`pc2android.py`，`run_pipeline` 在 engine ∈ crysirror/godot 且作弊开启时调用，打一行 WARNING 不中止）。
- 版本标签：`studio_inspect` 返回 `backend_version`（取 SKILL.md metadata version 常数）；Studio.ps1 **三处**运行时可见标签（侧栏 :16 / 环境页 :22 / 关于页 :50）运行时填充，删除硬编码；同源另两处一并处置——关于页 `VersionLine` 的 XAML 默认值（:24）改为不含版本号的占位（运行时由 :50 填充，⊘ 留旧值致启动瞬间闪现第二真相）、环境检查日志（:181 `echo "Bundled backend 2.4.0 present"`）删去版本字面量（该处在 inspect 之前运行，不做运行时填充）；`2.4.0` 的归档名字面量（:161 build 产物命名）与后端目录名（:172 `backend-2.4.0-<sha12>`）是上游原版发行号，MUST NOT 替换。
- 环境中心入口：“打开配置文件”按钮经 `\\wsl$\<发行版>\home\<user>\.pc2android\config.json`（发行版与用户名来自 `wsl -l`/`wsl whoami`，与 Prepare.ps1 既有探测同源）用记事本打开；文件不存在则写入含分节注释的空模板（`hymt3`/`toolchain` 两节，值为空）；不提供表单（细节只走文件）。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 条件解析位置 | 后端 `build_options` | 单一真相；界面零业务判断 | 界面按 engine 自行判断（第二真相） |
| 校验位置 | 适配层自带 `validate_selection`（catalog 驱动） | 适配层 ⊘ import 后端模块（desktop/README 契约纪律）；校验规则与目录同源 | Launch.py 调后端校验（破坏适配层隔离）；Launch.py 自写与目录无关的固定规则（漂移） |
| PowerShell 验证 | 文本契约测试 + CI 解析 + 真机清单 | 本机无 Windows；诚实标注边界 | 跳过验证（假绿） |

## 三锚（冻结）

- α⁺（正锚）：`tests/test_studio_options_symptom.py::test_user_sees_only_applicable_options`、`::test_legacy_backend_without_options_still_works` —— 验证：python3 -m unittest tests.test_studio_options_symptom -v
- α⁻（负锚）：`test_unknown_option_id_rejected`、`test_legacy_backend_malformed_options_rejected`、`test_build_options_rejects_malformed_info`、`test_cheat_warns_on_inapplicable_engine` —— 验证：python3 -m unittest tests.test_studio_options_catalog tests.test_cheat_scope -v && python3 -m unittest discover -s desktop/tests -p test_adapter_options.py -v
- αᶜ（消费者锚）：`pc2android.py::studio_inspect` 调 `studio_options.build_options`；`desktop/Launch.py` 构建路径调 `build_flags_from_options` —— 验证：grep -n "build_options" skills/pc2android/scripts/pc2android.py && grep -n "build_flags_from_options" desktop/Launch.py
