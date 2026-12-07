# PC2Android Studio 发布流程

本文是 Windows 桌面前端的发布门槛和操作清单。发布对象是 `Setup.exe`，不是仓库源码包；后端仍属于 game-pc2and，不单独发布。

## 1. 发布门槛

以下任一项未完成，只能发 draft / pre-release，不能标记为稳定版：

- [ ] 干净 Windows 11（建议同时覆盖 Windows 10 22H2）完成安装、首次环境配置、重启续配和真实游戏转换
- [ ] Android 真机安装并启动至少一个 KRKR 游戏；RPG Maker MV/MZ、Godot 至少各验证一个
- [ ] 运行中取消、关闭窗口“取消并退出”、取消后重跑、历史记录只写一条
- [ ] 覆盖安装、升级、降级拒绝、卸载、卸载后重新安装
- [ ] `Uninstall.exe` 不删除 WSL Ubuntu、游戏源文件、导出 APK 和 Linux 构建缓存
- [ ] 安装器和卸载器均使用可信代码签名证书签名并加时间戳
- [ ] `SHA256SUMS` 与实际发布资产一致；发布说明列出仍不支持的能力
- [ ] 发布资产只包含 `Setup.exe` 和 `SHA256SUMS`，不包含后端 ZIP、wheel、缓存或日志

## 2. 版本和构建

`desktop/VERSION` 是唯一版本源，格式为 `MAJOR.MINOR.PATCH[-prerelease]`。修改版本后必须同步 `desktop/RELEASE-NOTES.md`。

CI 构建：

```sh
python -m pip install 'Pillow>=10,<13'
python -m unittest discover -s desktop/tests -v
python desktop/build.py
```

需要签名的两阶段构建（在 Windows 或带签名服务的构建机执行）：

```sh
# 1. 产出可单独签名的 Uninstall.exe
python desktop/build.py --uninstaller-out out/Uninstall.exe

# 2. 用 signtool 签名卸载器
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
  /f certificate.pfx /p "$env:CERT_PASSWORD" out/Uninstall.exe

# 3. 用已签名的卸载器重新构建安装器
python desktop/build.py --uninstaller out/Uninstall.exe --out desktop/dist

# 4. 签名安装器
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
  /f certificate.pfx /p "$env:CERT_PASSWORD" desktop/dist/PC2Android-Studio-v*-win-x64-Setup.exe

# 5. 重新生成校验和（签名会改变文件哈希）
sha256sum desktop/dist/*.exe > desktop/dist/SHA256SUMS
```

签名后必须重新运行 `Setup.exe --version`，确认签名没有破坏 PE 资源或版本信息。证书、密码、时间戳服务和签名日志不得提交到仓库。

## 3. 发布

- 合并发布 PR 后，从 `main` 打 tag：`desktop-v<desktop/VERSION>`（前缀 `desktop-` 用于与仓库里程碑 tag 区分；工作流只响应 `desktop-v*`）。
- `.github/workflows/release.yml` 会校验 tag 与 VERSION 一致，构建并创建一个 **draft** release；不会自动发布。
- 维护者下载 draft 资产，在 Windows 上完成签名、复算哈希、更新 `SHA256SUMS`，再替换 draft 资产。
- 只有在发布门槛全部通过后才点击 Publish；rc 版本使用 pre-release。
- 发布后保留上一稳定版安装器和 `SHA256SUMS`，用于回滚。

## 4. 回滚

如果新版本出现阻断问题：

1. 将 GitHub Release 标记为 pre-release 或撤回，不要删除历史资产。
2. 在发布说明中指向上一稳定版和对应 SHA-256。
3. 不强制用户降级；安装器默认拒绝降级，明确需要时使用 `--force` 并提示备份历史。
4. 记录问题、影响范围和修复版本；不要在未验证的情况下重新发布同一版本号。

## 5. 自动化边界

仓库 CI 只做 Linux 构建、契约测试和 Windows 冒烟。WPF 交互、WSL2、Android 真机、代码签名和 SmartScreen 必须人工/独立环境验证；CI 绿灯不能替代这些结论。
