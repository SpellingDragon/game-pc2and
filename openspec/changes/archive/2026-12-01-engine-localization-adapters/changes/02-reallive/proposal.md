# Proposal: 02-reallive（RealLive 本地化适配器）

## 边界与依赖

- 依赖：00-core（契约、dispatch、fixture、探针）；格式参照 `~/.pc2android/crysirror/crates/crysirror-reallive/src/vm/nls.rs`（Nls：Sjis/Gbk/Big5/Utf8/Western/Korean，注释明确译文可按 GBK/Big5/UTF-8 重编码）与 `vm/archive.rs`（Archive::from_parts 支持 loose 映射）。
- 被依赖方：00-core dispatch（生产入口转调）。
- 接口面：`skills/pc2android/scripts/reallive_localization.py` 导出 `localize_reallive_game(game_root, catalog, executable=None) -> dict`（D6 报告 schema）。
- 禁止事项：不改他域文件与共享面；不改 CrySirror crate；原始 `.pk`/Seen 档案零改写（哈希不变）；编码常数 GBK（变更走 design 决策记录）。

## 目标

Seen 文本提取（字节码内文本字段）→catalog 注入（GBK 重编码 + NLS 元数据）→覆盖产物→CrySirror reader 交叉读通过；未命中条目字节保真。
