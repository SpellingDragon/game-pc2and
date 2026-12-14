# Definition of Done: zero-named-open-m1

- [x] **DoD-1 未达标包暂存与门禁升级**：`~/Downloads` 中原有 6 台未达标 CrySirror APK 已可逆移出至 `~/.pc2android/[K1]/` 并留存 SHA-256 清册（W4 清理旧包释放磁盘后留存 `staged-manifest.tsv`，与 `~/Downloads` 6 台终态成品包 SHA-256 零重叠）；`[K2]` 零 M1 具名 Open 硬门禁与五平面真机 harness（含音频实机非静音平面 + WillPlus 接入 + 禁用引擎侧 `gap`）全部落盘并通过单元回归。
- [x] **DoD-2 六台引擎 M1 可玩闭环零具名 Open / Partial**：
  - WillPlus（`02`）：全部 8 项 `Partial` 归零，集成测试全绿；
  - Aoi（`03`）：`0x40` BGM、`dragon.sav` 原生存读、UI 菜单 `0x60..0x81`、`0x52`/`0x53` 精灵转场、`0x07` 等待及（经 ◉ 报批后的）`0xe1` 视频全部闭环；
  - Pasture（`04`）：10 处动态音频点、画廊/委托/网络/技能四屏、`examination-flow` 隔离体检核心循环+`patient-records`/`choice-menus`、游玩路径条件调度与故事命令、`save.dat` 恢复全部闭环；
  - SRPG Studio（`05`）：完整音频垂直切片、`LoadSaveManager` 12 入口原生存读、战备/战斗地图、事件指令体求值与参数、核心 `ROOT_MEMBERS` + 12 键/窗框/设置/回标题全部闭环；
  - Artemis（`06`）：音频淡入淡出、`ui.asb` 路由与手机键位、游玩可达 `Route::Open` tags 及（经 ◉ 报批后的）原生存档/Pluto 与转场/动画/视频全部闭环；
  - Bishop（`07`）：全套 BGM/SE/语音音频、原生存读 `OutputData`/`InputData`、消除 Game `Blocked` 停机、选项 `0x33`/`0x34`、设置菜单与六单元回标题、`.layout` 动画全部闭环。
- [x] **DoD-3 共享层报批纪律零违规**：凡涉及 CrySirror 共享 crate 改动均有对应 `◉ 共享层报批` 用户批复与独立 PR / `docs/api` 同步，零未批共享层 diff。
- [x] **DoD-4 六台五平面真机重验与 SHA-256 绑定**：六台最终 APK 全数通过五平面真机交互验收（含实机音频非静音、引擎侧 `gap == 0`），`validate.sh runtime-evidence` exit 0，方放行入 `~/Downloads`。
- [x] **DoD-5 文档统一收口与 M2 结转冻结**：六台与 `09.4` 全部达标后统一更新 `skills/pc2android/CHANGELOG.md`（含 `v2.8.1` 勘误与四要素）、核对 `README.md` 并冻结六台 M2 结转总清册，独立验证末轮 `frontier=[]` 且 `verdict=放行`。
- [x] **DoD-6 译文控制字符清洗与 KiriKiri 反馈实机复现闭环**：HY-MT3 校验、`localization_table`/`krkr_localization` 回写出口以及 `crysirror-krkr`/`crysirror-willplus` 零共享改动防御均通过 `tests/test_glyph_control_l10n_guard.py` 与 `--release` 单测；用户反馈 KiriKiri 样本经修复重打包后在 `CrySirror_API36` 模拟器实操通过 `seal_094_08.ks` (`*seal094_08_0054`) → `seal_094_10.ks` (`*seal094_10_0011` / `#78–#86`) 零 `invalid positioned glyph` 崩溃并完成 `runtime-evidence.tsv` SHA-256 绑定。
