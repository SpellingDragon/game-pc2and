# P2A Android 宿主诊断（只读）

## 1 srpgstudio：层级无文本、无 SurfaceView
复跑：`adb -s emulator-5554 shell logcat -d -v time | grep -E 'WCT|START u0'`；`dumpsys window windows`。
- 05:11:32.992 `START ...cmp=com.p2a.chinai/org.crysirror.player.MainActivity`（uid 2000）→ 05:11:33.054 `Task{...#11 ...srpgstudio} m=TO_BACK`；05:12:33.030 `TO_FRONT`；05:12:44.842 同包再 START → 05:12:44.882 再 `TO_BACK`。
- srpgstudio 窗口 `mViewVisibility=0x8 mHasSurface=false isVisible=false`。
- 现前台 prison 的 `uiautomator dump` 含 `android.view.SurfaceView` 与 5 个空 text 节点。

根因：视图未缺失，窗口不在前台，两次被同模板宿主 `com.p2a.chinai` 覆盖；dump 只抓活动窗口。
SurfaceView 于 `onCreate` 无条件加入（MainActivity.java:108-111）；原生表面仅 `surfaceChanged`（431-447）且 `startIfReady` 满足 gameReady、尺寸>0（412）时 attach；`surfaceDestroyed`→detach（449-457）。
parked 零帧会话：attached 即 phase=running（embedded.rs:505），状态文本隐藏（MainActivity.java:65-66），帧数只在 present 增长（646-647）；"Loading game data…"（113）只在 session==0（59）或 phase=loading 时停留。
未定位：该会话是否曾 present 帧（Rust 日志未进 logcat）。探针：前台化后 screencap；受"不启动应用"约束未做。
修法：适配器无需改；若要可诊断可加 `vm_wait` 状态位（宿主层，小成本）。

## 2 prison：黑帧
证据：前台截屏 `/tmp/p2a-prison.png` 黑底白字 `DAY   0`，与 HUD_BOX(8,8,640,32)/24px 相符（adapter.rs:76-85）。场景本无其他内容，黑帧是诚实输出。
字体链：启动请求不带 font（MainActivity.java:414-416）→ `Options.font=None`（embedded.rs:24）；project 无 fonts（detect.rs:410-419、prison.rs:67）→ `system_font()` 取 `/system/fonts/NotoSansCJK-Regular.ttc`（detect.rs:1450-1451）→ `load_fonts` 注册 "default"（core.rs:260-268）；SimHei 解析失败回落 "default"（render.rs:44-49、450-463）。
缺字体时不是整帧无字，而是 tick 失败：`font alias ... is not loaded or retained`（text/dynamic.rs:262-269）→ phase=failed 并显示消息（embedded.rs:136-140；MainActivity.java:62-64）。本机两候选字体 `test -r` 均通过。
修法：维持系统字体；自带只可打包开源 CJK 字体（体积/许可），禁 SimHei。属打包边界。

## 3 环境
`MESA Failed to open rendernode` 为模拟器软渲染；prison 已实证出帧，对 srpgstudio 未取证（即上文未定位项）。

## 4 bishop/artemis：harness 文本解析盲区（2026-12-06 更正）
探针与像素双证：宿主工作正常——bishop 会话在 `begin_tick` 内即报
`VM game: I/O: … LoadExScript unit 'ScrollBar' …`（diag 文件与截图），阶段变为 failed 并上屏。
此前「running+黑面」的误判根因是 **uiautomator 对含双引号的属性值改用单引号**
（`text='…"data/embed.bsa:boot.lua"…'`），而测试的 `text="…"` 正则读成空 → 60s 静默误计。
修复：`Device.ui_texts` 改用 XML 解析器（回退双引号样式兼容），bishop 恢复
`LoadExScript` marker 与 1800s 首启解包预算。W5-B1（预算）与帧门假设均已被证伪并更正。
