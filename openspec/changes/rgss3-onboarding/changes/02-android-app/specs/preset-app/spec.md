# Spec: preset-app

## ADDED Requirements

### Requirement: 单游戏预置启动 [C1]

预置包 MUST 启动直入游戏标题，MUST NOT 暴露通用游戏列表或文件管理入口。

#### Scenario: 列表泄漏

- Given 预置 APK 启动
- When 界面出现游戏列表/文件管理
- Then 判红并要求隐藏入口

### Requirement: 触摸键位覆盖 [C2]

触摸控件 MUST 覆盖 RGSS Input 的方向/确认/取消/菜单/加速；未映射按键 MUST 在日志可见。

#### Scenario: 确认键未映射

- Given 触摸 A 键
- When 标题菜单无响应
- Then `unmapped_ok_button` 判红

### Requirement: 存档落用户目录 [C3]

存档 MUST 写 `Android/data/<pkg>/files/saves`（卸载即删；跨卸载保留需导出功能，不在本轮）；MUST NOT 写 APK assets 或
引擎只读目录。

#### Scenario: 存档写入 assets

- Given 存档请求
- When 文件路径落在 assets/只读目录
- Then `save_in_apk_assets` 判红

### Requirement: 字体占位 [C4]

缺失游戏请求字体时 MUST 以占位校验（非静默白屏）；中文注入点 MUST 可被 04 域替换。

#### Scenario: 缺字白屏

- Given `VL-Gothic-Regular.ttf` 缺失且无占位
- When 标题绘制
- Then `missing_font_enoent` 判红
