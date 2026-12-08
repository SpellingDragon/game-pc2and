# 设备验证记录 — Celes W5 构建（翻译版）— 2026-12-08

## 目的与边界

- 范围按 owner 2026-12-08 裁定（`AGENTS.md`、`skills/pc2android/README.md`「验收与证据」）：
  只验控制面、菜单面与翻译；游玩跨过一个场景即止；被剧情锁定的菜单项记「不可达」，
  不为解锁推进游玩；作弊（`--cheat`）不验。
- 接续 `validation-2026-12-08.md`（预置构建骨架记录）的「待 W4」项。

## 构建与来源

| 层 | 对象 | SHA-256 |
|---|---|---|
| source | `Game.rgss3a`（340,204,987 B） | `cb01be8ab06a240009829599346235dcef5c1ff572cf1c5ae73500098880f04a` |
| source | `Game.ini`（112 B） | `6060e748e69051430713b4acefd88e7d34d56d16b056c1addb3019d64dcf5c58` |
| artifact | `/tmp/rgss3-out-w5/Celes-Rgss3.apk`（581,656,262 B） | `3ad9e40f83bebeab636376524fcc78d0cbdcf6f420d2e9649ee29a2d054b8767` |
| installed | emulator-5554 `base.apk`（`com.p2a.rgss3.celes`） | `3ad9e40f83bebeab636376524fcc78d0cbdcf6f420d2e9649ee29a2d054b8767` |

- manifest：`acceptance/runtime-evidence-2026-12-08-w5.json`（mode=full，`matched=true`，
  生成于 2026-12-08T12:58:01+0800）。复跑：

```
python3 tools/rgss3_runtime_evidence.py \
  --source "/tmp/celes-src/聖女セレス-白濁の国と渇きの大地-" \
  --artifact /tmp/rgss3-out-w5/Celes-Rgss3.apk \
  --serial emulator-5554 --json /tmp/rgss3-w5-evidence.json
```

- 构建日志 `/tmp/rgss3-w5-build.log`：`rgss3 translation: route=workbook applied=562 drift=0 files=1`；
  `rgss3 fontSub: VL Gothic>Noto Sans SC`；`Cheat: rgss3 prices negated 248, exp boosted 109`（未验）。
- fork pin `88d16d3f`（脏树：`PresetInstaller.java`、`LauncherActivity` 预置分支、
  `win32api.rb` INI 读写、`font.cpp` fontSub、`TouchLayout` 等未提交改动）。
- 前序构建 W4：`/tmp/rgss3-out-w4/Celes-Rgss3.apk` sha256
  `9c568b43608ca33fd20ba70ff242576cec93569c6f36b57053416728cf6324b5`（已被 W5 覆盖安装；
  W4 与 W5 仅差 `win32api.rb` 的 INI 读取修复，译文/字体/语言门配置相同）。
- 截图证据：`/tmp/rgss3-out-w5/evidence/`（21 张，`SHASUMS.txt`；游戏画面不入仓库）。

## 控制面（键位表：fork `TouchLayout.genericDefault` + mkxp-z 默认绑定）

| 屏上键 | 键码 → RGSS | 实机结果 | 证据 |
|---|---|---|---|
| 方向键 | DPAD → Up/Down/Left/Right | 通过：地图四向移动（约 4 格/秒）、菜单光标移动 | `w5-title-cursor-*.png`；行走位移 212px≈2.9 格/0.6s |
| C | Space → C | 通过：对话推进、守卫对话、菜单确定 | `w4-map022-gate-guard.png` |
| B | X → B | 通过：音量设置内返回标题（与标题画面逐像素一致）；选择窗（はい/いいえ）不支持取消，属游戏脚本语义 | `w5-b-cancel-back-to-title.png` |
| A / SHIFT | LShift → A | 未自动化：功能为疾跑（`Game_Player#dash?` 读 `Input.press?(:A)`），须 A＋方向双指同按；`adb input` 每次注入均为独立手势、后注入者取消前者，无法构造。单按无独立可见效果。**留真机手指验证** | 多指注入诊断 `ff-1..5`：按住 A 时第二指不触发移动 |
| X | A → X | 通过：消息回溯窗开关（W4 构建，`142*.rb` K4=[:X]） | `w4-backlog-open-x.png` |
| L / R | Q/W → L/R | 通过：回溯窗翻页 3/3→2/3→3/3（`Window_Selectable` 分页） | `w4-backlog-lr-paging-3-2-3.png` |
| Y | S → Y | 无可见变化：本作脚本未绑定 `:Y`（0 处引用），符合预期 | `ctl-Y.png` diff 0 |
| Z | D → Z | 无可见变化：仅战斗内切换目标窗（`134*.rb`），验收点位不可达 | `ctl-Z.png` diff 0 |
| CTRL / ALT | LCtrl/LAlt → mkxp-z 修饰键 | 无可见变化：核心无消费方、本作脚本未用，符合预期 | `ctl-CTRL.png`/`ctl-ALT.png` diff 0 |
| ≡（宿主悬浮钮） | — | 通过：打开 Game menu 抽屉（Resume/Hide gamepad/Edit touch controls/Mouse mode/Show FPS），Resume 复原 | `w4-host-drawer-menu.png` |

## 菜单面

| 项 | 结果 | 证据 |
|---|---|---|
| 标题菜单导航 | 通过：はじめから→つづきから→音量設定→終わる，方向键移动光标 | `w5-title-cursor-*.png` |
| 音量設定：改值 | 通过：← 使 BGM 85→80 | `w5-volume-changed-80.png` |
| 音量設定：退出保存 | 通过：決定（C）与 B 两条退出路径均触发 `terminate` 写 `Game.ini` | 设备 `Game.ini`：`[AudioVol] BGM=80`，cp932 标题行原样 |
| 音量設定：重启读回 | **通过（W5）**：force-stop 重启后显示 80 | `w5-green-volume-reload-after-restart-80.png` |
| つづきから | 不可选（无存档）：按压无任何变化 | `w5-title-continue-c-no-effect.png` |
| オープニングを見ますか？ | 是/否选择窗：否→跳过开场直入地图控制；是→开场旁白 | `w5-skip-opening-map-control.png` |
| 地图菜单（アイテム/スキル/セーブ…） | **不可达**：序章地图被剧情禁用（事件命令 135[0]，`$game_system.menu_disabled`；Map003 `EV154` autorun、Map011 等）；首个 135[1] 在 Map023 `EV6`（驻所简报剧情末尾）。按裁定不为解锁推进游玩 | 静态证据：`Game.rgss3a` 事件命令扫描（135 禁用：Map003/011/141/184/190；启用：Map023/127/142/208） |
| 存档 / 读档 | **不可达**：全作无存档点事件（命令 353 为 0）且无自动存档，存读档仅经被锁定的地图菜单 | 同上 |
| 快存/快读、自动、跳过、回标题 | 不可达：本作为 RPG Maker VX Ace 默认菜单形态，无此类菜单项 | — |

## 翻译

| 项 | 结果 | 证据 |
|---|---|---|
| 场景文本渲染 | 通过：说话人「安公国边境守卫」与台词「再靠近城门，我们将不惜动用武力！」中文完整（Noto Sans SC，无豆腐；门/们/动/卫/边） | `w5-zh-speaker-render.png`（W5）；`w4-zh-dialogue-line.png`（W4） |
| 译文注入产物 | 通过：表内 562 条非空译文去重 154 条，全部存在于重打包档案的 76 个数据文件 | 产物解析核对（`/tmp/rgss3-out-w4/.rgss3-work`，W5 日志同 applied=562 drift=0） |
| 标题文案 | 未落位：标题 Logo 为图片；菜单 はじめから/つづきから/終わる（System#30–32）译文为空；音量設定为脚本字面量（管线不抽取） | `w5-title-cursor-hajime.png` |
| 菜单文案 | 未落位：System.rvdata2 0/43（アイテム/スキル/セーブ 等） | 表统计 |
| 场景文本落位 | 未落位（覆盖缺口）：实机所遇日文句在表内均为空译文——Map003#373–375（……まずは門を確認しに行きましょう）、Map022#14/#19（ご要望は、治安維持部隊の詰め所までどうぞ）、Map023#3/#98（簡報劇情）、六芒星踩踏文本 | `w4-cutscene-jp-untranslated.png`、`w4-hexagram-touch-message.png`、`w5-opening-jp-narration.png` |

译文覆盖（构建用表 `Celes.table.tsv`，41,757 单元 / 去重原文 20,514）：

| 范围 | 单元 | 已译 |
|---|---|---|
| 全表 | 41,757 | 562（1.35%） |
| System（菜单/术语） | 43 | 0 |
| CommonEvents | 4,306 | 0 |
| DB（Actors…Enemies） | 1,340 | 0 |
| 序章与序盘地图（Map034/001/021/022/023/003/011） | 3,038 | 102 |

## 游玩深度

跨场景通过：标题 → 开场（Map034）→ 国境（Map001/021）→ ナタジア大壁前の町（Map003）→
ナタジア大壁前（Map022，与守卫对话）→ 驻所内简报剧情（Map023）。

## 新发现的问题

1. **Win32API INI 兼容层读回缺陷（已修，叶 02.5）**
   - 场景：音量设置改 BGM=85 退出（落盘成功）→ force-stop 重启 → 音量设置显示 100（W4 实测，
     `w4-red-volume-reload-shows-100.png`）。
   - 根源：fork `patches/win32api.rb` 的 `ini_value` 用 `File.read().force_encoding("UTF-8")`
     后做正则；游戏 `Game.ini` 的 `Title=` 行为 cp932 字节（非法 UTF-8），匹配抛
     `ArgumentError: invalid byte sequence in UTF-8`，被 `rescue StandardError` 吞成空表 →
     `GetPrivateProfileInt` 回落默认 100（本机 Ruby 对设备文件复现一致）。
   - 影响范围：所有经该兼容层读取含非 UTF-8 字节 INI 的游戏（日文 RPG Maker 常态）；
     写入路径不受影响。
   - 修复：改为 `File.binread(path).force_encoding("ASCII-8BIT")` 二进制安全读。
   - 锚：`tests/test_rgss3_device.py` 02.5 四锚——基线红（读回 100/`3:100`/写后读回非新值）
     → 修复后全绿；负锚（缺键/缺文件返回默认值）保持。W5 实机：85 读回 → 改 80 → 重启读回 80。
   - 替代方案（未采用）：在管线侧把 `Game.ini` 转成 UTF-8——会改写源文件的编码与字节，
     违反原样暂存与字节保真，且其他 Win32API INI 调用方仍会踩同一问题。
2. **译文覆盖缺口（未决，待 owner 决策）**：workbook 仅覆盖 1.35%，标题/菜单与绝大多数
   场景文本仍为日文；按「标题、菜单文案与场景内文本各抽一处，译文落位」的口径，
   本构建翻译面不通过，不满足交付门槛，只作内部验证件。
3. **地名横幅不在抽取范围**：地图名（`RPG::Map @display_name`，如「ナタジア大壁前の町」）
   未被 `rgss3_localization.extract_units` 抽取（design D1 只列事件命令 401/405/402/102），
   补全 workbook 后横幅仍为日文。建议：在地图单元末尾追加 `display_name`（保持既有
   `#<序号>` 键稳定），属契约变更，待裁定。
4. **脚本字面量不译**：`音量設定` 及其帮助文本来自 `Scripts.rvdata2` 字面量，管线按设计不抽取。
5. **疾跑键未自动化**：见控制面 A/SHIFT 行，留真机手指验证。

## 勘误（只附不改写）

- 叶 01.2 行「音量读写往返持久」与 `validation-2026-12-08.md` 的 V6 行「音量菜单写外部
  `Game.ini`：BGM=85」只验证了落盘与同进程读，未验证重启读回；重启读回在 W4 上实为失败
  （见上「新发现的问题」1）。
- `validation-2026-12-08.md`「待 W4」中的 V7（只读目录存档失败路径）与 V3/V4（存档/读档）
  按新裁定归「不可达」，不再列入验收路径。

## 结论

- 控制面：通过（A/SHIFT 疾跑待真机手指验证）。
- 菜单面：标题菜单与音量设置通过；地图菜单、存/读档不可达（剧情锁定），具名记缺口。
- 翻译：渲染与注入通过；覆盖 1.35%，标题/菜单文案与多数场景文本译文未落位——**不通过**。
- 游玩：跨场景通过。
- 判定：W5 构建为内部验证件，不进入交付目录、不对外发布（`skills/pc2android/README.md`
  交付门槛）。阻塞项＝译文覆盖；次要项＝横幅抽取范围（待裁定）。

## 复跑命令

```
python3 -m unittest tests.test_rgss3_device -k win32api_ini -v
PC2A_DEVICE_TEST=1 PC2A_RGSS3_APK=/tmp/rgss3-out-w5/Celes-Rgss3.apk \
  python3 -m unittest tests.test_rgss3_acceptance -v
```
