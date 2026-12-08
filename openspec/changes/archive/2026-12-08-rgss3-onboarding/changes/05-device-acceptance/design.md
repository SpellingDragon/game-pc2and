# Design: 05-device-acceptance

符号见 SKILL §〇。静态决策（D 表）。

## D1 验收矩阵

| # | 路径 | 判定 |
|---|---|---|
| V1 | 安装 → 启动 → 标题（直入） | 截图 + 日志无错误 |
| V2 | 新游戏 → 开场 → 跨过一个场景（地图/场景切换） | 游玩深度到此为止（owner 2026-12-08 裁定） |
| V3 | 地图菜单 → 存档 | 不可达：序章地图菜单被剧情禁用（事件命令 135[0]），首个 135[1] 在 Map023 简报剧情末尾；不为解锁推进游玩 |
| V4 | 读档 → 场景恢复 | 不可达：全作无存档点（命令 353 为 0）且无自动存档，存读档仅经被锁定的地图菜单 |
| V5 | 控制面：每映射键各操作一次（方向/确认/取消/X 回溯/L-R 翻页；Y/Z/CTRL/ALT 记无绑定；疾跑 A＋方向须双指） | 画面可见变化或具名记录 |
| V6 | 音量设置：落盘 `Game.ini` 且重启读回一致（读回缺陷修复见 02.5） | 有声判定留真机 |
| V7 | 失败路径：只读目录存档拒绝提示 | 不在验收路径（存读档不可达），不验 |
| V8 | GPL 合规：licenses 与源码入口 | 随包存在 |
| V9 | 作弊与翻译管线 | 作弊不验（owner 2026-12-08）；翻译＝中文渲染＋译文落位抽检（标题/菜单/场景各一处） |

## D2 证据

- `runtime-evidence` manifest：source（引擎 pin）、artifact（APK sha256）、installed
  （设备安装包 sha256）三者一致；截图与 logcat 片段入验收记录。
- 桌面证据仅作开发辅助，⊘ 计入 V1-V8。

## D3 文档

- `skills/pc2android/README.md` 质量契约同步（rgss3 互动路径门）。
- `openspec/changes/rgss3-onboarding/acceptance/validation-<日期>-<构建>.md`：设备记录
  （构建 sha 绑定；manifest 入库副本 `runtime-evidence-<日期>-<构建>.json` 同目录）。
  （原定 `docs/validation/rgss3-<title>-<date>.md` 与 `test_acceptance_docs` 的检索目录
  不一致，2026-12-08 对齐为验收目录单一真相。）
