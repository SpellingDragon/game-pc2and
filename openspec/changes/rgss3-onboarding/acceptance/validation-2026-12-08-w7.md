# 设备验证记录 — rgss3-onboarding W7（全量译文版）— 2026-12-08

## 目的与边界

- W7 = W5 之后的全量译文重建版：标准流水线（Hy-MT3-1.8B）主体 + 44 条
  `@display_name` 新源文现跑 + 2,497 条 30B 译文（30B 全量重跑被叫停前的
  遗留产物；用户 2026-12-08 裁定「30B 缺陷升级不是标准流程，先不处理」，
  本记录后未再运行任何 30B 工序）。
- 用户 2026-12-08 裁定：179 条未译与图片文字按「已知缺口」接受，本次工作
  重心在引擎移植，不在翻译质量。
- 验收范围按 owner 裁定三面：控制面、菜单面、翻译；游玩跨一个场景即止。

## 构建与来源

- APK：`/Users/pengweiye/.pc2android/rgss3-out-w7/Celes-Rgss3.apk`（581,404,311 B）
- 包名 `com.p2a.rgss3.celes`；fork pin 同 W5（`88d16d3f`，内容指纹 `7c5c3c79…`）
- `applied=41487 drift=0`；字体注入成功（APK 内 `Fonts/VL-Gothic-Regular.ttf`
  8,331,336 B，对表内 2,609 码位 0 缺）；fontSub `VL Gothic>Noto Sans SC`
- 作弊（数据层）：价格取负 248、经验高位 109

## 三层 SHA-256 绑定（runtime-evidence）

| 层 | 对象 | SHA-256 |
|---|---|---|
| source | `Game.rgss3a`（340,204,987 B） | `cb01be8ab06a240009829599346235dcef5c1ff572cf1c5ae73500098880f04a` |
| source | `Game.ini`（112 B） | `6060e748e69051430713b4acefd88e7d34d56d16b056c1addb3019d64dcf5c58` |
| artifact | `Celes-Rgss3.apk` | `54553ec069ed3ed5b951dfa5fd2f431e1127f426bee76f582e339cdd4be0208c` |
| installed | emulator-5554 `base.apk` | `54553ec069ed3ed5b951dfa5fd2f431e1127f426bee76f582e339cdd4be0208c` |

`matched = true`；manifest：`runtime-evidence-2026-12-08-w7.json`（同目录）。

## 翻译验收（V9 口径：渲染 + 落位抽检）

| 点 | 证据 | 结果 |
|---|---|---|
| 标题菜单 | `evidence/w7-title.png` | 中文：从头开始/后续开始/音量设定/结束，无豆腐 |
| 场景对话/旁白 | `evidence/w7-map-arrive2.png`、`w7-move1.png`、`w7-transfer2.png` | 中文旁白，术语正确（萨哈兰特/安公国/埃尔塞翁） |
| 选项框 | `evidence/w7-volume-panel.png` | 「要看看开场动画吗？好的/不」中文 |
| 地名横幅（display_name，本版新增） | 数据层证据：APK 内归档抽取——`安公国－纳塔吉亚王国 边境附近`、`冒险者公会`、`纳塔吉亚大墙前的城镇`、`萨哈兰特－安公国边境` 等 12/95 条抽检全中文 | 注入确认（转移已发生，截图窗口未捕到横幅文本） |
| 字体 | APK 内字体对表 2,609 码位 0 缺；实机全部截图无 tofu | 通过 |

## 控制面 / 菜单面（本轮实测 + 前轮继承）

| 项 | 本轮结果 |
|---|---|
| 方向移动/跨场景 | 通过：海边 → 关卡城镇转移（`w7-transfer3.png`） |
| C 确认 | 通过（菜单进入、对话推进） |
| B 菜单 | 序章地图菜单被剧情禁用（135[0]），沿用前轮「不可达」记录 |
| X 回溯 / L / R 翻页 | 本轮序章消息履历为空，未复现可见变化（输入链路与 W4/W5 同一布局、引擎零变更；前轮已验证 X 开关与 L/R 3/3→2/3→3/3）——如实记录「本轮未复验（空履历）」 |
| 音量设定 | 本轮未进入面板（光标导航未生效两次）；前轮 W5 已验落盘与重启读回（02.5 修复后 85→80→重启 80）；面板文字来自脚本字面量（按设计不抽取，仍日文，已知边界） |
| 存/读档 | 不可达（剧情锁 + 全作无存档点），按 owner 裁定记录不推进 |

## 已知缺口（owner 2026-12-08 接受）

- 179 条源文（365 单元，0.9%）1.8B 真失败回退日文原文（流水线 unresolved 语义）。
- 开场 `op_1..5.jpg` 图片文字不译（素材边界，同 logo）；另 1 条半译含韩文
  残留源文（7 单元）已按 unresolved 清空回退原文。
- 脚本字面量（音量设定界面等）不在抽取范围（契约边界）。
- 语言门盲区记录：门只查假名，韩文等非目标语言输出不拦（本轮发现 1 条，
  已手工回退；门扩展待裁定）。

## 事故与恢复

- 2026-12-08 17:0x `/tmp/celes-src`、`/tmp/rgss3-out-w6` 被外部进程清理
  （磁盘空闲 37→100 GB，非我方动作）：W6 APK 与全量译文表丢失。已从
  `~/Downloads/聖女セレス-白濁の国と渇きの大地-.7z` 重新解包、以 1.8B cache
  （`~/.pc2android/hymt3/cache/…7cf749810680.json`）恢复主体译文；W7 产物
  与 checkpoint 改放 `~/.pc2android/`。
- 两次并发构建交错写同一 out 目录导致一次废弃构建（字体未注入），已废弃
  并以单实例重建（本记录绑定重建产物）。

## 复跑命令

```
python3 tools/rgss3_runtime_evidence.py \
  --source "/tmp/celes-src/聖女セレス-白濁の国と渇きの大地-" \
  --artifact /Users/pengweiye/.pc2android/rgss3-out-w7/Celes-Rgss3.apk \
  --serial emulator-5554 \
  --json openspec/changes/rgss3-onboarding/acceptance/runtime-evidence-2026-12-08-w7.json
adb install -r /Users/pengweiye/.pc2android/rgss3-out-w7/Celes-Rgss3.apk
```
