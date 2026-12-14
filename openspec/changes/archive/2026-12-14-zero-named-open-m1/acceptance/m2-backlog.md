# M2 结转总清册（zero-named-open-m1 冻结基线）

> 冻结日期：2026-12-14｜来源变更：`zero-named-open-m1`（40/40 叶闭环）｜用途：直接作为下档 M2 OpenSpec 变更的 S1 输入。
> 口径：本清册仅收录经静态全量扫描与实机五平面验收证实**不属于 M1 游玩主链**的长尾冷门分母、策略拒绝项与跨引擎架构议题；M1 游玩可达的音频、原生存读、UI 菜单、转场/视频、控制字符零崩溃防御均已在本档清零并经五平面真机 SHA-256 绑定放行。

## 一、M1 终态交付基线（SHA-256 冻结）

| 引擎 | 交付 APK（`~/Downloads`） | `source` SHA-256 | `artifact == installed` SHA-256 | 五平面结论 |
|---|---|---|---|---|
| WillPlus | `九人-CrySirror.apk` | `8677027882b83d67c1f7e5b7f46ea2a5ca53627081d420d962ebd2ba9a6d5dd2` | `5302f4a8805f35dd2ea8f864c7937fc9d72700af338eb3c872ceb4aee25886aa` | pass（非静音，gap=0） |
| Aoi | `Dragon-CrySirror.apk` | `0c8f33b374de5745643ff7b8b5b955e7f65de0038d9526c492a8e5c00be5e668` | `3de2b37e573e26818c7056875ce81d1014238ab4a6741dc4f183603a8d9729da` | pass（非静音，gap=0） |
| Pasture | `被隔离的人们-CrySirror.apk` | `9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67` | `6ab3927847166ea6b1685aebe33a0989045d5ad82004b658ae17655336bd34a5` | pass（非静音，gap=0） |
| SRPG Studio | `新説魔法少女-CrySirror.apk` | `07da783eb66fdc9fcd3d9da13e4dacb238566c665b41bbeee07c85ee0bf35d38` | `d966a348cace918fbbc9dac9a15a329567ac3c9604dcceaf70050747f337cb73` | pass（非静音，gap=0） |
| Artemis | `七人の孕女-CrySirror.apk` | `714519ad58b2460fd88c76bd0730dcfaf551b7192a59254ec620c9588a8e28ae` | `28c7ffb0695cceb1f3ff43e1d2d0186a6c05804812d4a54224457a722764d066` | pass（非静音，gap=0） |
| Bishop | `黒の教室-CrySirror.apk` | `2693ce5050e619f9c1928582ed1bebd719009a874b00639e64a04df7d9145858` | `3a5d6713894ae04f514cac96f14cd1f860b2170a56a44a72864504acf11fac3f` | pass（非静音，gap=0） |
| KiriKiri（`09.4` 反馈样本） | 内部实机验证包（`runtime-evidence-krkr.tsv`） | `6e78e5d7bc2a9efe7d4f93eb28758640b71a32856d54232a12cf74b34883dff0` | `0b7816a0edd7686ab461b8064aa7751076e48607addd3c0ca84127ed67166b36` | pass（非静音，零字形崩溃） |

## 二、九域 M2 结转明细（直接承接各域 `design.md`）

| 源域 | M2 结转项 | 归类 | M2 启动前置与验收口径 |
|---|---|---|---|
| `01-delivery-gate` | 将六台 M2 长尾分母清册并入 `delivery_gate` 零容忍扫描，从 M1/M2 分层豁免切换为「实质零 Open」单层规则 | 门禁升级 | 待六台 M2 项收口后统一切换 |
| `02-willplus-m1` | **无**（全部 8 项 `Partial` 已在 M1 一次清零；若后续静态全量审计新增非游玩路径冷门 WS2 opcode，须具名登记后并入 M2） | 零遗留 | 回归保持 0 Partial / 0 Open |
| `03-aoi-m1` | ① **SATD #6**：135 个静态实证当前脚本不可达的 `AGS.dll` 导出函数（冷门 `Open` syscall 分母）；② **SATD #7**：`tools/native_api_inventory.py` 补 `aoi` 生成 profile；③ **SATD #9**：PS Vita / Switch 主机宿主接入矩阵；④ 文档标注 `defined, unused by this game` 的 `0x63`/`0x64`/`0x65` | 长尾分母 + 工具链 | 逐项实证可达性或归档 `Unsupported`/宿主替代，同步 `native_api_inventory.py` |
| `04-pasture-m1` | 静态全量扫描证实仅在离线调试/极罕见未触达路径出现的剩余 `BEHAVIOURS` 底层 Win32 宿主描述行（如 `window-class`/`d3d11-device-init`/`hlsl-compile`/`d2d1-dwrite-factory` 等按宿主替代口径重标）及未触达长尾未命名冷字节段 | 宿主替代重标 + 长尾字节 | 完成宿主替代口径规范化与冷字节段覆盖验证 |
| `05-srpgstudio-m1` | 非游玩路径的编辑器/性能剖析器类 `ROOT_MEMBERS`（如 `getDataEditor`、`getResourceProfiler`、`getGlobalCustomRenderer`、`getObjectGenerator`、`getVideoManager` 等）、极罕见未触达事件指令类，以及剩余 `SATD-srpgstudio-project-fields`/`random-number`/`game-area` 长尾细节 | 长尾 API + 细目 | 区分「编辑器仅桌面」与「游玩可达」并补齐对应单测与文档口径 |
| `06-artemis-m1` | ① 24 项安全与跨平台政策拒绝的 `Route::Unsupported`（`httpget`/`httppost`/`purchase`/`trophy`/`callShellExecute`/`openbrowser`/`writeClipboard`/`vibrate`/`initNis`/`callOeAPI` 等）；② 调试/开发期诊断 Open tag（`debug`/`debugprint`/`debugreload`/`dumpMemoryStatus`/`restoreFontCache`/`loadPngComments`/`callnative`/`ime`）；③ 内部实现细目（`SATD-artemis-native-denominator` 静态未达 luabind、`window-caption`/`capture-consumer`/`deferred-volume-mount`） | 策略拒绝 + 诊断长尾 | 策略拒绝项固化白名单；诊断/luabind 长尾逐项补闭环或具名归档 |
| `07-bishop-m1` | ① `SATD-bishop-001`（148 Win32 导入层目标）；② `SATD-bishop-002`（222 Delphi 字符串头操作）；③ `SATD-bishop-003..008`（剩余未达 RTL/VMT/未映射目标）；④ `SATD-bishop-009`（53 动态操作数记录）；⑤ `SATD-bishop-lua-native` 游玩主链不触达的冷门 Lua 原生体；⑥ `SATD-bishop-pack-directory` 剩余容器头未知字段与 `SATD-bishop-snapshot` 共享 Lua 虚拟机全态序列化 | 长尾反编译分母 + 共享快照 | 共享 Lua 虚拟机全态序列化须单独走 `◉ 共享层报批` |
| `08-integration-and-delivery` | 本域无代码债结转；本清册直接作为 M2 新档 S1 输入 | 交接入口 | M2 启动时校验本清册与最新 `runtime-evidence.tsv` 一致性 |
| `09-glyph-control-and-l10n-guard` | 其余非 M1 CrySirror 引擎（如 QLIE、RealLive、BGI、CMVS 等）原生未汉化脚本的 `GlyphRun` 控制字符统一防御审计（M1 现役引擎与 `pc2android` 全部本地化链路已闭环） | 跨引擎架构 ADR | 如在共享渲染层统一过滤，须先立 ADR 并走 `◉ 共享层报批` |

## 三、M2 新档启动导览（S1 准入清单）

1. **前置基线**：确认六台 M1 交付包与 `tests/test_zero_open_gate.py`、`tests/test_glyph_control_l10n_guard.py` 回归全绿，共享 crate 基线零未批 diff。
2. **分域拆解建议**：
   - `M2-01`：文档口径与 `native_api_inventory`（Aoi `SATD #7`、Pasture Win32 宿主替代重标、Artemis 24 项 `Route::Unsupported` 策略固化）；
   - `M2-02`：长尾不可达分母清零（Aoi `SATD #6`、SRPG 编辑器/剖析器与细目、Artemis 诊断/luabind、Bishop `SATD-bishop-001..009`）；
   - `M2-03`：共享层专项 ADR（需 `◉ 共享层报批`）：Bishop 共享 Lua 快照序列化、非 M1 引擎 `GlyphRun` 统一控制字符过滤；
   - `M2-04`：`delivery_gate` 切换为实质零 Open 单层规则并复跑全量真机回归。
