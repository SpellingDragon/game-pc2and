# godot-l10n-and-gate：05-godot-l10n-and-gate

#### Scenario: Godot 4 与 Godot 3/C# 多版本探测、通用触屏输入注入与前置工具链具名检查 [C9]
- 当 对 Godot 4、Godot 3、Godot 3/4 C#（含源码目录与 PCK）执行探测、兼容补丁与工具链校验
- 则 准确识别 major_version/config_version/is_csharp，按版本写入兼容配置与通用触屏 Autoload；缺 Godot 3 或 .NET/Mono SDK 时具名报错而不假绿

#### Scenario: Godot 本地化抽取/回写/中文字体回退接入 hymt3 与 Studio，并接入统一交付门禁 [C10]
- 当 对 Godot 3/4 与 C# 夹具执行本地化抽取、回写、资源清单推导与交付门禁校验
- 则 adapter_for('godot') 返回 can_extract=True，正确生成 .po/TranslationServer 注册且原档零改写，derive_expected_resources('godot', ...) 非 unavailable 且过统一 TSV 门禁
