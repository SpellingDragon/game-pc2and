# Spec: artemis-m1

## Requirements

### Requirement: Artemis 音频淡入淡出与 UI 路由键位闭环 [C24]

`crysirror-artemis` MUST 将 `sfadein`/`sfadeout`/`sefadein`/`sefadeout` 接通至音频淡入淡出控制，MUST 接通 `load`/`qsave`/`qload`/`blog`/`go_title` UI 路由与可达输入键位映射。

#### Scenario: 音频淡入淡出与快存回溯入口不再 Open 失败

- Given 脚本执行 `sfadein`/`sefadeout` 或玩家触发读档/快存/回溯/回标题入口
- When `ArtemisVm` 处理对应 tag 与输入
- Then 音频包络生效且对应 UI 正常打开/关闭，不报 `Route::Open` 或缺失标签跳转失败

### Requirement: Artemis 游玩可达 Route::Open 标签清零 [C25]

`crysirror-artemis` MUST 将游玩路径可达的 `Route::Open` 标签（`avoid`/`unison`/`slider`/`uidel`/`backloglayer`/`fontdefault`/`link*`/`loop`/`macro*`/`random` 等）实现并移出 `Route::Open`。

#### Scenario: 游玩可达标签全数路由至已实现分支

- Given `host_map.rs` 静态表检查与合成脚本执行
- When 运行 Artemis 门禁与 VM 单测
- Then M1 列表内所有标签均为 `State::Handled` 且合成执行无 Open 报错

### Requirement: Artemis 原生存档与 Pluto/Lua5.1 闭环（共享层报批）[C26]

经 `◉ 共享层报批` 批准后，`crysirror-artemis` MUST 实现原生存档与 Pluto 载荷读写、会话快照与恢复，关闭 `SATD-artemis-native-save`。

#### Scenario: 原生存档写入后重启读档恢复完整进度

- Given 玩家推进剧情后执行存档并重启读档
- When `save.rs` 与 `pluto.rs` 完成编码/解码恢复
- Then 变量表、图层与队列位置一致恢复且损坏档具名报错不破坏原槽

### Requirement: Artemis 屏幕转场动画时间轴与视频闭环（共享层报批）[C27]

经 `◉ 共享层报批` 批准后，`crysirror-artemis` MUST 实现屏幕转场、动画时间轴逐帧呈现与视频播放，关闭 `SATD-artemis-screen-transition`/`animation-timeline`/`video`。

#### Scenario: trans/uitrans 与动画视频帧提交共享视觉输出

- Given 脚本发出 `trans`/`uitrans`/动画时间轴/视频 tag
- When VM 步进渲染
- Then 提交可见过渡帧与动画/视频输出，不再静态占位或忽略
