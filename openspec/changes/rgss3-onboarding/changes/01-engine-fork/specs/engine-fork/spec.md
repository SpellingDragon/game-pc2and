# Spec: engine-fork

## ADDED Requirements

### Requirement: 双载体基线与构建 [C1]

RGSS 修复 MUST 按载体分流：Android fork 构建通过（NDK 25.2.9519653），桌面 fork 冒烟到
主循环；两载体 MUST pin 基线提交并文档化修复清单。

#### Scenario: NDK 版本不符

- Given 使用 NDK 30 构建 reworked
- When 构建
- Then 失败可观测，`ndk_version_mismatch` 负例通过

### Requirement: Android 预加载集成 [C2]

Android 预加载 MUST 经 `assets/patches/win32api.rb` 集成且不遮蔽 `win32_wrap`；
IniFile 写失败 MUST 返回 0（⊘ 静默成功），音量 MUST 持久（Game.ini 可写副本）。

#### Scenario: 音量静音陷阱

- Given stub 缺 GetPrivateProfileInt
- When 游戏读取 AudioVol
- Then 音量 0 且不持久，`volume_stub_returns_zero` 负例钉死语义

### Requirement: 桌面基线 [C3]

桌面 fork MUST 重放 F1/F2 且冒烟日志含 `RGSS version 3`、脚本执行与主循环；
CLT-only 主机 MUST 可构建（⊘ 依赖完整 Xcode）。

#### Scenario: 无 Xcode 构建

- Given 仅 CommandLineTools 的主机
- When meson 构建
- Then 通过（`clt_missing_ibtool` 负例=旧路径失败可破）

### Requirement: 许可保留 [C4]

两载体 MUST 保留 GPL 许可声明（引擎 COPYING 与仓库 LICENSE）与修改记录；源码入口随包。

#### Scenario: 许可缺失

- Given 分发引擎二进制
- When 检查 licenses 与源码入口
- Then 缺失项判红
