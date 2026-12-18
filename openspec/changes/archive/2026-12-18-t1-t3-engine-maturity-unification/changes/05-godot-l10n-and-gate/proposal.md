# Proposal: 05-godot-l10n-and-gate

## Why

M5：Godot 4 与 Godot 3/C# 多版本兼容、通用触屏、本地化与统一门禁：将 Godot 后端扩展支持 Godot 4、Godot 3（GLES2/GLES3、PoolStringArray、.import/、--no-window）与 Godot 3/4 C#（.csproj/Mono/.NET 工具链前置具名检查）及源码工程目录；落地通用 Android 触屏输入 Autoload 模板取代仅修补 2 个脚本名；新建 godot_localization 实现 .po/.csv/.tscn/.tres/.gd/.cs 文本抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio；接入 render_evidence 与统一 TSV 交付门禁，完成本机 Godot 4.7.2 实导出 + Godot 3/C# 零 mock 合成夹具闭环。

## What Changes

- `05.1`：godot_backend.py 与 templates/godot/ 全扩支持 Godot 4 / Godot 3 / C#/.NET 及源码目录探测、按版本路由兼容配置与导出预设、新增通用触屏输入 Autoload 模板 pc2a_touch_overlay.gd，并落地缺工具链具名报错门禁；更新 GodotBackendTests 并新增 TestGodotMultiVersion 锚定用例
- `05.2`：新增 godot_localization.py 实现 Godot 3/4 与 C# 项目文本抽取、.po/TranslationServer 回写与中文字体回退；注册 localization_adapters('godot') 与 studio_options 本地化暴露，并在 godot_backend.py 接入 plan_localization/hymt3
- `05.3`：render_evidence.py 新增 godot 期望素材与分类资源清单推导；将 Godot 接入统一 TSV 交付门禁，以本机 Godot 4.7.2 实跑最小工程导出验证 + Godot 3/C# 零 mock 合成夹具完成端到端闭环

## 边界与依赖

- 依赖：03-crysirror-t3-l10n-unification#03.1、04-rgss-unified-gate#04.1
- 被依赖方：06-webview-preflight-and-e2e-closure
- 接口面：godot_backend (v3/v4/C# + touch overlay); godot_localization (extract_units/apply_table); localization_adapters('godot'); studio_options; render_evidence('godot')
- 禁止：禁止在缺少 Godot 3 编辑器或 .NET/Mono SDK 时假绿跳过；禁止改写原始 PCK 或源码目录；禁止把 Godot 3 与 Godot 4 配置语法混写
