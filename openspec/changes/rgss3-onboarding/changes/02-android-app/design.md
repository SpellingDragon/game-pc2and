# Design: 02-android-app

符号见 SKILL §〇。静态决策（D 表）。

## D1 预置模式

| 项 | 值 |
|---|---|
| 资源来源 | APK `assets/game/**`（由 03 域装配） |
| 首启展开 | 复制到 `filesDir/game/`（哈希清单校验，版本变化才重解） |
| 启动配置 | `filesDir/game.preset.json`：`{gameRoot, hideLibrary:true, saveRoot}` |
| UX | 跳过游戏列表/文件管理；直接进入引擎到标题 |

## D2 触摸键位表（RGSS Input）

| RGSS | 触摸控件 | 备注 |
|---|---|---|
| Input::DOWN/LEFT/RIGHT/UP | 方向虚拟键（十字/摇杆） | 支持长按 |
| Input::A（加速） | 加速键（Shift 语义） | 长按连发 |
| Input::C（确认） | 确认键（点击画面亦可） | |
| Input::B（取消/菜单） | B 键 | 长按不触发菜单（防误触） |
| Input::X/Y/Z/L/R | 次级键位排布 | 可隐藏 |

## D3 存档路径

| 项 | 值 |
|---|---|
| saveRoot | `Android/data/<pkg>/files/saves`（对外可见，卸载保留） |
| 迁移 | 旧 `filesDir/save` 首次启动迁移 |
| 写失败 | 明确报错，不静默 |

## D4 字体占位与中文注入点

- 01 域 `rgss3_compat.rb` 提供占位校验；04 域将中文字体（思源黑体）注入 `Fonts/`
  并替换 `VL-Gothic-Regular.ttf` 占位。
- 缺字判定：draw_text 输出方框或日志缺字告警均判红。
