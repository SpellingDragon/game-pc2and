# PC2Android Studio 1.0.0-rc.3

本版在已合并的 rc.2 基础上补齐 Windows 安装生命周期和发布准备：

- 安装器写入当前用户“设置 → 应用 → 已安装的应用”条目，包含版本、安装位置、发布者和卸载命令。
- 新增 `Uninstall.exe`：可关闭界面、删除快捷方式、卸载注册信息和本机日志/历史；不会删除 WSL Ubuntu、游戏源文件、Linux 构建缓存或已导出的 APK。
- 安装器拒绝降级到更旧版本；同版本可覆盖修复，`--force` 仅供明确需要降级的用户使用。
- `desktop/build.py` 支持先产出、签名 `Uninstall.exe`，再嵌入安装器；安装器本身仍可在构建后单独签名。
- 新增 tag 触发的发布工作流，只创建 **draft** release 和校验和，不自动发布、不自动签名。

## 本版验证状态

本地已完成：11 个适配器测试、PowerShell 解析、从提交 HEAD 的完整交叉构建、安装器和卸载器 `--version`、`SHA256SUMS` 校验。PR 的 CI 结果以实际运行状态为准，不在此预设为通过。

尚未验证：真实 Windows 冷机安装/升级/卸载、WSL2 交互构建、Android 真机、代码签名和 SmartScreen。`Uninstall.exe` 的删除动作没有在自动化环境中执行。

因此本版仍是 **release candidate**。在完成 `desktop/RELEASE.md` 的发布门槛前，不要把 draft release 发布为稳定版。
