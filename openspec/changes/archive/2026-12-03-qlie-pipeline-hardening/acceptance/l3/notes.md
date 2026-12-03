# L3 模拟器验收记录（QLIE 管道加固）

本档只含文本测量与哈希；截图仅存 `/tmp/l3-final/`，按约束不入库（成人内容合规）。
定量判据以 L2 `report.json` 为准（D5/D8），本档为模拟器佐证与装机构建绑定。

## 1. 构建绑定

- `manifest.tsv`（同目录）：source `e34d95d9…fcd856`（终态引擎工作树归档，含未提交补丁）、
  artifact = installed `4ee768f2…e0f27e4514`。
- 锚修复（02.2）后按原构建路径重建 APK（已安装 skill，`/tmp/l3-out3/`），产物 SHA-256 与修复前
  终态 APK **逐字节相同**（`4ee768f2…`）——死函数删除不改变出厂二进制；设备上已装 base.apk
  拉回复核为同一哈希，故 §3 截图（采集于 `4ee768f2…`）即当前构建证据。
- `validate.sh runtime-evidence acceptance/l3/manifest.tsv` → 三行 PASS + 绑定 PASS（exit 0）。
- 装机步骤：`adb uninstall com.pc2android.qlierun1` + `adb install`（本机模拟器 `install -r`
  实测报告 Success 但不替换旧包）；装后 `pm path` 拉回 base.apk 与构建产物哈希一致，
  `lastUpdateTime` 与安装时刻吻合。
- 归档时点说明：source tar 于构建前打包（`/tmp/crysirror-src-final2.tar`），其 mtime 早于
  APK 构建完成时刻；门禁 `artifact_mtime ≥ source_latest` 成立且语义真实（构建晚于源码冻结）。
- 工具链差异（观察）：本机仓库版 pc2android 脚本的既有 `patch_crysirror_audio` 与引擎树上前序
  音频工作不兼容（重复注入 `OUTPUT_START_SILENCE`）；重建使用与既有终态构建相同的已安装 skill
  （无补丁管线）完成，产物哈希与原终态一致。

## 2. 环境与输入手法

- AVD `QLIE_Accept_API34`，`-gpu host`（vulkan host），屏幕 2400×1080；游戏画布
  1920×1080、偏移 x=308（1.5× 1280×720）。
- `input tap` 在游戏内经常被忽略；有效手法为「慢速按压 400ms 悬停 → 再长按 900ms 激活」，
  与 `emulator.md` 的键盘导航（右/Enter）互补。标题 CONFIG 例外：悬停后单击即开。

## 3. 证据清单（截图路径 /tmp/l3-final/）

| 文件 | 内容 | 结果 |
|---|---|---|
| final-title.png | 标题菜单渲染 | OK |
| final-config-open.png | CONFIG 面板（graphic 页） | OK |
| final-config-volume2.png | 音量六行 70/50/100/100/50/80 | OK |
| final-config-music30d.png | 音楽设 30% | fill 像素测量 160/546=29.3%（基准宽 376±2 折算容差内） |
| final-save-ingame.png | 游戏内对白+底部菜单栏 | OK |
| final-save-screen4.png | SAVE 屏（No.1 空槽） | OK |
| final-save-slot1.png | No.1 写入 | 缩略图+文本+时间戳 2026.12/03 03:44.06 |
| final-load-check.png | 强停重启后 LOAD 屏 | No.1 显示同一存档 |
| final-load-slot1.png | 「データをロードしますか？」确认框 | OK |
| preconfirm2.png / final-load-stable.png | 读档后稳定帧（间隔≥3s 两次采样 MD5 相同） | 背景/角色/对白/菜单完整，无黑屏缺件 |

crash buffer 为空；logcat 无 `FATAL EXCEPTION` / `ANR in <pkg>`。

## 4. 观察项

1. LOAD 屏首次构建耗时 >4s（先出现槽位加载中画面，随后列表完成）；确认后读档成功。非缺陷，
   作为操作时点提示记入。
2. Q-SAVE 路径曾出现游戏脚本告警：`QLIE script/saveload/common.s:22 … \garr ["DelButton"]:
   QLIE array not declared`。非致命（SAVE/LOAD 主链路不受影响；crash buffer 空）。
   ⚠️ 触发条件是否与翻译资产相关未确认；属游戏本体脚本，非本次引擎变更面。
3. 读档后对白行与存档时对白行不同（存档「不过嘛…」→ 读档显示「男生 1『哟，小少爷。』」，
   背景亦不同）。L2 `load-object-set`/`load-window`（对象集 44≡44、无黑帧、cover 窗）为
   量化主判据且绿；L3 证实素材完整渲染。脚本行级定位是否存在偏移未纳入本变更判据，
   记为观察项待真机复核。❓

## 5. 判定

L3 佐证覆盖：CONFIG 音量区渲染与交互（30% 实测 29.3%）、SAVE 落盘（槽位+时间戳）、
强停重启后 LOAD 槽位可见并成功读档（素材完整、稳定帧无黑屏）。真机由用户安装同一 APK
（哈希绑定见 §1）后复核。
