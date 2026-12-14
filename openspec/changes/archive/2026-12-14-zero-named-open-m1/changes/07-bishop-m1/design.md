# Design: 07-bishop-m1

## M1 精确清零清单

1. **全套音频（BGM/SE/语音）`crysirror_audio` 接线（`07.1`）**：
   - 将 `vm.rs` 已观测到的音频资源调用（`0x2C` BGM 如 `bgm04`、`0x2E` SE 如 `se09232`、`0x30` 语音如 `03_03999_008` 及对应停止/音量控制）通过共享音频服务发出 `Command::PlayAudio`/`StopAudio`/`SetAudioGain`；
   - 将 `system.rs:968` `Audio (BGM, SE, voice)` 从 `SubsetStatus::Pending` 翻为 `SubsetStatus::Implemented`，彻底消除 Bishop 全静音。
2. **原生存读档 `OutputData`/`InputData` 与游戏内存档入口（`07.2`）**：
   - 补齐 `SATD-bishop-save` 与 `SATD-bishop-save-body`：打通 `global:OutputData`/`global:InputData` 与 `StoreCommonData`/`RestoreCommonData` 在游戏内的调用入口，持久化完整游戏进度（场景、PC、变量、选择）并支持原生存档槽验证、原子写盘与读档恢复，移除仅空夹具的临时约束。
3. **消除 Game 场景表外指令 `Blocked` 停机（`07.3`）**：
   - 补齐 `SATD-bishop-game-execution`、`SATD-bishop-bsx-semantics`、`SATD-bishop-variable-store`、`SATD-bishop-variable-init` 中游玩主链实际触达的 BSXScript 3.3 运算符、脚本变量（`#day`/`#result`/`#select_*`/`@museum_state`）与跨段场景推进，使游玩跨过多场景不撞 `Blocked`。
4. **选项家族 `0x33`/`0x34`、设置菜单与六单元交互/回标题闭环（`07.4`）**：
   - 补齐 `SATD-bishop-select-family`（选项展示、光标选择、结果写回 `#select_value`/`#result`）；
   - 将 `title_scene.rs` 中的「设置」从 `Disabled` 改为可操作设置界面（解析 `system_config_ex.layout` 与音量/文本速度配置）；
   - 补齐 `SceneManager` 从 Game 回 Title 路由、六单元文本/输入/滚动条翻页/历史回溯与自动/跳过消费（将 `system.rs` 的 Text/UI/Input `Pending` 项转为 `Implemented`）。
5. **`.layout` 面板与 `*_anim_sc.txt` 关键帧动画发布（`07.5`）**：
   - 关闭 `SATD-bishop-layout`：将已解析的 `.layout` 面板与 `*_anim_sc.txt` 播放列表经共享 `crysirror_scene` 保留图层与帧序列时钟发布到渲染输出。

## M2 结转清册

- `SATD-bishop-001`（148 Win32 导入层目标）、`SATD-bishop-002`（222 Delphi 字符串头操作）、`SATD-bishop-003..008`（剩余未达 RTL/VMT/未映射目标）、`SATD-bishop-009`（53 动态操作数记录）、`SATD-bishop-lua-native` 中游玩主链不触达的冷门 Lua 原生体、`SATD-bishop-pack-directory` 剩余容器头未知字段与 `SATD-bishop-snapshot` 共享 Lua 虚拟机全态序列化。
