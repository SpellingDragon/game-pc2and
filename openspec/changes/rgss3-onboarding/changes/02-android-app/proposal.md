# Proposal: 02-android-app

## 边界与依赖

- 依赖：01-engine-fork
- 被依赖方：03（打包装配）、05（验收）。
- 接口面：预置模式契约（`game.preset` 启动配置：`gameRoot` 绝对路径、隐藏通用列表、
  默认存档根）；触摸键位表（方向/确认/取消/菜单/加速）；**发行物契约**：applicationId
  默认 `com.p2a.rgss3.<slug>`，APK 命名 `<name>-Rgss3.apk`（03 装配消费）。
- 禁止：在引擎之外实现 RGSS 语义；保留用户可见的通用列表/文件管理入口（预置包形态）。

## Why

reworked 是通用播放器 UX（游戏列表/文件管理）；pc2android 交付单包即玩。需加预置模式，
并验证触摸映射、音频与存档路径。

## What changes

1. 单游戏预置模式：游戏资源入 APK（assets → 私有目录首次展开），启动直入标题；
   隐藏列表/文件管理入口。
2. 触摸键位适配：RGSS Input（方向/确认/取消/攻击/菜单/加速）虚拟键位表。
3. 存档路径：savedata 到用户目录（`Android/data/<pkg>/files/saves`），权限与旧数据迁移。
4. 字体占位与中文注入点（04 域消费）。

## 症状锚

设备（emulator-5554）：安装 → 直接进入标题 → 新游戏 → 对话 → 存档 → 读档。
