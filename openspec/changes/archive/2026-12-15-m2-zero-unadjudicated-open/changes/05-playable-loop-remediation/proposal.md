# Proposal: 05-playable-loop-remediation

## Why

M2-05 M1 未闭环引擎修复（用户扩域裁决）：对 M1 未正确可玩闭环的引擎在 M2 一并修复：Bishop Game 场景黑屏与缺口、SRPG 渲染、Artemis 双推进与夜间异常、QLIE 长时/存档 panic；WillPlus 输入口径复核

## What Changes

- `05.1`：修复 Bishop Game 场景黑屏：从数据还原并绘制场景背景/立绘等图像素材，使游玩画面不再只有黑底文字
- `05.2`：闭合 Bishop 可玩缺口：标题/游戏内存读档菜单项、设置、回溯/自动/跳过/回标题等 13 项具名缺口逐项实现或按实证转 absent
- `05.3`：对齐 SRPG Studio 渲染修复：真实图片 provider、场景背景、UI selector 与地图绘制落地到 M2 引擎树，实机帧确认非黑屏
- `05.4`：修复七人（Artemis）每次按压抬起连续过两条对白的双推进：同一物理按压仅消耗一次 `@` 点击等待（跨帧去重）
- `05.5`：定位并修复七人（Artemis）游玩到夜间场景的异常卡死：以异常原文定位根因（未实现 Route/handler 或布局/资源错误）并修复，重过夜场景
- `05.6`：按正确可玩闭环口径复核 Artemis 16 项具名 gap：可实现的实现（存读/菜单/回溯/自动/跳过/回标题/choice/page/transition/modal），原游戏确无者转 absent
- `05.7`：定位并修复 QLIE 长时游玩或进入存档界面的 native session panic（内存泄漏或内存访问冲突）：复现取证抓 panic 栈/内存曲线，修复后长跑与存读回归
- `05.8`：复核 WillPlus 指针驱动标题/菜单口径：明确指针点击路径的真实可玩证据并修正交付 harness 步骤口径

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：各引擎适配器修复 + 真机复现/回归证据；runtime-evidence 重绑
- 禁止：禁止以具名 gap/黑屏未渲染作为通过；禁止跳过真机复现只用静态单测宣称可玩
