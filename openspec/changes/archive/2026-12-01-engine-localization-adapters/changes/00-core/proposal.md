# Proposal: 00-core（本地化共享内核）

## 边界与依赖

- 依赖：无（本变更为最底层）。参照物：`qlie_localization.py` 既有契约形态（只读参照，不改）。
- 被依赖方：01-krkr、02-reallive、03-malie、04-siglus（四个独立使用方，满足「第二使用方独立存在」）。
- 接口面：`localization_core.py`（报告 schema 校验 + catalog 契约基元）、`localization_dispatch.py::localize_game(engine, game_root, catalog, executable=None)`（D6 冻结签名）、`tests/localization_fixtures.py`（合成档案构建器）、`tests/crossread/run_crossread.sh <engine> <path>`（CrySirror reader 交叉读探针）。
- 禁止事项：不改 `qlie_localization.py`/`pc2android.py` 既有翻译逻辑（仅允许 `pc2android.py` 暂存路径新增对 `localize_game` 的一处调用）；不改 `~/.pc2android/crysirror` 引擎 crate（探针只读）；不引入运行时翻译 JSON。

## 目标

1. 契约与报告 schema 冻结并可机判（缺失键=失败）。
2. dispatch 生产接线（αᶜ 消费者锚成立）。
3. 四引擎合成 fixture 工具 + 交叉读探针（静态验证的地基）。
4. 症状直译锚首日红（R33）。
