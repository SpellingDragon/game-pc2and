# Design: 03-pack-integration

符号见 SKILL §〇。静态决策（D 表）。

## D1 rgss3 探测规则

| 条件 | 判定 |
|---|---|
| `Game.ini` 存在且 Library 匹配 `RGSS30[01]\.dll` | RPG Maker VX Ace |
| `Game.rgss3a` 存在 | 同上（辅助） |
| 与 rmmv/rmmz（js/rpg_core.js、js/rmmz_core.js）互斥 | 优先级：rmmz → rmmv → rgss3 → 其他 |

inspect 载荷 additive：**顶层** `rgss3 = {archive, audioDir, fontsDir, hasPublicData, iniEncoding}`
（不嵌 `options`；`options` 列表结构不动）；`contract` 保持 1；Game.ini 按 cp932 容错解析（F6）。

## D2 暂存策略

| 项 | 规则 |
|---|---|
| `Game.rgss3a` | 原样复制，字节保真 |
| `Game.ini` | 原样（编码保留）；缺 Title 不阻断 |
| `Audio/ Fonts/` | 原样；字体占位校验（缺 `VL-Gothic-Regular.ttf` 注入占位并记录） |
| `PublicData.rvdata2` | 原样（存在时） |
| 路径安全 | 拒绝符号链接穿越与超长路径；不做内容改写 |

## D3 APK 布局

```
apk（输出 `<name>-Rgss3.apk`；applicationId 默认 com.p2a.rgss3.<slug>）:
  lib/<abi>/*.so                # reworked 动态产物清单（libSDL2*/libmkxp-z/libruby 等，⊘ 预设单一名）
  assets/game/**                # 预置游戏资源
  assets/licenses/              # GPL-3.0 文本 + SOURCE.txt（fork pin）+ 既有第三方许可
  classes.dex                   # reworked 应用层（GPL-3.0）
```

### 容量预算

`Game.rgss3a` 340MB 在 APK assets 与 `filesDir` 展开各占一份（约 2×）；构建时校验设备可用空间，
预置包体积在文档标注（Rgss3 APK 预计 >700MB，分 ABI 可减小 native 增量）。

## D4 CI 与文档

- `ci.yml` 增加 rgss3 分片（探测/暂存/组装单测，无 Android 构建时以结构断言代替）。
- 文档：`skills/pc2android/SKILL.md` 引擎列表与许可段、`CHANGELOG.md`、
  `README.md`/`README.zh-CN.md` 双语；许可清单含 GPL-3.0 与源码入口。
