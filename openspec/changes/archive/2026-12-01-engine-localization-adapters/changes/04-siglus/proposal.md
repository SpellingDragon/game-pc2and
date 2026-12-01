# Proposal: 04-siglus（Siglus 本地化适配器）

## 边界与依赖

- 依赖：00-core（契约、dispatch、fixture、探针）；格式参照 `~/.pc2android/crysirror/crates/crysirror-siglus-vm`（gameexe decode_text_guess：UTF-16LE 优先→Shift-JIS→UTF-8；UTF-16 路径占比最高）。
- 被依赖方：00-core dispatch（生产入口转调）。
- 接口面：`skills/pc2android/scripts/siglus_localization.py` 导出 `localize_siglus_game(game_root, catalog, executable=None) -> dict`（D6 报告 schema）。
- 禁止事项：不改他域文件与共享面；不改 CrySirror crate；原始 Scene.pck/档案零改写（哈希不变）；译文编码不得偏离 UTF-16LE（变更走 design 决策记录）。

## 目标

Scene.pck 内文本提取→catalog 注入（UTF-16LE）→覆盖产物→CrySirror reader 交叉读通过；未命中条目字节保真。
