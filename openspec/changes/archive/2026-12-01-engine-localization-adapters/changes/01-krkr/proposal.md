# Proposal: 01-krkr（KiriKiri 本地化适配器）

## 边界与依赖

- 依赖：00-core（契约 localization_core、dispatch、fixture 工具、交叉读探针）；格式参照 `~/.pc2android/crysirror/crates/crysirror-krkr/src/storage.rs`（decode_auto：UTF-16LE/UTF-8 BOM→UTF-8→Shift-JIS；LauncherOverlay 多 XP3 挂载）。
- 被依赖方：00-core dispatch（生产入口转调）。
- 接口面：`skills/pc2android/scripts/krkr_localization.py` 导出 `localize_krkr_game(game_root, catalog, executable=None) -> dict`（D6 报告 schema）。
- 禁止事项：不改他域文件与共享面；不改 CrySirror crate；不改原始 XP3/档案（哈希不变）；译文编码不得偏离 UTF-8 BOM（如需变更走 design 决策记录并同步探针）。

## 目标

`.ks` 剧本文本提取→catalog 注入→XP3 覆盖包生成→CrySirror reader 交叉读通过；未命中条目字节保真。
