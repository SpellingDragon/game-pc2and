# 设备验证记录 — rgss3-onboarding 05 准备（V1-V8 骨架）— 2026-12-08

## 目的与边界

- 05 域 W4 全量验收的准备件：真机验收骨架（`tests/test_rgss3_acceptance.py` V1-V8）
  与 runtime-evidence 采集器（`tools/rgss3_runtime_evidence.py`）落地。
- 本记录只覆盖 2026-12-08 已获设备证据（预置构建，非 04 翻译版）；
  **04 翻译版复验待 W4**：04 域产物入包后须重装并重跑下述全部命令，installed 层重测重填。
- 桌面证据不计入 V1-V8（05 design D2）。

## 构建与来源

- 预置 APK：`/tmp/rgss3-out/Celes-Rgss3.apk`（576,924,449 B），
  包名 `com.p2a.rgss3.celes`；assets 含 `game.preset.json`、`game.manifest.sha256`、
  `licenses/GPL-3.0.txt`、`licenses/SOURCE.txt`（fork pin `88d16d3f`）。
- 源游戏：`/tmp/celes-src/聖女セレス-白濁の国と渇きの大地-/`。

## 三层 SHA-256 绑定（runtime-evidence）

| 层 | 对象 | SHA-256 |
|---|---|---|
| source | `Game.rgss3a`（340,204,987 B） | `cb01be8ab06a240009829599346235dcef5c1ff572cf1c5ae73500098880f04a` |
| source | `Game.ini`（112 B） | `6060e748e69051430713b4acefd88e7d34d56d16b056c1addb3019d64dcf5c58` |
| artifact | `Celes-Rgss3.apk` | `fca52f222afdfcfbd84e777b1f752ac029ca8cb62e7a4c580adcaaeb923d8427` |
| installed | emulator-5554 `base.apk`（`/data/app/~~P6bnVicEe5h82hhsLlu0BA==/com.p2a.rgss3.celes-bs-mIpPG6D-nxii_BZU0Fg==/base.apk`） | `fca52f222afdfcfbd84e777b1f752ac029ca8cb62e7a4c580adcaaeb923d8427`（本次实测填；04 翻译版重装后重测重填） |

`matched = true`（artifact == installed）；manifest：`/tmp/rgss3-evidence.json`
（生成于 2026-12-08T00:53:23+0800）。复跑：

```
python3 tools/rgss3_runtime_evidence.py \
  --source "/tmp/celes-src/聖女セレス-白濁の国と渇きの大地-" \
  --artifact /tmp/rgss3-out/Celes-Rgss3.apk \
  --serial emulator-5554 --json /tmp/rgss3-evidence.json
```

## 已获设备证据（emulator-5554，预置构建）

| 项 | 证据 |
|---|---|
| V1 安装 | `adb install -r` Success；`pm path` 有 `package:` |
| V2 启动 | 预置直入 `MainActivity`（跳过库界面），mCurrentFocus 实测 |
| V3 标题 | 标题画面截图 `/tmp/preset-title.png`（视觉判定属 05 手验） |
| V4 外部目录 | `/sdcard/Android/data/com.p2a.rgss3.celes/files/game/` 展开（Game.ini/Game.rgss3a/Audio/Fonts/PublicData/mkxp.json） |
| V5 触摸 | 触摸确认键可达「オープニングを見ますか？」（visual 手验，2026-12-07 记录）；骨架仅断言触摸后进程存活 |
| V6 音量 | 音量菜单写外部 `Game.ini`：`[AudioVol] BGM=85`（其余 100） |
| V7 GPL | APK `assets/licenses/GPL-3.0.txt` 与 `SOURCE.txt` 随包 |
| V8 源码入口 | `SOURCE.txt` 含 fork pin `88d16d3f` 行 |

## V1-V8 骨架 → 用例映射

| # | 用例（`tests/test_rgss3_acceptance.py`） | 门控 |
|---|---|---|
| V1 | `test_v1_installed_package` | PC2A_DEVICE_TEST 三态 |
| V2 | `test_v2_preset_launch_skips_library` | 同上 |
| V3 | `test_v3_title_frame_nonempty`（截图非空；视觉属手验） | 同上 |
| V4 | `test_v4_external_game_dir` | 同上 |
| V5 | `test_touch_polish`（正）/ `test_default_keymap_missing`（负） | 设备 / 本地 |
| V6 | `test_audio_bgm_se`（正）/ `test_silent_volume_zero`（负） | 设备 / 本地 |
| V7/V8 | `test_acceptance_docs`（正）/ `test_gpl_entry_missing`（负） | 本地读交付 APK |
| 直译锚 | `test_device_full_path`（正，05.1）/ `test_desktop_only_evidence`（负，保持红） | 现有语义不动 |

## 复跑命令

```
python3 -m py_compile tools/rgss3_runtime_evidence.py tests/test_rgss3_acceptance.py
PC2A_DEVICE_TEST=1 python3 -m unittest tests/test_rgss3_acceptance.py -v
```

## 待 W4

- 04 翻译版入包后重装，重跑 V1-V8 与三层绑定；installed 以重装后 `pm path` 实测重填。
- V3/V5 的视觉手验（标题画面、开场询问截图）与 05 design V7 只读目录存档失败路径
  尚未自动化，按 05 手验清单执行。

## 勘误（2026-12-08 追记，原文不改）

- 上表 V6 行只验证了落盘与同进程读，未验证重启读回；W4 构建实测重启后音量设置
  显示 100（cp932 INI 读取缺陷，修复见叶 02.5，W5 实机读回一致）。后续记录见
  `validation-2026-12-08-w5.md`。
- 「待 W4」中的 V3/V4（存档/读档）与 V7（只读目录存档失败路径）按 owner 2026-12-08
  裁定归「不可达／不在验收路径」。
