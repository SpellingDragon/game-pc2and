# Orchestration: rgss3-onboarding

## 一、结论

RPG Maker VX Ace（RGSS3）接入方案已定稿：以 `BookerRues9/mkxp-z-android-reworked`
（mkxp-z 的 Android 移植，GPL-3.0）为引擎基础 fork，五域 23 叶按 W0–W5 推进，
单游戏预置包交付；桌面 spike 证据（1823 条目/149 脚本/主循环）已归档为 01 域输入。
S1/S2 裁决全部落档（design D1、proposal 修订节）；O2（ABI 单包/拆分）与 O3（GPL 声明形态）为实施期裁定项，其余无阻塞。

## 二、编排四问

1. **为什么这样拆域**：边界按语义单元——引擎侧（01 fork/修复、02 预置应用）与
   交付侧（03 打包、04 翻译、05 验收）；03/04/05 在 game-pc2and，01/02 在 reworked
   fork，跨仓接口以 D2 接口面冻结。
2. **依赖如何解锁**：W0（01 补丁+03 探测骨架）→ W1（02 麻雀：预置包直入标题）→
   W2（02 完整+03 装配）→ W3（04 翻译）→ W4（05 真机全量）→ W5 收尾；解锁=依赖
   入 main，⊘ 整波等待。
3. **证据如何绑定**：每叶三锚（正/负/消费者）随叶行冻结，⚙anchors 判形；
   05 域 `runtime-evidence` 绑定 source/artifact/installed 三层 SHA-256；
   桌面证据 ⊘ 替代真机。
4. **风险与回退**：GPL-3.0 全栈随包（源码入口 pin）；reworked 上游同步风险以
   “修复清单 + pin 提交”文档化；翻译默认重打包 `Game.rgss3a`（唯一真相），
   非文本条目字节保真。

## 三、明细

- 域与波次：design D2/D3（23 叶：01×3、02×5、03×4、04×6、05×5；真机回写叶 02.5 Win32API INI 读回、04.5 fontSub 重定向、04.6 译文语言门）。
- 关键裁决：GPL-3.0 全栈复用（S2，取代独立进程）；单游戏预置包；桌面修复全部重放。
- 锚验证：`CLOSURE_EXTRA_ROOTS=/Users/pengweiye/Documents/codes/mkxp-z-android-reworked`
  使跨仓消费者锚（`app/jni/mkxp-z/**`、`app/src/main/AndroidManifest.xml`）可解析。

## 四、台账

| 日期 | 事件 | 凭据 |
|---|---|---|
| 2026-12-07 | 桌面 spike：mkxp-z 跑通目标游戏逻辑 | `/tmp/mkxp-run*.log`（RGSS version 3、Path cache completed、149 脚本）、崩溃报告分析（iconv SEGV） |
| 2026-12-07 | reworked 调研 | GPL-3.0 LICENSE、deps.json（mkxp-z patched Ruby 3.1.7、全 ABI）、README（OneShot 真机全流程） |
| 2026-12-07 | 规划门禁 | `⚙top` exit 0；`⚙sub` ×5 exit 0；锚齐 19/19 |
| 2026-12-08 | 设备游玩验收发现启动崩溃并修复：Preset 路径 `mBack` 未建导致 `LauncherActivity.onDestroy` NPE（主进程崩、`:game` 进程不受影响） | logcat `/tmp/lc_run.log:3908`（FATAL onDestroy LauncherActivity.java:142）；修复：空判，[LauncherActivity.java:142](/Users/pengweiye/Documents/codes/mkxp-z-android-reworked/app/src/main/java/com/hatkid/mkxpz/launcher/LauncherActivity.java#L142)；随 W4 构建 |
| 2026-12-08 | 键位语义静态取证（菜单=Input::B、消息履历=Input::X、暂时隐藏=A/Shift、L/R 翻页、Z 换窗；与覆盖层映射逐一对上） | `/tmp/rgss3-scripts`（Scripts.rvdata2 解包 149 支）：`102_Scene_Map.rb:181`、`142*.rb` K4=[:X]/K3=[:A] |
| 2026-12-08 | 05.5 作弊叶过闸 | `acceptance/ledger.tsv` 2026-12-08T02:30:01 exit 0（cheat_applied + cheat_silent_skip） |
| 2026-12-08 | W4 构建（workbook 562 行 + cheat + 中文黑体注入；叉仓脏树 HEAD `88d16d3f`，内容指纹 `7c5c3c79…`） | `/tmp/rgss3-out-w4/Preset-Rgss3.apk` sha256 `e67ea4e0…`；staged 逐字段抽检：Items/Weapons/Armors 负价 248、Enemies 经验高位 109；SOURCE.txt 含 pin + dirty 注 |
| 2026-12-08 | 译文语言门缺失（P1 回写 04.6）：workbook 路线不过语言校验，假名残留/未译日文可回写；hymt3 路线本有 kana_residue 门，rgss3 新增 workBook 门（同口径），样例表实测 0 违例 | 修复：`reject_invalid_targets`（回写前清空违例 target 并记修复）；锚 `test_workbook_kana_residue_rejected`/`test_kana_residue_detected` 绿；04.6 已过闸入台账 |
| 2026-12-08 | 真机验收发现字体旁路缺陷（P1 回写 04.5）：注入黑体被 `mkxp.json` fontSub `VL Gothic>VL PGothic` 旁路，译文 门/们/动 等 5 字 tofu；缺字集实证 {们 动 卫 边 门}，注入字体全身覆盖（全游戏 1981 码位 0 缺） | 设备截图 `/tmp/w4-p11.png`；修复：`rgss3_localization.retarget_font_subs`（fontSub 目标改指注入字族）；锚 `test_fontsub_retargeted`/`test_fontsub_bypass_detected` 绿；04.5 已过闸入台账 |
| 2026-12-08 | owner 裁定：互动路径验收只看控制面、菜单面与翻译，游玩跨过一个场景即视为通过；范围落 `skills/pc2android/README.md`「验收与证据」与 `AGENTS.md` 交付条。05 域仍是旧口径待回填：05.1 叶行（存档→读档恢复→继续推进）、05 design 的 V3/V4/V7、`test_device_full_path` 文档串 | owner 原话「验收路径主要关注控制面、菜单面和翻译，游玩能够跨一个场景即视为通过」 |
| 2026-12-08 | 05 域按新裁定回填：05.1/05.2/05.3 叶行、05 design D1（V3/V4 归「不可达」、V7 不验、V9 作弊不验）与 D3（记录路径对齐 acceptance/）、`test_device_full_path` 文档串与 manifest 默认路径 | `changes/05-device-acceptance/{tasks,design}.md`；`tests/test_rgss3_acceptance.py` |
| 2026-12-08 | 真机验收发现音量重启读回缺陷（P1 回写 02.5）：W4 音量设置写盘 85，重启读回 100——fork `win32api.rb` 的 `ini_value` 对含 cp932 字节的 `Game.ini` 抛 `ArgumentError` 被 rescue 吞成空表 | 设备截图 `w4-red-volume-reload-shows-100.png`；本机 Ruby 对设备文件复现一致；修复：二进制安全读；锚 `test_win32api_ini_*` 基线 3 红→全绿 |
| 2026-12-08 | W5 构建（W4 + INI 读取修复；译文 562、fontSub 同 W4）并覆盖安装；三层证据 artifact==installed；实机：音量 85 读回→改 80→重启读回 80；中文说话人名渲染完整 | `/tmp/rgss3-out-w5/Preset-Rgss3.apk` sha256 `3ad9e40f…`；`acceptance/runtime-evidence-2026-12-08-w5.json`；`acceptance/validation-2026-12-08-w5.md` |
| 2026-12-08 | 译文覆盖核查：workbook 562/41,757（1.35%），System 0/43、CommonEvents 0/4306、Map023 0/375；实机日文句在表内均为空译文（覆盖缺口，非注入失败：154 条去重译文全部在产物内）；地名横幅（display_name）不在抽取范围 | `validation-2026-12-08-w5.md`「翻译」「新发现的问题」；结论：W5 为内部验证件，不满足交付门槛 |
| 2026-12-08 | `/tmp` 被外部进程清理（源/全量译文表/W6 产物丢失，非我方动作）；从原始 7z 与 1.8B cache 恢复重建；W7 产物与 checkpoint 移至 `~/.pc2android/` | 本条；`validation-2026-12-08-w7.md`「事故与恢复」 |
| 2026-12-08 | owner 裁定：标准流水线（1.8B）为准，30B 缺陷升级非标准流程先不处理；翻译已知缺口（179 源文回退原文、op 图片文字）接受放行，重心回引擎移植 | owner 原话下条；`validation-2026-12-08-w7.md`「已知缺口」 |
| 2026-12-08 | W7 构建（41,487/41,852 单元=99.1%，display_name 抽取+95、语言门三族修正+27 项测试绿）并覆盖安装；三层证据 artifact==installed；实机：标题菜单/对话旁白/选项框中文、跨场景转移、APK 字体 2,609 码位 0 缺；display_name 数据层抽检 12/95 全中文 | `/Users/pengweiye/.pc2android/rgss3-out-w7/Preset-Rgss3.apk` sha256 `54553ec0…`；`acceptance/runtime-evidence-2026-12-08-w7.json`；`acceptance/validation-2026-12-08-w7.md` |
| 2026-12-08 | AdvHD 目标作四症状定位并修复：`0x1B` b0 未接（CONFIG 入口）→ 映射 config 页 0；WS2 `0x75` 未接 → layer key 别名（`@STNAME`←`@STKEYNAME`，CastOff 唯一用点）；`0x73` 未接 → 表情集记录（94 处 set 链因 flag130 恒 0 不可达，可达形态为清空）；`cargo test -p crysirror-willplus` 11 项绿 | `crates/crysirror-willplus/src/vm.rs`；构建 `/Users/pengweiye/.pc2android/crysirror-out-w1/<name>-CrySirror.apk`（3.12GB；RPGM_Android16 8G 分区装不下，切 CrySirror_API36 32G 复验） |
