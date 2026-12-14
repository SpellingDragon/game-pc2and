# Design: 04-pasture-m1

## M1 精确清零清单

1. **10 处动态音频点 + 四屏交互 Open 闭环（`04.1`）**：
   - 静态逆向 `audio_sites.rs` 中 10 处 `None`（动态寄存器/分支计算文件号）的 SE/Voice 触发点（`0x001731`、`0x001ac1`、`0x0034b1`、`0x01563e`、`0x0156d0`、`0x01ec81`、`0x038eca`、`0x039600`、`0x0399f3`、`0x039e0d`），按原生状态解析音轨编号并接通 `audio::trigger`（同时确认 BGM 组按循环模式播放）。
   - 补齐 `adapter.rs:939`（画廊屏）、`:1332`（委托行点击）、`:1355`（网络页格子点击）、`:1379`（技能购买路径），彻底消除点击即报错 `Open:`。
2. **核心玩法「隔离体检流程」+ 病人档案 + 选项菜单（`04.2`）**：
   - 静态还原 `SATD-pasture-examination-flow` 五入口（`0x10000a`/`0xf1bd`/`0x10f10`/`0x11430`/`0x11c93`）：物品列表、身份确认、部位选择、无异常/阴性/阳性结果分支与收尾写回病人记录；
   - 同步接通 `rules.rs:159` `choice-menus`（`0x2b990`）与 `rules.rs:163` `patient-records`（`0x27ce8`/`0x29480`），将这三项由 `Status::Open` 翻转为 `Status::Implemented` 并关闭 `SATD-pasture-examination-flow`。
3. **游玩路径条件调度与故事命令 kind（`04.3`）**：
   - 解码 `SATD-pasture-dialogue-residual` 中游玩路径触达的条件分支调度表、故事命令状态机（`0x36bd0` 的 kind `2/3/4/0x0a/0x0b/0x0c/0x0d/0x11/0x14`）及场景体（`0x42c9f`/`0x10000a`/`0x1baa0`/`0xf1bd`/`0x421d5`），将 `0xC4BDF58`/`0xC4BDF78` 接为活状态并移除 08.16 交付桥。
4. **原生存档 `save.dat` 映射恢复 `GameState`（`04.4`）**：
   - 还原 `SATD-pasture-save-import` 中 `0xC18` 槽记录对 `GameState`（天数、13 名病人全字段、信任/爆发/商店/暗网/委托/技能与剧情进度）的双向映射，支持从原生存档与自建存档完整恢复会话。

## M2 结转清册

- 经静态全量扫描证实仅在离线调试/极罕见未触达路径出现的剩余 `BEHAVIOURS` 底层 Win32 宿主描述行（如 `window-class`/`d3d11-device-init`/`hlsl-compile`/`d2d1-dwrite-factory` 等由共享宿主替代的行，按文档口径改标为宿主替代而非 Open）及未触达长尾未命名冷字节段。
