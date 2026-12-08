# Proposal: 05-device-acceptance

## 边界与依赖

- 依赖：02-android-app、03-pack-integration、04-localization
- 被依赖方：无（终验）。
- 接口面：验收 manifest（source/artifact/installed SHA-256 与设备路径记录）；
  `skills/pc2android/README.md` 交付门槛复用。
- 禁止：桌面替代真机；未绑定构建 sha 的证据；跳过失败路径（读档损坏/权限拒绝）。

## Why

全量交付要求真机全路径：安装直入标题 → 新游戏 → 对话 → 存档 → 读档恢复 → 继续，
叠加触摸映射、音频、中文译文与 GPL 合规检查。

## What changes

1. 真机全量验收（emulator-5554 与 `runtime-evidence` manifest）。
2. 屏幕按键映射打磨（布局/长按/多指防误触）。
3. 音频验收（BGM/SE、音量 ini 持久化）。
4. 文档与 GPL 合规（README/SKILL/CHANGELOG/licenses 源码入口）。

## 症状锚

用户原话直译测试通过：安装 APK → 启动 → 标题 → 新游戏 → 地图对话 → 存档 → 读档恢复 →
继续推进（中文、有声、可触控）。
