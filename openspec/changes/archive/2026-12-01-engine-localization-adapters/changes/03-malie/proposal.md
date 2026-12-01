# Proposal: 03-malie（Malie 本地化适配器）

## 边界与依赖

- 依赖：00-core（契约、dispatch、fixture、探针）；格式参照 `~/.pc2android/crysirror/crates/crysirror-malie/src/adapter.rs`（decode_text：UTF-16LE BOM→UTF-8→Shift-JIS）。
- 被依赖方：00-core dispatch（生产入口转调）。
- 接口面：`skills/pc2android/scripts/malie_localization.py` 导出 `localize_malie_game(game_root, catalog, executable=None) -> dict`（D6 报告 schema）。
- 禁止事项：不改他域文件与共享面；不改 CrySirror crate；原始 pack 档案零改写（哈希不变）；译文编码不得偏离 UTF-8（变更走 design 决策记录）。

## 目标

pack 档案内文本提取→catalog 注入（UTF-8）→覆盖包→CrySirror reader 交叉读通过；未命中条目字节保真。
