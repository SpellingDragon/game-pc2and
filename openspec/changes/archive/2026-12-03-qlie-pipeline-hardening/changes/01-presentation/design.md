# Design: 01-presentation

## 技术要点

- bar 唯一源：`update_bars` 由「容器命令 + 子对象自绘」双写改为**bar 拥有全部部件绘制**：track/fill/thumb 的 rect、层级、source_crop 均由一次世界变换得出；子对象自绘停用（不参与采样）。fill 进度按 `bar/value/max` 裁剪：水平条 width=track_w*norm；垂直条 height=track_h*norm（零值不绘制、满值退化为整段）；零画布 thumb 按中心锚定（minimum=thumb/2，中心可达两端——沿用既有注释结论）。
- 与原生对齐：对 `6A4050` 条与 `6A1xxx` btn 语义做一次反汇编核对；不一致以原生为准，回写本文件「裁决记录」。
- 碰撞/UI 单一空间：collision quad 改用**本帧**采样树（与绘制同一次祖先变换计算），不再查询上一帧已应用的 engine layer 状态；btn 控件 rect 与 hit mask 几何同源派生；title 按钮命中与可视缎带一致（回归探针：四按钮中心命中各自对象）。
- scrollbar 交互：滑块 change 事件（UI slider）→ 设 `bar/pending_change` → 脚本轮询滚动列表（既有协议），本域保证 slider rect/dispatch 正确、拖动链路可用（L2 轨：拖动滚动条到音量区）。
- fail-open 收敛：`collision_pending`（mask 未就绪）时**不得**以整幅 AABB 代发布——保持上一稳定 mask 或不可交互；`EngineQuery::Layer` 语义类型化为 `Option<LayerSpec>`/`NotApplied`：**未应用（本帧新建节点，审计 G1/A4）按调用点显式容忍**，真缺失以具名错误上抛（带 object/asset 上下文）。
- `?p`/`?p4` 空间收口（审计 A5）：读取 adapter 本帧位姿表并按「目标位姿 vs 中间值」显式择一（冻结于 `test_hardening_position_query_space`），消除同 ABI 两空间两时间点。
- 覆盖预算全局化（审计 D4）：hit mask 覆盖内存预算改为全局原子计数，超限具名失败（`test_hardening_hit_budget_global`）。
- 基线说明（B0）：fill 的旧「动画 seek」块在变更起点已移除，本域 01.1 以 bar 自有 fill 几何（裁剪）替代，不恢复 seek 路径。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`crates/crysirror-qlie/tests/hardening_presentation.rs::test_hardening_volume_fill_geometry`（fill 宽度与值比例一致）、`test_hardening_title_button_hit_matches_draw`。
- α⁻（负锚）：`test_hardening_bar_fill_zero_and_full`、`test_hardening_hit_mask_pending_not_full_aabb`、`test_hardening_missing_layer_named_error`。
- αᶜ（消费者锚）：`update_bars` 由 adapter render 每帧生产路径调用（非测试直调）；L2 轨 `run_probe.py --scenario config-volume` 与 `--scenario config-scroll` 消费该路径。

## 裁决记录

- fill 资产事实（探针实测）：`hscroll_prog.b` 的 ABMP 动画画布为 [0,0]、图像本体 376×15，子对象自绘路径无可绘制节点；原生 TBar 属直接绘图而非动画采样。据此 bar 自有绘制采用「图像资产 + 归一化 uv 裁剪」：水平 rect=[0,floor((track_h-img_h)/2),track_w×norm,img_h]、uv=[0,0,norm,1]；垂直自底向上、uv_top=1-h/img_h（`bar_fill_geometry` 纯函数，测试冻结）。
- 层序事实（探针实证）：`LayerSystem` 排序为**客户端全局扁平**键 `(order, owner, tie_or_id, id, sub)`，父子关系只贡献变换/裁剪不构成排序域。因此 bar 部件（track/fill/thumb）的 order 必须携带对象优先级（`bar_priority + z`，z=0/5/10），否则部件层落在整幅面板之下永不可见（滚动条 thumb 可见即因它走对象遍历自带优先级）。
- TBar 语义核对：本环境无原生二进制可用，以运行时探针实证替代反汇编（层 spec 查询：track/fill/thumb 的 ABMP 画布可为 [0,0]、部件图像为 376×15/381×19/26×100；像素采样：六行按值渲染 70/50/100/100/50/80 逐行核对）。结论：部件属直接图像绘制，bar 以 `publish_bar_part`（图像资产+uv+stored_byte128+[bar_priority+z,0]）拥有全部部件绘制，子对象遍历停用（仅保留资产与命中数据）。
- thumb 零画布中心锚定：minimum=thumb/2、thumb_position=center-minimum（既有注释结论保留，滚动条 78 像素实证 thumb 随值移动）。
- pending mask 处置实现形态：`collision_publication(pending, previous, regions, clip)`——pending 时保留上一稳定表或无表（fail-closed，禁 placeholder 全幅）；非 pending 时按 regions union。
