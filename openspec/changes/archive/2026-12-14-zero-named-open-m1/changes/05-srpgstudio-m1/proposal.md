# Proposal: 05-srpgstudio-m1

## Why

用户实机安装《新説魔法少女》（`crysirror-srpgstudio`）直接遭遇冷启动黑屏近一分钟且整局无音乐；全量审计显示当前交付包有 19 项未关闭 SATD、34 项（音频修复后 32 项）`ROOT_MEMBERS` Open、12 个 `LoadSaveManager` 存读接口全 Open、战备/战斗地图断链、事件指令体统一空回、无设置与回标题及 21/27 验收 `gap`。本域先合入已 150/150 全绿的完整音频垂直切片，再清零 SRPG Studio 全部 M1 可玩闭环具名 Open。

## 边界与依赖

- **依赖**：无（复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-srpgstudio/` 专属目录，已含测绿音频改动；编译/测试由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.4` SRPG Studio 集成重建与五平面真机验收依赖本域全部叶）。
- **接口面**：`crates/crysirror-srpgstudio/src/{audio.rs,sound.rs,adapter.rs,host_api.rs,script_js.rs,map_list.rs,event.rs,draw.rs,project.rs}`、`crates/crysirror-srpgstudio/tests/`、`crates/crysirror-srpgstudio/SATD.md`、`docs/native-api/srpgstudio.md`。
- **禁止**：严禁未经 `◉ 共享层报批` 改动 CrySirror 共享 crate；子代理严禁自行跑 `cargo` 编译；严禁游戏数据/文本/个人路径入仓。
