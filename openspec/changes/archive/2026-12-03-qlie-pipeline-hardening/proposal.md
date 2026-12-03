# Proposal: qlie-pipeline-hardening（QLIE 管线系统加固）

## 为什么

用户在 QLIE 实机包上报告三症状（音量调节条素材错位；save→主菜单→load 后素材丢失、过场景才恢复；save/load 卡顿与长时间黑屏）。根因确认不止三处：独立系统审计（/tmp/qlie-systemic-audit.md，证据在案）判定七族系统性缺陷——A 坐标/投影多源、B 恢复矩阵缺口、C 帧内阻塞、D 每帧无失效重算、E 线程/状态机、F 确定性、G 失败开放。补丁式修三症状会在同族上反复复发，故本变更以系统族为裁剪面一次收口。

## 目标

1. 三症状直译锚转绿：CONFIG 音量条按值渲染进度；读档后首帧素材集合 ≡ 存档时集合（无需过场景恢复）；LOAD 全程黑帧 0 且重建窗口以末帧 cover 覆盖；SAVE/LOAD 帧线程阻塞段消除或量化到原生语义内。
2. 七族（A–G）系统性缺陷全部立项并修复，每族带正/负锚。
3. 验收三级：Rust 测试（L1）＋ headless 帧基准（L2）＋ 模拟器/真机补充（L3，用户装机为边界）。
4. 收尾统一提交上游（无上游合并权限，交付形态 fork 分支 + PR；openspec/ 不随 PR 入库引擎仓）。

## 基线（B0：变更起点工作树，非本变更新增）

引擎树 `~/.pc2android/crysirror`（upstream 3d9c82a）在变更起点已存在 11 文件未提交改动，分类如下：

- 本变更保留并以锚钉住：save_state.rs 的 LoadCover 与恢复钩子（/tmp/qlie-fix-save-state.patch）；render.rs 的 bar 展示段（visible 前置、thumb 可选、fill seek 块已移除——由 01.1 以 bar 自有几何替代）；adapter.rs 的 pending_system_button 闸门。
- 基线既有本地补丁（pc2android 注入/前次会话）：collision_placeholder 全幅 AABB fail-open（**本变更 01.4/05.1 以 fail-closed 取代**）；crysirror-scene/layer.rs `MAX_SNAPSHOT_NESTING` 3→8（C32 锚定观测深度）；objects.rs `?p`/bar `?p` 空间分裂（01.3/C27 收口）。
- 不属本变更提交面：crysirror-audio/pcm_output.rs 与 crysirror-desktop/embedded.rs 的 Android 音频缓冲改动（前序音频工作，05.3 白名单排除）。

## 非目标

- 不重构 wgpu 渲染器本身（性能只收 adapter 侧每帧白做的工作）。
- 不改其他引擎适配器（krkr/malie/siglus/reallive 等）行为；scene 共享面仅按 D6 白名单动。
- 不改存档外部格式（IMOSAVE110 字节兼容为不变量）。
- 不修改游戏脚本/资产；不引入引擎侧翻译钩子。
- 不升级上游依赖或 Rust 版本。

## 风险

- `render.rs`/`save_state.rs` 为多域触碰面 → 波次串行（D2/D3）。
- 原生 TBar/恢复语义须以反汇编核对（A/B 族），核对不一致时以原生行为为准并回写 D1。
- 模拟器/真机验收需要用户侧装机（用户走自行装机路线）；L3 以模拟器跑通 + 真机钩子交付。
