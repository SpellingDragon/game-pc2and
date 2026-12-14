# Spec: srpgstudio-m1

## Requirements

### Requirement: SRPG Studio 全音频播放垂直切片闭环 [C19]

`crysirror-srpgstudio` MUST 解码项目声音表、接通 `root.querySoundHandle` 与 MediaManager 播放指令（MP3/Ogg/WAV 解码到共享 PCM 音频服务），且 MUST 满足 150+ 合成与零售音频测试全绿。

#### Scenario: 标题与菜单按键触发真实 BGM 与 SE PlayAudio

- Given 零售或合成 SRPG Studio 工程启动至标题并操作方向/确认/禁用项
- When VM 调用 `root.querySoundHandle` 与媒体播放接口
- Then 产出对应 `Command::PlayAudio` 且真品音频解出有效 44100 Hz PCM

### Requirement: SRPG Studio 原生存读档 LoadSaveManager 12 入口闭环 [C20]

`crysirror-srpgstudio` MUST 实现 `LoadSaveManager` 全部 12 个存读成员与 `ScriptCall_Save` 钩子，支持原子写盘与标题 `続きから始める` 读档恢复，损坏档 MUST 具名拒绝且不破坏原存档。

#### Scenario: 游戏内存档后标题读档恢复会话

- Given 玩家进入游戏后调用存档写入槽 0 并重启回到标题
- When 选择 `続きから始める` 载入槽 0
- Then `getSaveFileCount() > 0` 且恢复到存档时的地图与剧情状态

### Requirement: SRPG Studio 战备与战斗地图核心循环闭环 [C21]

`crysirror-srpgstudio` MUST 解码完整项目地图列表与 `IScriptMapInfo` 成员，推进 `SceneType.BATTLESETUP` 至可操作地图/战斗帧，且背景与地图芯片正常绘制。

#### Scenario: 新游戏进入战备与地图不触发 MapList/MapInfo Open

- Given 标题确认「最初から始める」并推进开场事件进入战备地图
- When 引擎调用 `getMapList`/`getCurrentMapInfo` 与地图绘制接口
- Then 地图记录、背景与单位正常呈现且零 Open 错误

### Requirement: SRPG Studio 事件指令体核心求值与参数解码 [C22]

`crysirror-srpgstudio` MUST 按原生类布局解码并实际求值开场及主线事件指令体，MUST NOT 对非空白指令统一空回 `Enter(true)/Move(END)`。

#### Scenario: 事件指令修改开关变量与切换背景对白生效

- Given 事件页包含背景切换、立绘、消息显示、选项与开关变更指令
- When 事件机步进执行
- Then 每条指令真实改变会话状态与画面输出

### Requirement: SRPG Studio 游玩核心 ROOT_MEMBERS 与按键窗框设置闭环 [C23]

`crysirror-srpgstudio` MUST 实现游玩核心 `ROOT_MEMBERS`、`InputType` 完整按键映射、UI 窗框皮肤与设置/回标题路由，消除实机无窗框/无设置/按键丢失缺口。

#### Scenario: 对白窗框绘制完整且设置与回标题可达

- Given 玩家进入开场对白并触发设置与返回标题操作
- When 渲染帧并派发对应输入
- Then 对白具备原生窗框皮肤且设置与回标题正常切换
