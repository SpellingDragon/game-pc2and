# Design: 03-aoi-m1

## M1 精确清零清单

1. **BGM 音频闭环（`03.1`）**：静态解码 `Dragon.exe`/`AGS.dll` 中 `_AgsSoundBgmPlay@4(track)`（`0x40428f`）的轨道编号到安装资产路径（如 `bgm*.ogg`/`*.wav`/`*.mid`/音轨表）映射，接通 `Command::PlayAudio` 通道 0（循环+音量与 `SYSTEM_VOLUME_ITEMS` BGM 档同步），清除 `native.rs:295` 仅记日志不播放的标题/场景 BGM 缺口，将 `0x40` 由 `open` 转为 `handled`。
2. **原生存读档导入/导出（`03.2`，SATD #2）**：逆向 `AGS.dll`/`Dragon.exe` 读写 `dragon.dat`（233B）、`dragon.red`（1548B `ARead8`）与 `dragon.sav` 槽结构，实现版本校验、原子写盘、双向 round-trip 与会话状态完整恢复。
3. **UI 菜单任务树与角色/怪物操作（`03.3`，SATD #5/#8）**：按静态反编译还原 `0x60`..`0x62`、`0x66`、`0x72`..`0x76`、`0x78`、`0x80`、`0x81`（以及可达 `0x39`/`0x50`/`0xe2`/`0xe3`）的原生效果，把 `0x41d630`/`0x41ebb2`/`0x41ecdf`/`0x41ed84`/`0x423809`/`0x423a1c` 任务树接到共享 UI/状态服务，消除 `Machine::unmapped()` 在游玩路径中的未建模指令。
4. **精灵站位表、转场效果与等待单位（`03.4`，SATD #3/#4）**：还原 `0x52`/`0x53` 的 10 槽精灵表与 9 位 x 坐标表（`0x14, 0x5f, …, 0x26c`）及 `_AgsTerritoryChangeEffect` 转场目录映射到共享场景效果；还原 `0x07` `_CTaskWait@16` 的毫秒换算语义。
5. **Indeo 5 过场视频闭环（`03.5`，SATD #1，`◉ 共享层报批`）**：
   - `0xe1` `_CTaskMoviePlay@16` 对应 `dragon.avi`/`dragon2.avi`/`dragon3.avi`（`iv50` 编码），当前降级瞬时结束并记录 `Machine::degraded()`。
   - **法定停点**：开工前向用户提交共享层或转码预处理方案报批（选项：CrySirror 共享视频管线扩展 vs `pc2android` 资源预处理白名单转码至受支持视频流+共享播放能力），未经批复绝不改共享 crate。

## M2 结转清册

- **SATD #6**：135 个静态实证当前脚本不可达的 `AGS.dll` 导出函数（剩余冷门 `Open` syscall 分母）。
- **SATD #7**：`tools/native_api_inventory.py` 补 `aoi` 生成 profile。
- **SATD #9**：PS Vita / Switch 主机宿主接入矩阵。
- 文档中标注 `defined, unused by this game` 的 `0x63`/`0x64`/`0x65`。
