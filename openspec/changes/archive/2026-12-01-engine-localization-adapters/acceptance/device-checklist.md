# 实机验收钩子清单（当前不实跑，语料就绪后执行）

用户裁定：无游戏语料，不强制实机验证；本清单为 F3「实机钩子在档」凭据。执行时另按 skill《模拟器验收》节起模拟器（`-gpu host` 保留 Vulkan），并在 `acceptance/runtime-evidence.tsv` 登记 source/artifact/installed 的 SHA-256 后跑 `validate.sh runtime-evidence`（✗R40）。

## 每引擎通用链路（标题 → 首场景 → 存读档）

1. `adb install -r <apk>`；`adb shell pm clear <pkg>`；`am start -n <pkg>/org.crysirror.player.MainActivity`。
2. 截标题；进入游戏，等加载/淡入后截首句中文对白；点对白框翻下一句。
3. 打开游戏内 CONFIG 确认渲染；RETURN 回到对白。
4. SAVE → 写档 → LOAD → 读档恢复一致。
5. `adb logcat -d -b crash` 为空；main/system 无 `FATAL EXCEPTION`/`ANR in`；topResumedActivity 为宿主 Activity。
6. 截图留档不入库；`adb emu kill`。

## 引擎专项核对

| 引擎 | 专项 |
|---|---|
| krkr | 覆盖 XP3 挂载生效（译文可见），.ks 多行与控制码排版正常 |
| reallive | GBK 译文渲染无乱码；跳转/选项流程与原文一致；字体缺字核对 |
| malie | 覆盖 pack 生效；条目头/索引无解析告警 |
| siglus | Scene 覆盖生效；UTF-16LE 文本渲染正常 |

## 静态→实机的衔接判据

静态交叉读探针（CrySirror reader）exit 0 仅代表格式可解析；实机发现的字体/排版问题按新问题立案，不回改已冻结锚。
