# 模拟器验收（L3）：CONFIG 音量区与 save/load 流程

适用：QLIE 游戏 + CrySirror 原生后端。L2 由 headless 探针完成（`run_probe.py`，判据见 D5/D8）；
本文件规定模拟器/真机侧的拾取步骤、截图清单与 runtime-evidence 绑定方法。模拟器截图只作 L3 佐证，
不替代 L2 `report.json` 的量化判据；黑帧统计以 L2 为准，截图仅作目视核对。

## 1. 基准与坐标换算

- 基准坐标来自 L2 输入轨道（`tests/engine_acceptance/tracks/` 与 `run_probe.py` 的轨道生成器），画布 **1280×720**。
- 模拟器横屏下 `adb shell input tap/swipe` 坐标与 `screencap` 像素一致（SKILL.md《模拟器验收》实测结论）。
- 换算到设备像素：`device_x = round(base_x × W / 1280)`，`device_y = round(base_y × H / 720)`，
  W×H 取 `adb shell wm size`（如 1920×1080 即 ×1.5）。
- 命中区小的按钮先截图放大核对中心；注入后 `adb logcat` 出现 `Dropping event ... pointers=[...]`
  说明坐标越界被 InputDispatcher 丢弃，需重新换算。
- 键盘导航优先：`adb shell input keyevent 22`（右）、`66`（Enter）等价于轨道的 `pressed: ["right"|"enter"]`。

### 1.1 探针字体钉住（L2 环境一致性）

`run_probe.py` 的 `probe_font()` 会为 headless 探针追加 `--font`（macOS `Hiragino Sans GB.ttc`、Linux `NotoSansCJK-Regular.ttc`、Windows `msyh.ttc`；超过 32 MiB 的字体被引擎拒绝故跳过；env `QLIE_PROBE_FONT` 可覆盖）。
原因：隔离 `--data-dir` 的干净状态下引擎以平台系统字体兜底，macOS 首选为不含简化字的日文字体；翻译文本缺字形会使引擎硬错退出（曾在线程高负载下偶发）。显式钉住中文字体与 Android 系统字库覆盖一致，并消除启动竞态导致的偶发红。若本机无候选中文字体，探针退回引擎默认（缺字时以 `has no glyph` 具名失败，安装中文字体或设置 env 即可）。

## 2. 准备

1. 打包：`python3 <skill-dir>/scripts/pc2android.py <game>` → `<name>-CrySirror.apk`（退出码 0 才算构建成功）。
2. 起模拟器（保留 Vulkan/Metal）：`-gpu host -no-window -no-audio -no-boot-anim -no-snapshot`，
   启动日志出现 `vulkan_mode_selected:host` 才有效（`-gpu auto`/`swiftshader` 为软渲染，不代表真机）。
3. `adb install -r <apk>`；`adb shell pm clear <pkg>`；`adb shell am start -n <pkg>/org.crysirror.player.MainActivity`；
   首次全屏系统提示点右上 X 关闭。
4. 到达标题画面后截 `emu-config-01-open` 前先核对：标题 LOGO 与按钮位置符合 1280×720 等比映射。

## 3. CONFIG 音量区拾取（对应 scenario `config-volume`）

轨道时序见 `tracks/title-config.json`（标题→右→右→Enter→滚动→逐行设值）：

| 步 | 动作（基准坐标） | 期望 | 截图 |
|---|---|---|---|
| 1 | 标题 `右 ×2 → Enter`（或 tap CONFIG 按钮） | 进入 CONFIG 列表 | emu-config-01-open.png |
| 2 | 按住滚动条轨道 `(1133, 420)` 至音量行入视口 | 列表滚动，音量条可见 | emu-config-02-scrolled.png |
| 3 | tap 全体音量条 70% 位置 `(843, 176)` | fill 宽度 ≈ 376×0.7 | emu-config-03-volume-70.png |
| 4 | tap 音楽 30% 位置 `(693, 221)` | fill 宽度 ≈ 376×0.3 | emu-config-04-volume-30.png |
| 5 | tap 効果音 100% 位置 `(954, 271)` | fill 满宽 376 | emu-config-05-volume-100.png |

拾取判据（与 L2 `probe_config_volume` 一致）：音量条 track 横跨 x=580..956（宽 376 基准像素），
行 y 依次 176/221/271；每行 fill 宽度 = 376 × 值/10（±2 基准像素，换算到设备后按比例放大容差）。
末尾行（object/76，y=361）停在 5/10，其右半为空白参考，用于确认空槽渲染。

## 4. save/load 流程拾取（对应 scenario `save-blocking` / `load-window` / `load-object-set`）

轨道时序见 `tracks/save.json` 与 `tracks/load.json`（均为 1280×720 基准，已在 headless 实测通过）。

### 4.1 存档（SAVE）

| 步 | 动作（基准坐标） | 期望 | 截图 |
|---|---|---|---|
| 1 | 标题 `Enter` 进游戏，等到对白与底部菜单栏出现 | 菜单栏含 CONFIG/SAVE/LOAD/Q-SAVE/Q-LOAD | emu-save-01-ingame.png |
| 2 | tap SAVE `(670, 680)` | 进入 SAVE 屏（No.1..No.6 槽位） | emu-save-02-save-screen.png |
| 3 | tap 槽位 No.1 `(660, 120)`；若弹覆盖确认再 tap はい `(510, 379)`（空槽实测直接写入，无对话框则跳过） | 存档落盘 | emu-save-03-saved.png |

判定：No.1 槽位出现缩略图与「New Arrivals」横幅、时间戳更新（headless 实测：`/tmp/qlie-saved.png`
形态；模拟器上同形态即通过）。存档阻塞时长以 L2 `save-blocking` 报告为准。

### 4.2 读档（LOAD）

不要 `pm clear`（会清掉刚存的档）；用 `adb shell am force-stop <pkg>` 再 `am start` 回到标题。

| 步 | 动作（基准坐标） | 期望 | 截图 |
|---|---|---|---|
| 1 | 标题 `右 ×1 → Enter` | 进入 LOAD 屏（标题 LOAD/読み込み，No.1 有缩略图） | emu-load-01-load-screen.png |
| 2 | tap 槽位 No.1 `(660, 120)` | 弹出「データをロードしますか？」确认框（はい `(510,379)` / いいえ `(778,379)`） | emu-load-02-confirm.png |
| 3 | tap はい `(510, 379)` | 转场读档（headless 实测确认后约 300 帧内进入场景） | emu-load-03-first-frame.png |
| 4 | 进入场景后等待稳定（≥2 秒） | 首句对白/背景与存档一致，素材完整 | emu-load-04-stable.png |

判定：
- 转场期间无长时间黑屏 → 目视佐证 L2 `load-window` 黑帧=0；
- 首帧对象/背景不缩水 → 目视佐证 L2 `load-object-set` restored ⊇ saved（L2 为量化主判据）。
- 模拟器截图间隔 ≥0.5s 无法覆盖黑帧统计，不以截图充黑帧证据（黑帧唯一判据在 L2）。

## 5. 截图清单（命名固定，截图不入库）

| 文件名 | 对应 L2 scenario | 判据 |
|---|---|---|
| emu-config-01-open.png | config-volume | CONFIG 屏渲染完整 |
| emu-config-02-scrolled.png | config-volume | 音量行入视口 |
| emu-config-03-volume-70.png | config-volume | 全体 fill ≈70% |
| emu-config-04-volume-30.png | config-volume | 音楽 fill ≈30% |
| emu-config-05-volume-100.png | config-volume | 効果音 fill=100% |
| emu-save-01-ingame.png | save-blocking | 对白与底部菜单栏可见 |
| emu-save-02-save-screen.png | save-blocking | SAVE 屏槽位完整 |
| emu-save-03-saved.png | save-blocking | No.1 缩略图+时间戳更新 |
| emu-load-01-load-screen.png | load-window/load-object-set | LOAD 屏槽位缩略图非空白 |
| emu-load-02-confirm.png | load-window | 确认框正常弹出 |
| emu-load-03-first-frame.png | load-window/load-object-set | 读档首帧无黑屏、素材完整 |
| emu-load-04-stable.png | load-object-set | 稳定后场景一致 |

另存 `adb logcat -d -b crash` 为空、main/system 无 `FATAL EXCEPTION` / `ANR in` 的日志片段。
截图与日志按 D7 不入库，归档路径由 Ω 台账指定。

## 6. 与 runtime-evidence 的衔接

L3 证据必须绑定"测的是哪个构建"：生成 manifest.tsv（source/artifact/installed 三行 SHA-256），
`artifact` 与 `installed` 的哈希相等即证明装机对象就是本次构建产物。

```bash
# 1) 引擎源码归档（必须是**实际参与构建的工作树**，不是 HEAD）
#    ensure_crysirror_source 把 QLIE 补丁就地写入工作树且不提交，
#    `git archive HEAD` 得到的是未含补丁的树，source 哈希会与所测 APK 脱钩。
SRC=~/.pc2android/crysirror
COPYFILE_DISABLE=1 tar --no-mac-metadata --exclude ./.git --exclude ./target \
  -C "$SRC" -cf /tmp/crysirror-src.tar .
tar -tf /tmp/crysirror-src.tar | grep -q 'crates/crysirror-qlie/src/adapter/save_state.rs' \
  || echo "source archive incomplete" >&2
git -C "$SRC" status --porcelain | head   # 非空符合预期：补丁就在工作树里

# 2) 取回设备上实际安装的 APK
adb shell pm path <pkg>                  # → package:/data/app/.../base.apk
adb pull /data/app/.../base.apk /tmp/installed.apk

# 3) 生成 manifest（exit 0 且 manifest.tsv 三行齐全才可作证据）
#    格式为三列无表头（role<TAB>path<TAB>sha256），可直接交
#    `validate.sh runtime-evidence <manifest.tsv>` 机判。
python3 tests/engine_acceptance/runtime_evidence.py \
  --source /tmp/crysirror-src.tar \
  --artifact <name>-CrySirror.apk \
  --installed /tmp/installed.apk \
  --out <证据目录>/manifest.tsv
```

- `missing file` 或 `artifact/installed sha256 mismatch` 均为具名 FAIL（exit 1，不写 manifest，
  并删除同路径的旧 manifest，避免上一轮证据残留）。
  出现即说明装机对象与构建产物不一致，先排查安装渠道再重跑。
- manifest.tsv 与第 5 节截图同目录归档；真机由用户装机执行同一流程（钩子清单在档）。
- 本工具只做哈希绑定，不采集设备信息；`--selftest` 用临时文件验证匹配 PASS / 不匹配 FAIL /
  缺文件 FAIL / 失败时清除旧 manifest 四态。
