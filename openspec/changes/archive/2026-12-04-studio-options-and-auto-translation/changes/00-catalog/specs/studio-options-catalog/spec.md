# Capability Spec: studio-options-catalog

## ADDED Requirements

### Requirement: 选项按本次游戏条件出现 [C1]

`--studio-inspect` 返回的 `options` MUST 由 `studio_options.build_options(info)` 解析：`cheat` 仅当 engine ∈ {rmmv, rmmz, nwjs, electron}；翻译组（`localization` + `target_lang`）出现条件 = 引擎有翻译适配器（rmmv/rmmz，或 `engine=crysirror` 且 `info['qlie']`），**与有无对照表无关**；`localization` 的 choices 恒含 `auto/none/hymt3`；`target_lang` 的 `requires` 为 `localization=hymt3`；`workbook` 元数据仅在识别到对照表时附带。

#### Scenario: 用户只看到适用选项

- Given 一个 RPG Maker MV fixture 与一个 QLIE fixture
- When 分别调用 studio_inspect
- Then RPGM 的 options 含 cheat 与 localization，QLIE 的 options 含 localization 而不含 cheat

#### Scenario: 无对照表也有翻译开关

- Given 一个不含对照表的 RPG Maker MV fixture
- When 调用 studio_inspect
- Then options 含 localization（choices 含 hymt3）而 workbook 为 null；auto 语义为不翻译

### Requirement: 契约加法与回退 [C2]

`studio_inspect` 的 `contract` MUST 保持 1，`options`/`backend_version`/`workbook`/`qlie` 为可选字段；Launch.py 在载荷无 `options` 时 MUST 回退 `LEGACY_OPTIONS` 且生成旗标与今日逐字相同；适配层 `validate_selection` 对未知 id、类型不符或取值不在 choices MUST 抛 ValueError 且消息含 id。

#### Scenario: 旧后端不被中断

- Given 后端 inspect 响应不含 options 字段
- When Launch.py 构建旗标
- Then 走回退路径且不抛错，旗标与今日逐字相同

#### Scenario: 未知选项被拒绝

- Given selection 含 id "noclue"
- When 调用 validate_selection
- Then 抛 ValueError 且消息含 "noclue"

#### Scenario: 畸形目录被拒绝

- Given 载荷 options 不是列表
- When Launch.py 构建旗标
- Then 抛 ValueError 且不写任何文件

### Requirement: 作弊范围表述一致 [C3]

`--cheat` 的 help MUST 表述为覆盖 RPG Maker 数据与 HTML5 GameData 的价格/经验作弊；engine ∈ {crysirror, godot} 且传入 `--cheat` 时 MUST 打一行 WARNING 且不中止。

#### Scenario: 非适用引擎传作弊打警告

- Given engine=crysirror 且 args.cheat=True
- When 流水线启动
- Then 输出含 WARNING 行且退出码不受影响

#### Scenario: help 文案覆盖 HTML5

- Given argparse 解析器
- When 读取 --cheat 的 help
- Then 文本含 "GameData"

### Requirement: 界面由目录生成控件 [C4]

Studio.ps1 MUST 按 inspect `options` 生成“02 转换选项”控件（bool→CheckBox，choice→ComboBox，`requires` 显隐）；历史记录 MUST 以通用 id→值 映射存取，无 `options` 键的旧条目 MUST 可回放；三处运行时可见核心版本标签（侧栏/环境页/关于页）MUST 由 `backend_version` 填充，MUST NOT 硬编码版本号；同源另两处（关于页 `VersionLine` 的 XAML 默认值、环境检查日志 `echo "Bundled backend 2.4.0 present"`）MUST NOT 保留硬编码版本号；上游原版发行号的归档名字面量（build 产物命名 `game-pc2and-2.4.0.zip`）与后端目录名（`backend-2.4.0-<sha12>`）MUST 保持不动。本机无 Windows，本条以文本契约测试 + CI 解析 + 真机清单验证。

#### Scenario: 硬编码选项不复存在

- Given 更新后的 Studio.ps1
- When 扫描 XAML 与渲染函数
- Then 存在按 options 生成控件的函数，且不再存在 Name="Cheat"/Name="Keep"/Name="Dry" 的静态 CheckBox

#### Scenario: 旧历史条目可回放

- Given 一条只含 keep/dry/cheat 字段的旧历史记录
- When 读取为选项映射
- Then 得到对应 id→值，且无 options 键时不抛错

#### Scenario: 环境中心可打开配置文件

- Given 环境中心页
- When 点击“打开配置文件”
- Then 经 \\wsl$ 路径打开 ~/.pc2android/config.json，文件不存在时先写入含分节注释的空模板
