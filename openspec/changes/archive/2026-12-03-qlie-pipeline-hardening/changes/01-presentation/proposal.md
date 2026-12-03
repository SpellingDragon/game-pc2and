# Proposal: 01-presentation（A 族坐标唯一源 + 症状 1 音量条）

## 边界与依赖

- 依赖：00-harness（probe/症状锚）。只读参照：本机实跑二进制 `/Users/pengweiye/.pc2android/crysirror/target/release/crysirror` 与 CONFIG 帧证据（/tmp/qlie-config-vol95.png 等）。
- 被依赖方：03-pacing（render.rs 串行）、04-determinism（adapter.rs 串行）、05-submission（补丁回灌）。
- 接口面：引擎侧 `QlieVm::update_bars`、`Traversal::collision_quad`、btn 控件注册路径（render.rs 内）；scene crate 仅允许 D6 新增可选字段（不改既有行为）。
- 禁止事项：不改其他引擎 crates；不引入引擎内调试开关；不以「目测截图」替代 L2 帧判定；零画布 thumb 语义不得改为画布尺寸（原生语义）。

## 目标

1. **唯一渲染源**：bar 子件（track/fill/thumb）、btn 命中矩形、碰撞 quad 由同一世界变换计算（绘制/UI rect/碰撞同源）。
2. **症状 1 转绿**：CONFIG 音量滑条按值显示进度（70/30/100 三值行 L2 像素判定）；滚动条 thumb 位置与值一致；拖动滑条触发 change→列表滚动。
3. G 族命中面 fail-open 收敛：pending mask 不得发布全幅 AABB；Layer() 为 null 时具名错误。

## 非目标

- 不改窗口/缩放/呈现策略。
- 不做动画系统重构（motion 语义属 02/04）。
