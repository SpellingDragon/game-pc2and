# Design: 05-srpgstudio-m1

## M1 精确清零清单

1. **完整音频垂直切片落地（`05.1`，首日已于 `CRYSIRROR_SOURCE` 跑通 150/150 `--release` 全绿）**：
   - 将 `CRYSIRROR_SOURCE` 已完成的 305 条项目声音表解码、`root.querySoundHandle`、MediaManager BGM/SE/Voice 播音与零分配 21.9MB 扫描优化整理为规范提交，完成 `05.1` 最小端到端垂直切片红→绿凭据（将 `ROOT_MEMBERS` Open 由 34 降至 32）。
2. **原生存读档 `LoadSaveManager` 12 入口与读档闭环（`05.2`）**：
   - 解码 `SATD-srpgstudio-save-format`（`0x4966D0` 存档流、`save%02d.sav`/`interruption.sav`）与 `SATD-srpgstudio-hook-save`（`ScriptCall_Save`），实现 `LoadSaveManager` 12 个文件/信息成员原子读写与恢复，使标题 `続きから始める` 在有存档时可选并正确载入。
3. **战备与战斗地图核心循环（`05.3`）**：
   - 补齐 `SATD-srpgstudio-battle-setup`、`SATD-srpgstudio-map-info`、`SATD-srpgstudio-map-list` 全图列表与 `IScriptMapInfo` 成员，接通地图芯片、背景与单位渲染（同时消除冷启动后无背景/无窗框黑底问题，排查并优化冷启动扫描性能）。
4. **事件指令体核心求值与参数解码（`05.4`）**：
   - 补齐 `SATD-srpgstudio-event-command-body`、`SATD-srpgstudio-event-params`、`SATD-srpgstudio-event-loader-sequence` 游玩主链涉及的核心事件指令类（对白/背景切换/立绘/选项/开关变量/音乐控制/移动/跳转），不再统一空回 `Enter(true)/Move(END)`。
5. **游玩核心 `ROOT_MEMBERS` Open + 按键/UI窗框/设置/回标题（`05.5`）**：
   - 清零游玩路径核心 `ROOT_MEMBERS` Open（`changeScene`、`closeMap`、`drawMapAll`、`drawCharChipHpGauge`/`StateIcon`/`Symbol`、`drawFadeLight`、`drawWavePanel`、`endEventCommand`、`queryGraphicsHandle`、`queryAnime`、`queryScreen`、`getDefaultMessageLayout`、`getEventGenerator`、`getBacklogCommand`/`Count`、`getChainEvent`、`resetGame`、`startBackgroundChange`、`duplicateItem` 等）；
   - 补齐 `SATD-srpgstudio-input-buttons`（12 个 `InputType` 按键映射）、`SATD-srpgstudio-project-ui`（对话框与菜单底框绘制）与 `ConfigScreen`/回标题路由。

## M2 结转清册

- 非游玩路径的编辑器/性能剖析器类 `ROOT_MEMBERS`（如 `getDataEditor`、`getResourceProfiler`、`getGlobalCustomRenderer`、`getObjectGenerator`、`getVideoManager` 等）与极罕见未触达事件指令类、剩余 `SATD-srpgstudio-project-fields`/`random-number`/`game-area` 长尾细节。
