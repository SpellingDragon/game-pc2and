# Design: t1-t3-engine-maturity-unification

## D1 症状与修法

| 症状编号 | 用户原话 | 修法路径 | 承载叶 |
|---|---|---|---|
| P1 | 结转 03.2 五台（Aoi/Pasture/Artemis/Bishop/WillPlus）缺素材与全资源清单推导、未按最新素材级门禁真机重跑，且 ~/Downloads 产物 SHA 与最新验证件漂移、回归文档 gap 统计过期。 | ADR-1: 在 skills/pc2android/scripts/render_evidence.py 为 Aoi/Pasture/Artemis/Bishop/WillPlus（随后扩展至 QLIE/KiriKiri/T3/RGSS/Godot/WebView）实现真实游戏数据解析的 expected_assets 与 derive_expected_resources，取代 unavailable 退化；同时在 CrySirror 仓修复 crysirror-scene/src/layer.rs 既有 crop_remaps_atlas_uvs 单测失败、将 localization_adapters._artemis_fingerprint 改为动态扫描 root.pfs* 分卷、把五台纳入 evaluate_frame_evidence_bound/evaluate_resource_evidence_bound 与 ~/Downloads SHA 一致性清白校验并完成真机重跑。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `01-m2-carryover-and-render-derivation#01.2`, `01-m2-carryover-and-render-derivation#01.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P2 | Artemis 指纹硬编码 4 个固定分卷换作即败，且 CrySirror 上游 origin/main 存在 crysirror-scene 既有单测失败需先清零。 | ADR-1: 在 skills/pc2android/scripts/render_evidence.py 为 Aoi/Pasture/Artemis/Bishop/WillPlus（随后扩展至 QLIE/KiriKiri/T3/RGSS/Godot/WebView）实现真实游戏数据解析的 expected_assets 与 derive_expected_resources，取代 unavailable 退化；同时在 CrySirror 仓修复 crysirror-scene/src/layer.rs 既有 crop_remaps_atlas_uvs 单测失败、将 localization_adapters._artemis_fingerprint 改为动态扫描 root.pfs* 分卷、把五台纳入 evaluate_frame_evidence_bound/evaluate_resource_evidence_bound 与 ~/Downloads SHA 一致性清白校验并完成真机重跑。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `01-m2-carryover-and-render-derivation#01.1`, `01-m2-carryover-and-render-derivation#01.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P3 | CrySirror 主力 QLIE/KiriKiri 游离于 open_census 单层零未裁定清册、素材级推导与五平面真机门禁之外，且 QLIE 寄生 15 处本地源码补丁维护沉重。 | ADR-2: 在 CrySirror 仓新建 crates/crysirror-qlie/open-ledger.tsv 与 crates/crysirror-krkr/open-ledger.tsv（全部非 Implemented/unsupported/SATD 项按五类终态具名裁定，零未裁定），将 qlie/krkr 纳入 pc2android.CRYSIRROR_CENSUS_ENGINES 与 open_census 校验；经实测验证 SpellingDragon/CrySirror fork 当前 HEAD (6dabab0e) 已 100% 原生合入 pc2android.py 中 15 处 patch_crysirror_*（13 处 QLIE + snapshot_nesting + audio，实测干跑 0 字节改写），在 02.2 彻底收敛移除这 15 处 ~7300 行寄生字符串补丁并替换为只读基线门禁 verify_crysirror_fork_baseline（配合 cargo test -p crysirror-qlie 原生回归与 11 个旧补丁单测同步收编）；在 test_delivery_path.py 新增 qlie_steps/krkr_steps 完成两套本机样本（~/Downloads/上老王论坛当老王-催眠游戏 与 ~/Downloads/膣内の異物-解压）真机闭环。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `02-qlie-krkr-census-and-gate#02.1`, `02-qlie-krkr-census-and-gate#02.2`, `02-qlie-krkr-census-and-gate#02.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P4 | T3 引擎（RealLive/Malie/Siglus）无表无法走 hymt3、Studio 不暴露翻译选项，Malie/Siglus 缺运行时覆盖包挂载与三台 open-ledger.tsv，且显式 localization_engine='krkr' 错落 _PACK 失抽。 | ADR-1: 在 skills/pc2android/scripts/render_evidence.py 为 Aoi/Pasture/Artemis/Bishop/WillPlus（随后扩展至 QLIE/KiriKiri/T3/RGSS/Godot/WebView）实现真实游戏数据解析的 expected_assets 与 derive_expected_resources，取代 unavailable 退化；同时在 CrySirror 仓修复 crysirror-scene/src/layer.rs 既有 crop_remaps_atlas_uvs 单测失败、将 localization_adapters._artemis_fingerprint 改为动态扫描 root.pfs* 分卷、把五台纳入 evaluate_frame_evidence_bound/evaluate_resource_evidence_bound 与 ~/Downloads SHA 一致性清白校验并完成真机重跑。；ADR-3: 在 reallive_localization.py / malie_localization.py / siglus_localization.py 实现标准 extract_units 与表回写封装，在 localization_adapters.py 升级为 can_extract=True 并暴露于 TEXT_ENGINE_SIGNATURES 与 studio_options.py（同时修复 localization_engine='krkr' 先落 _PACK 失抽缺陷）；在 CrySirror 侧为 crysirror-launch/malie.rs 挂载 *-loc.pack、为 crysirror-launch/detect.rs 与 crysirror-siglus-integrated 优先加载 Scene-loc.pck，补齐三台 open-ledger.tsv（open_census 显式支持 siglus→crysirror-siglus-integrated 映射）并解除 pc2android.py 的 runtime mount pending 占位。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `01-m2-carryover-and-render-derivation#01.1`, `03-crysirror-t3-l10n-unification#03.1`, `03-crysirror-t3-l10n-unification#03.2`, `03-crysirror-t3-l10n-unification#03.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P5 | 全扩 RGSS1/2/3（.rgssad/.rgss2a/.rgss3a 与 .rxdata/.rvdata/.rvdata2 及散装 Data/），补齐断点续跑、Studio cheat 暴露并接入统一 TSV 交付证据门禁。 | ADR-4: 复用 mkxp-z-android-reworked 已内置的 RGSS1/2/3 C++/Java 运行时能力：在 rgss3_archive.py 补齐 RGSSAD v1 (.rgssad/.rgss2a) 封装器；在 rgss3_localization.py 扩展支持 .rxdata (RPG::System.@words, Ruby 1.8 裸串与 I 标签) / .rvdata / .rvdata2 及散装 Data/ 抽取回写与作弊；在 pc2android.py 探测并暂存 rgss1/rgss2/rgss3（含散装 Data/+Graphics/）、写出准确 mkxp.json rgssVersion、接入 pipeline_state 断点续跑；在 studio_options.py 对 rgss1/2/3 暴露 cheat 与翻译；将 tools/rgss3_runtime_evidence.py 与 render_evidence/test_delivery_path 对齐至统一 TSV 帧与资源门禁协议。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `04-rgss-unified-gate#04.1`, `04-rgss-unified-gate#04.2`, `04-rgss-unified-gate#04.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P6 | 全扩 Godot 4 与 Godot 3/C#，补齐多版本探测、通用 Android 触屏输入、本地化抽取回写与字体回退、以及统一交付门禁。 | ADR-5: 扩展 godot_backend.py 支持 PCK 与源码目录探测并暴露 major_version(3/4)/config_version(4/5)/is_csharp 元数据；解除对 Godot 3 与 C#/Mono 的硬拒绝，按 (major_version, is_csharp) 路由 Godot 4 (PackedStringArray/gl_compatibility/.godot/exported/) 与 Godot 3 (PoolStringArray/GLES2-GLES3/.import/--no-window) 及 C# (.csproj/Mono/.NET 编辑器与模板前置检查，缺本机 Godot 3 或 .NET/Mono SDK 时具名报错而不假绿)；新增通用虚拟键盘/触屏输入 Autoload 模板取代仅修补 2 个脚本名；新增 godot_localization.py 实现 .po/.csv/.tscn/.tres/.gd/.cs 抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio/render_evidence 统一门禁。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2`, `05-godot-l10n-and-gate#05.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| P7 | 修复 NW.js preflight 误落 run_rpgm_preflight 与 Electron 单作硬编码，新增原生 Node/二进制插件阻断诊断，对齐 RMMV/RMMZ/Electron 门禁，并在 CLI 与文档中显式公开引擎支持分层（Tier 1/2/3）。 | ADR-6: 新增独立模块 skills/pc2android/scripts/webview_preflight.py 承载三项职责：(1) select_webview_preflight_mode 明确分离 rmmv/rmmz (rpgm) 与 nwjs/electron (generic)，彻底修复 pc2android.py:12728 nwjs 误落 run_rpgm_preflight 缺陷；(2) discover_electron_entry 支持标准单 app.asar 与多 asar 结构，解耦硬编码 base.asar/GameMain.html，同时补齐通用 NW.js 源码目录暂存；(3) scan_webview_native_addons 扫描目录、package.json、JS require 与 asar 索引中的 .node / FFI / native addon / 非系统 .so/.dylib，在 studio_inspect.problems、dry-run 与构建前具名阻断，杜绝静默打包进 Android WebView 崩溃。；ADR-7: 新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。 | `06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2`, `06-webview-preflight-and-e2e-closure#06.3` |

## ADR 架构决策记录

### ADR-1：结转五台及主力引擎统一接入 render_evidence 真实引擎推导与帧/资源门禁，同步清零上游既有单测与交付 SHA 漂移（常规）

- **决策**：在 skills/pc2android/scripts/render_evidence.py 为 Aoi/Pasture/Artemis/Bishop/WillPlus（随后扩展至 QLIE/KiriKiri/T3/RGSS/Godot/WebView）实现真实游戏数据解析的 expected_assets 与 derive_expected_resources，取代 unavailable 退化；同时在 CrySirror 仓修复 crysirror-scene/src/layer.rs 既有 crop_remaps_atlas_uvs 单测失败、将 localization_adapters._artemis_fingerprint 改为动态扫描 root.pfs* 分卷、把五台纳入 evaluate_frame_evidence_bound/evaluate_resource_evidence_bound 与 ~/Downloads SHA 一致性清白校验并完成真机重跑。
- **否决备选方案**：仅保留 SRPG Studio 的硬编码素材推导，其他引擎继续通过 PC2A_EXPECTED_ASSETS 外部手写清单或 unavailable 放行（否决理由：无法从游戏本体自动推导期望素材与分类资源数量，导致新旧门禁断层与纸面通过长期存在。）；搁置 crysirror-scene 上游既有单测失败与 Artemis 4 分卷硬编码（否决理由：上游单测红灯会掩盖双仓联动回归，固定 4 分卷会在换任一 Artemis 作品时直接崩溃。）
- **权衡**：需为各引擎维护轻量的只读资源索引解析器并重跑单模拟器串行真机验收；换来全部主力引擎在同一素材级与资源完整性门禁下无漂移交付。
- **承载叶**：`01-m2-carryover-and-render-derivation#01.1`, `01-m2-carryover-and-render-derivation#01.2`, `01-m2-carryover-and-render-derivation#01.3`

### ADR-2：QLIE 与 KiriKiri 双仓纳管单层零未裁定 open-ledger.tsv，收敛 QLIE 寄生源码补丁并接入统一五平面真机闭环（常规）

- **决策**：在 CrySirror 仓新建 crates/crysirror-qlie/open-ledger.tsv 与 crates/crysirror-krkr/open-ledger.tsv（全部非 Implemented/unsupported/SATD 项按五类终态具名裁定，零未裁定），将 qlie/krkr 纳入 pc2android.CRYSIRROR_CENSUS_ENGINES 与 open_census 校验；经实测验证 SpellingDragon/CrySirror fork 当前 HEAD (6dabab0e) 已 100% 原生合入 pc2android.py 中 15 处 patch_crysirror_*（13 处 QLIE + snapshot_nesting + audio，实测干跑 0 字节改写），在 02.2 彻底收敛移除这 15 处 ~7300 行寄生字符串补丁并替换为只读基线门禁 verify_crysirror_fork_baseline（配合 cargo test -p crysirror-qlie 原生回归与 11 个旧补丁单测同步收编）；在 test_delivery_path.py 新增 qlie_steps/krkr_steps 完成两套本机样本（~/Downloads/上老王论坛当老王-催眠游戏 与 ~/Downloads/膣内の異物-解压）真机闭环。
- **否决备选方案**：因 QLIE/KiriKiri 已有 91%–98% Handled 率而豁免其 open-ledger.tsv 与五平面门禁（否决理由：单层零未裁定契约明确拒绝分层豁免，高能力主力长期游离门禁之外会造成治理盲区。）；继续在 pc2android.py 中保留 7000 余行已合入 fork 的 QLIE 寄生补丁字符串替换（否决理由：上游微调即导致锚点断裂，维护成本极高且遮蔽 fork 真实基线状态；只读基线核验既保安全又根除寄生耦合。）
- **权衡**：需双仓联动核对 qlie.md/krkr.md 与源码全部未实现/不支持分支，并同步清理/收编 11 个历史补丁回灌单测；换来两大主力与六台既验引擎同尺治理并根除 ~7300 行脚本寄生耦合。
- **承载叶**：`02-qlie-krkr-census-and-gate#02.1`, `02-qlie-krkr-census-and-gate#02.2`, `02-qlie-krkr-census-and-gate#02.3`

### ADR-3：RealLive/Malie/Siglus 通过标准 extract_units 打通 hymt3，并在 CrySirror 原生挂载覆盖包（零原档改写）（常规）

- **决策**：在 reallive_localization.py / malie_localization.py / siglus_localization.py 实现标准 extract_units 与表回写封装，在 localization_adapters.py 升级为 can_extract=True 并暴露于 TEXT_ENGINE_SIGNATURES 与 studio_options.py（同时修复 localization_engine='krkr' 先落 _PACK 失抽缺陷）；在 CrySirror 侧为 crysirror-launch/malie.rs 挂载 *-loc.pack、为 crysirror-launch/detect.rs 与 crysirror-siglus-integrated 优先加载 Scene-loc.pck，补齐三台 open-ledger.tsv（open_census 显式支持 siglus→crysirror-siglus-integrated 映射）并解除 pc2android.py 的 runtime mount pending 占位。
- **否决备选方案**：绕过引擎原生覆盖包，在 SharedHost::submit_engine 对拆字后的 GlyphRun 做运行时文本替换（否决理由：RealLive/Malie 已拆为逐字 glyph_run，Siglus 为离屏软渲染整帧位图，在渲染后置层拦截无法正确换行与重定位；走原生 loose/覆盖包挂载保真度最高且零改写原始档案。）；保持 T3 仅支持人工对照表而不接 hymt3（否决理由：违背症状三件要求，无对照表时 Studio 无法翻译且形成明显能力断层。）
- **权衡**：需要双仓修改 Malie 与 Siglus 启动器/资源定位代码并补 Rust 集成测试；换来 T3 三台端到端原生保真本地化、原档零改写与 Studio 一致体验。
- **承载叶**：`03-crysirror-t3-l10n-unification#03.1`, `03-crysirror-t3-l10n-unification#03.2`, `03-crysirror-t3-l10n-unification#03.3`

### ADR-4：全扩 RGSS1/2/3（含散装 Data/ 与 RGSSAD v1 写回），接入断点续跑、Studio cheat 与统一 TSV 交付门禁（常规）

- **决策**：复用 mkxp-z-android-reworked 已内置的 RGSS1/2/3 C++/Java 运行时能力：在 rgss3_archive.py 补齐 RGSSAD v1 (.rgssad/.rgss2a) 封装器；在 rgss3_localization.py 扩展支持 .rxdata (RPG::System.@words, Ruby 1.8 裸串与 I 标签) / .rvdata / .rvdata2 及散装 Data/ 抽取回写与作弊；在 pc2android.py 探测并暂存 rgss1/rgss2/rgss3（含散装 Data/+Graphics/）、写出准确 mkxp.json rgssVersion、接入 pipeline_state 断点续跑；在 studio_options.py 对 rgss1/2/3 暴露 cheat 与翻译；将 tools/rgss3_runtime_evidence.py 与 render_evidence/test_delivery_path 对齐至统一 TSV 帧与资源门禁协议。
- **否决备选方案**：只把 RGSS3 接入统一门禁而不扩展 RGSS1/2（否决理由：用户已明确裁决全扩 RGSS1/2，且 mkxp-z-android-reworked 原生已支持 RGSS1/2，仅差 pc2android 侧解包/Marshal/暂存补齐。）；保留 tools/rgss3_runtime_evidence.py 独立 JSON 协议而不接入统一 TSV 门禁（否决理由：造成 RGSS 与 CrySirror/WebView 门禁标准割裂，无法复用 evaluate_render_evidence_bound 统一审计。）
- **权衡**：需兼容 RMXP/RMVX/RMVXA 三代 Marshal 数据结构差异与散装/归档双形态；换来全系 RGSS 游戏共享一套可续跑、可作弊、可统一门禁审计的构建链。
- **承载叶**：`04-rgss-unified-gate#04.1`, `04-rgss-unified-gate#04.2`, `04-rgss-unified-gate#04.3`

### ADR-5：全扩 Godot 4 与 Godot 3/C#，落地通用触屏输入、godot_localization.py 本地化与统一交付门禁（高风险）

- **决策**：扩展 godot_backend.py 支持 PCK 与源码目录探测并暴露 major_version(3/4)/config_version(4/5)/is_csharp 元数据；解除对 Godot 3 与 C#/Mono 的硬拒绝，按 (major_version, is_csharp) 路由 Godot 4 (PackedStringArray/gl_compatibility/.godot/exported/) 与 Godot 3 (PoolStringArray/GLES2-GLES3/.import/--no-window) 及 C# (.csproj/Mono/.NET 编辑器与模板前置检查，缺本机 Godot 3 或 .NET/Mono SDK 时具名报错而不假绿)；新增通用虚拟键盘/触屏输入 Autoload 模板取代仅修补 2 个脚本名；新增 godot_localization.py 实现 .po/.csv/.tscn/.tres/.gd/.cs 抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio/render_evidence 统一门禁。
- **否决备选方案**：维持仅限 Godot 4 + GDScript 且拒绝 Godot 3 与 C#（否决理由：用户已明确裁决全扩 Godot 3/C#。）；在本机缺少 Godot 3 编辑器与 .NET/Mono SDK 时跳过检验并伪报导出成功（否决理由：违反 AGENTS.md 缺工具链/基线须显式 fail 或具名 skip、绝不假绿的硬纪律。）
- **权衡**：Godot 3 与 C#/.NET 在本机无实装编辑器/SDK 与商业样本，真机导出实跑仅限于本机 Godot 4.7.2，Godot 3 与 C# 需通过严格的前置工具链诊断 + 零 mock 合成夹具验证恢复/兼容/本地化/门禁全链路。
- **承载叶**：`05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2`, `05-godot-l10n-and-gate#05.3`

### ADR-6：拆分独立 webview_preflight.py 修复 NW.js 预检错分流、解耦 Electron 单作硬编码并落地原生插件阻断诊断（常规）

- **决策**：新增独立模块 skills/pc2android/scripts/webview_preflight.py 承载三项职责：(1) select_webview_preflight_mode 明确分离 rmmv/rmmz (rpgm) 与 nwjs/electron (generic)，彻底修复 pc2android.py:12728 nwjs 误落 run_rpgm_preflight 缺陷；(2) discover_electron_entry 支持标准单 app.asar 与多 asar 结构，解耦硬编码 base.asar/GameMain.html，同时补齐通用 NW.js 源码目录暂存；(3) scan_webview_native_addons 扫描目录、package.json、JS require 与 asar 索引中的 .node / FFI / native addon / 非系统 .so/.dylib，在 studio_inspect.problems、dry-run 与构建前具名阻断，杜绝静默打包进 Android WebView 崩溃。
- **否决备选方案**：在 COMPAT_JS 中继续对未知 require() 静默返回空对象 {}（否决理由：将必崩的原生 Node 插件伪装放行至 APK 产物，违背早发现、早阻断的交付门禁原则。）；继续把所有预检与扫描逻辑直接堆进 14000 行的 pc2android.py（否决理由：放大并发修改冲突与回归面；抽为无反向依赖的独立模块便于零 mock 单测与清晰架构边界。）
- **权衡**：新增 1 个聚焦脚本模块与独立测试；换来清晰单向依赖、Wave 1 无冲突并行落地与可复跑阻断诊断。
- **承载叶**：`06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2`

### ADR-7：建立权威引擎支持分层目录 engine_tiers.py（Tier 1/2/3 与 L0 显式边界），CLI/Studio/文档同源治理（常规）

- **决策**：新增 skills/pc2android/scripts/engine_tiers.py 作为引擎支持分层的单一事实源：将已过全链路素材级门禁与零未裁定清册的引擎标为 Tier 1（完整验证），合成夹具闭环/缺商业样本或待补工具链的标为 Tier 2（过渡/夹具闭环），仅做探测透传的其余 CrySirror ~19 台标为 Tier 3（实验透传），CrySirror 上游新增未接 5 台（renpy/unity/tyrano/cocos2d/naughty_dog）显式标为未接 L0；通过 pc2android --list-engines、studio_inspect 输出 support_tier/maturity 与 README/SKILL 同源展示，杜绝透传引擎冒充生产引擎。
- **否决备选方案**：只在 Markdown 文档中手写支持列表而不入代码契约（否决理由：文档与 CLI/Studio 极易再次漂移，用户与前端无法机判当前引擎真实成熟度层级。）
- **权衡**：新增轻量只读目录模块并同步更新文档与 CLI 参数；换来全仓统一、可测试、可向 Studio 透出的清晰成熟度边界。
- **承载叶**：`06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2`, `06-webview-preflight-and-e2e-closure#06.3`

## 架构组件端口与状态主权增量

- **strict_edges**：开启（闭合拓扑拦截未声明跨模块暗边）

### 模块与端口增量

| 模块 (Op) | 路径前缀 | 端口 (Op / Breaking) | 签名 | 公开符号 | 承载叶 |
|---|---|---|---|---|---|
| `crysirror_scene` (`~ modify`) | `crates/crysirror-scene/src/layer.rs` | `layer_frame_crop` (`keep`, compat) | LayerSystem / LayerSpec / LayerCommand 在旋转前正确重映射 source_crop atlas UV 并保留子节点与内容尺寸（保持对外签名不变，由 cargo test -p crysirror-scene 验证） | `LayerSystem`, `LayerSpec`, `LayerCommand` | `01-m2-carryover-and-render-derivation#01.1` |
| `render_evidence` (`~ modify`) | `skills/pc2android/scripts/render_evidence.py` | `engine_render_derivation` (`~ modify`, compat) | expected_assets(engine, game_dir, manifest_path) / derive_expected_resources(engine, game_dir, manifest_path) 覆盖 CrySirror/RGSS/Godot/WebView 全部目标引擎 | `expected_assets`, `derive_expected_resources`, `verify_frames_manifest`, `verify_resource_manifest` | `01-m2-carryover-and-render-derivation#01.2`, `02-qlie-krkr-census-and-gate#02.2`, `03-crysirror-t3-l10n-unification#03.3`, `04-rgss-unified-gate#04.3`, `05-godot-l10n-and-gate#05.3`, `06-webview-preflight-and-e2e-closure#06.2` |
| `open_census` (`~ modify`) | `skills/pc2android/scripts/open_census.py` | `open_ledger_scan` (`~ modify`, compat) | scan_engine(root, engine) / unadjudicated(report) 支持全部 11 台 CrySirror 纳管引擎及 siglus→crysirror-siglus-integrated 映射 | `scan_engine`, `unadjudicated` | `02-qlie-krkr-census-and-gate#02.1`, `03-crysirror-t3-l10n-unification#03.2` |
| `crysirror_qlie` (`keep`) | `crates/crysirror-qlie/src/adapter.rs` | `qlie_adapter` (`keep`, compat) | QlieVm / register 原生承载已合入 fork 的 QLIE 行为并配齐 open-ledger.tsv（零 Rust 源码改动，由 cargo test -p crysirror-qlie 验证） | `QlieVm`, `register` | `02-qlie-krkr-census-and-gate#02.2` |
| `crysirror_t3_mount` (`~ modify`) | `crates/crysirror-launch/src/detect/malie.rs` | `t3_overlay_mount` (`keep`, compat) | detect(dir, names, name) 在保持探测签名不变下为 Malie 挂载 *-loc.pack 覆盖层；Siglus 优先解析 Scene-loc.pck 覆盖 Scene.pck（由 cargo test -p crysirror-launch / crysirror-siglus-integrated 验证） | `detect` | `03-crysirror-t3-l10n-unification#03.2` |
| `localization_adapters` (`~ modify`) | `skills/pc2android/scripts/localization_adapters.py` | `adapter_registry` (`~ modify`, compat) | adapter_for(engine, localization_engine=None) 对全部文本引擎（含 RealLive/Malie/Siglus/RGSS1-3/Godot/KRKR）返回 can_extract=True 适配器 | `adapter_for`, `_artemis_fingerprint`, `CRYSIRROR_TEXT_ENGINES` | `01-m2-carryover-and-render-derivation#01.1`, `03-crysirror-t3-l10n-unification#03.1`, `04-rgss-unified-gate#04.2`, `05-godot-l10n-and-gate#05.2` |
| `t3_localization_scripts` (`~ modify`) | `skills/pc2android/scripts/reallive_localization.py` | `reallive_extract_units` (`~ modify`, compat) | extract_units(game_root, executable=None) -> list[tuple[str, str]] | `extract_units`, `localize_reallive_game` | `03-crysirror-t3-l10n-unification#03.1` |
| `malie_localization` (`~ modify`) | `skills/pc2android/scripts/malie_localization.py` | `malie_extract_units` (`~ modify`, compat) | extract_units(game_root, executable=None) -> list[tuple[str, str]] | `extract_units`, `localize_malie_game` | `03-crysirror-t3-l10n-unification#03.1` |
| `siglus_localization` (`~ modify`) | `skills/pc2android/scripts/siglus_localization.py` | `siglus_extract_units` (`~ modify`, compat) | extract_units(game_root, executable=None) -> list[tuple[str, str]] | `extract_units`, `localize_siglus_game` | `03-crysirror-t3-l10n-unification#03.1` |
| `rgss_archive` (`~ modify`) | `skills/pc2android/scripts/rgss3_archive.py` | `rgss_archive_rw` (`~ modify`, compat) | Archive + build(entries, version=3) / build_v1(entries) 支持 RGSS1/2/3 往返写回 | `Archive`, `build`, `build_v1` | `04-rgss-unified-gate#04.1` |
| `rgss_localization` (`~ modify`) | `skills/pc2android/scripts/rgss3_localization.py` | `rgss_l10n_and_cheat` (`~ modify`, compat) | extract_units_for_root / apply_table / apply_cheats 全支持 RGSS1/2/3 与散装 Data/ | `extract_units_for_root`, `apply_table`, `apply_cheats` | `04-rgss-unified-gate#04.1` |
| `rgss_evidence_tool` (`~ modify`) | `tools/rgss3_runtime_evidence.py` | `rgss_tsv_evidence` (`+ add`, compat) | write_unified_tsv_evidence(...) 产出绑定 artifact_sha 的 TSV 证据并与旧 JSON 兼容 | `write_unified_tsv_evidence` | `04-rgss-unified-gate#04.3` |
| `godot_localization` (`+ add`) | `skills/pc2android/scripts/godot_localization.py` | `godot_l10n_api` (`+ add`, compat) | extract_units(project_root) / apply_table(project_root, table) / project_fingerprint(project_root) | `extract_units`, `apply_table`, `project_fingerprint` | `05-godot-l10n-and-gate#05.2` |
| `godot_backend` (`~ modify`) | `skills/pc2android/scripts/godot_backend.py` | `godot_multi_version` (`~ modify`, compat) | detect_godot_source / validate_recovery_report / apply_android_compatibility / GodotBackend 支持 Godot 3/4 与 C# | `detect_godot_source`, `validate_recovery_report`, `apply_android_compatibility`, `GodotBackend` | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2`, `05-godot-l10n-and-gate#05.3` |
| `webview_preflight` (`+ add`) | `skills/pc2android/scripts/webview_preflight.py` | `webview_preflight_api` (`+ add`, compat) | scan_webview_native_addons(source_root) / select_webview_preflight_mode(engine) / discover_electron_entry(stage_dir) | `scan_webview_native_addons`, `select_webview_preflight_mode`, `discover_electron_entry` | `06-webview-preflight-and-e2e-closure#06.1` |
| `engine_tiers` (`+ add`) | `skills/pc2android/scripts/engine_tiers.py` | `engine_tier_catalog` (`+ add`, compat) | engine_tier_info(engine, sub_engine=None) / list_engine_tiers() -> list[dict] | `engine_tier_info`, `list_engine_tiers`, `ENGINE_TIER_CATALOG` | `06-webview-preflight-and-e2e-closure#06.1` |
| `studio_options` (`~ modify`) | `skills/pc2android/scripts/studio_options.py` | `studio_catalog` (`~ modify`, compat) | translation_capable(info) / build_options(info) 覆盖 T3/RGSS1-3/Godot 及 RGSS cheat | `translation_capable`, `build_options` | `03-crysirror-t3-l10n-unification#03.1`, `04-rgss-unified-gate#04.2`, `05-godot-l10n-and-gate#05.2` |
| `pc2android_core` (`~ modify`) | `skills/pc2android/scripts/pc2android.py` | `pc2android_cli_and_gates` (`~ modify`, compat) | detect_engine / studio_inspect / preflight_apk / CRYSIRROR_CENSUS_ENGINES / verify_crysirror_fork_baseline / evaluate_render_evidence_bound / run_rgss3_pipeline | `detect_engine`, `studio_inspect`, `preflight_apk`, `CRYSIRROR_CENSUS_ENGINES`, `verify_crysirror_fork_baseline`, `evaluate_render_evidence_bound`, `run_rgss3_pipeline` | `02-qlie-krkr-census-and-gate#02.2`, `03-crysirror-t3-l10n-unification#03.3`, `04-rgss-unified-gate#04.2`, `06-webview-preflight-and-e2e-closure#06.2` |
| `delivery_harness` (`~ modify`) | `tests/test_delivery_path.py` | `delivery_suite` (`~ modify`, compat) | DELIVERY / qlie_steps / krkr_steps / TestDeliveryPath._run_delivery 统一产出帧与全资源 TSV 证据 | `DELIVERY`, `TestDeliveryPath` | `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.3`, `04-rgss-unified-gate#04.3`, `05-godot-l10n-and-gate#05.3`, `06-webview-preflight-and-e2e-closure#06.2` |
| `delivery_gate` (`~ modify`) | `tests/test_zero_open_gate.py` | `unified_delivery_gate` (`~ modify`, compat) | TestZeroOpenGate 覆盖全家族帧/资源/open-census 绑定与 Downloads 产物 SHA 清白断言 | `TestZeroOpenGate`, `APK_ENGINE_MAP` | `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.3`, `04-rgss-unified-gate#04.3`, `05-godot-l10n-and-gate#05.3`, `06-webview-preflight-and-e2e-closure#06.2` |

### 依赖边增量

| 依赖边 | Op | 契约 | 理由 | 承载叶 |
|---|---|---|---|---|
| `localization_adapters -> rgss_localization` | `keep` | `extract_units_for_root / apply_table` | 既有 RGSS 本地化适配器委托 rgss3_localization 抽取与回写 | `04-rgss-unified-gate#04.2` |
| `localization_adapters -> t3_localization_scripts` | `+ add` | `reallive_localization.extract_units / localize_reallive_game` | RealLive 升级为 can_extract=True 适配器 | `03-crysirror-t3-l10n-unification#03.1` |
| `localization_adapters -> malie_localization` | `+ add` | `malie_localization.extract_units / localize_malie_game` | Malie 升级为 can_extract=True 适配器 | `03-crysirror-t3-l10n-unification#03.1` |
| `localization_adapters -> siglus_localization` | `+ add` | `siglus_localization.extract_units / localize_siglus_game` | Siglus 升级为 can_extract=True 适配器 | `03-crysirror-t3-l10n-unification#03.1` |
| `localization_adapters -> godot_localization` | `+ add` | `godot_localization.extract_units / apply_table / project_fingerprint` | Godot 注册为 can_extract=True 本地化适配器 | `05-godot-l10n-and-gate#05.2` |
| `rgss_localization -> rgss_archive` | `keep` | `Archive / build / build_v1` | RGSS Marshal 抽取回写读写 RGSSAD v1/v3 归档 | `04-rgss-unified-gate#04.1` |
| `rgss_evidence_tool -> render_evidence` | `+ add` | `derive_expected_resources / write_frames_manifest` | RGSS 证据工具接入统一 TSV 帧与资源证据格式 | `04-rgss-unified-gate#04.3` |
| `studio_options -> localization_adapters` | `keep` | `CRYSIRROR_TEXT_ENGINES` | Studio 选项目录依据适配器表开放本地化选项 | `03-crysirror-t3-l10n-unification#03.1` |
| `godot_backend -> pc2android_core` | `keep` | `主构建辅助、本地化规划与工具链目录` | 既有 godot_backend 复用 pc2android 主管线辅助函数 | `05-godot-l10n-and-gate#05.1` |
| `godot_backend -> godot_localization` | `+ add` | `extract_units / apply_table` | Godot 构建链在导出前执行本地化表抽取/回写与字体回退 | `05-godot-l10n-and-gate#05.2` |
| `godot_backend -> render_evidence` | `+ add` | `derive_expected_resources` | Godot 导出收口产出/校验统一资源清单证据 | `05-godot-l10n-and-gate#05.3` |
| `pc2android_core -> render_evidence` | `keep` | `expected_assets / derive_expected_resources / verify_*` | 主构建与交付门禁调用素材/资源推导与校验 | `01-m2-carryover-and-render-derivation#01.2` |
| `pc2android_core -> open_census` | `keep` | `scan_engine / unadjudicated` | CrySirror 暂存期强制执行单层零未裁定清册扫描 | `02-qlie-krkr-census-and-gate#02.2` |
| `pc2android_core -> localization_adapters` | `keep` | `adapter_for / CRYSIRROR_TEXT_ENGINES` | 主构建调用统一本地化适配器分派 | `03-crysirror-t3-l10n-unification#03.3` |
| `pc2android_core -> t3_localization_scripts` | `keep` | `localize_reallive_game` | 既有 RealLive 覆盖包暂存调用 | `03-crysirror-t3-l10n-unification#03.3` |
| `pc2android_core -> malie_localization` | `+ add` | `localize_malie_game` | Malie 覆盖包暂存解除 runtime mount pending | `03-crysirror-t3-l10n-unification#03.3` |
| `pc2android_core -> siglus_localization` | `+ add` | `localize_siglus_game` | Siglus Scene-loc.pck 暂存解除 runtime mount pending | `03-crysirror-t3-l10n-unification#03.3` |
| `pc2android_core -> rgss_localization` | `keep` | `extract_units_for_root / apply_table / apply_cheats` | RGSS 管线调用本地化与作弊模块 | `04-rgss-unified-gate#04.2` |
| `pc2android_core -> rgss_archive` | `+ add` | `Archive` | RGSS1/2/3 探测与暂存校验归档格式 | `04-rgss-unified-gate#04.2` |
| `pc2android_core -> godot_backend` | `keep` | `detect_godot_source / run_godot_pipeline` | 主管线分派 Godot 探测与构建 | `05-godot-l10n-and-gate#05.1` |
| `pc2android_core -> studio_options` | `keep` | `build_options / backend_version` | studio_inspect 生成 Studio 选项目录 | `04-rgss-unified-gate#04.2` |
| `pc2android_core -> webview_preflight` | `+ add` | `scan_webview_native_addons / select_webview_preflight_mode / discover_electron_entry` | 接入 NW.js/Electron 预检分流、单作解耦与原生插件阻断诊断 | `06-webview-preflight-and-e2e-closure#06.2` |
| `pc2android_core -> engine_tiers` | `+ add` | `engine_tier_info / list_engine_tiers` | CLI --list-engines 与 studio_inspect 暴露权威引擎支持分层 | `06-webview-preflight-and-e2e-closure#06.2` |
| `delivery_harness -> render_evidence` | `keep` | `expected_assets / derive_expected_resources / write_*` | 官方设备验收 harness 调用素材与资源清单推导并落盘 TSV 证据 | `01-m2-carryover-and-render-derivation#01.3` |
| `delivery_harness -> pc2android_core` | `+ add` | `detect_engine / stage / build helpers` | 扩展 harness 覆盖 QLIE/KiriKiri/RGSS/Godot/WebView 统一交付路径 | `02-qlie-krkr-census-and-gate#02.3`, `04-rgss-unified-gate#04.3`, `06-webview-preflight-and-e2e-closure#06.2` |
| `delivery_gate -> pc2android_core` | `keep` | `evaluate_render_evidence_bound / evaluate_resource_evidence_bound` | 门禁测试调用生产判定函数 | `01-m2-carryover-and-render-derivation#01.3` |
| `delivery_gate -> render_evidence` | `keep` | `verify_frames_manifest / verify_resource_manifest` | 门禁测试直接校验帧与资源证据表 | `01-m2-carryover-and-render-derivation#01.3` |
| `render_evidence -> rgss_archive` | `+ add` | `Archive 只读枚举 .rgssad/.rgss2a/.rgss3a 归档条目` | 04.3 推导 RGSS1/2/3 期望资源清单时直接复用零出度底层模块 rgss3_archive.Archive，避免重复实现解密解析且保持无环 | `04-rgss-unified-gate#04.3` |
| `render_evidence -> webview_preflight` | `+ add` | `discover_electron_entry 只读解析 Electron/WebView 入口与资源清单` | 06.2 推导 Electron/WebView 期望资源清单时复用零出度独立模块 webview_preflight 的标准入口解析且保持无环 | `06-webview-preflight-and-e2e-closure#06.2` |

### 状态主权表（Authority / Projection）

| 状态ID | 类型 | Op | 载体 | 承载模块 | derived_from | invalidated_by | rebuilt_by | 承载叶 |
|---|---|---|---|---|---|---|---|---|
| `crysirror_open_ledgers` | `authority` | `~ modify` | `crates/crysirror-<engine>/open-ledger.tsv（含 qlie/krkr/reallive/malie/siglus-integrated）` | `open_census` | 各引擎 docs/native-api/<engine>.md 与 crates 源码未实现/不支持分支人工+机扫核查 | CrySirror crate 新增未裁定 Open/SATD 分支或删除绑定预处理凭据 | open_census.scan_engine 全量重扫并经单层零未裁定门禁复验 | `02-qlie-krkr-census-and-gate#02.1`, `03-crysirror-t3-l10n-unification#03.2` |
| `t3_runtime_override_packs` | `projection` | `+ add` | `staged game root 下的 SEENnnnn.TXT / <game>-loc.pack / Scene-loc.pck` | `t3_localization_scripts` | 原始游戏归档（只读零改写）+ LocalizationTable 译文表 | 原始游戏指纹变化或译文表更新 | reallive/malie/siglus_localization.localize_* 重新生成覆盖产物 | `03-crysirror-t3-l10n-unification#03.1`, `03-crysirror-t3-l10n-unification#03.3` |
| `rgss_pipeline_checkpoint` | `authority` | `+ add` | `.pc2android-state.json（与 skills/pc2android/scripts/pipeline_state.py:18 STATE_NAME 对齐的 RGSS1/2/3 断点续跑状态）` | `pc2android_core` | RGSS1/2/3 构建阶段完成凭据与输入指纹 | 源目录、翻译源或作弊/ABI 参数变化（PipelineState options_fingerprint / tree_fingerprint 失配） | run_rgss3_pipeline（pc2android.py:13416 扩展兼容 RGSS1/2/3 并经 pipeline_state.PipelineState 幂等重建并推进阶段检查点） | `04-rgss-unified-gate#04.2` |
| `godot_l10n_projection` | `projection` | `+ add` | `recovered/staged project 中的 pc2a_l10n.po + pc2a_touch_overlay.gd + project.godot 覆写项` | `godot_backend` | 原始 PCK/源码工程文本单元 + LocalizationTable + 通用触屏模板 | apply_android_compatibility（源 PCK/项目指纹、目标语言或译文表变化时全量覆写） | apply_android_compatibility（联动 godot_localization.apply_table 全量重写暂存工程） | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2` |
| `webview_addon_diagnostic` | `projection` | `+ add` | `studio_inspect.problems 与 preflight report.json 中的 native_addons 阻断列表` | `webview_preflight` | 游戏目录、package.json、JS require 与 *.asar 头部索引只读扫描 | 源游戏文件或 asar 变更 | webview_preflight.scan_webview_native_addons 每次预检/检测即时重扫 | `06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2` |
| `engine_tier_registry` | `authority` | `+ add` | `skills/pc2android/scripts/engine_tiers.py (ENGINE_TIER_CATALOG)` | `engine_tiers` | 各引擎本地化、零未裁定清册、素材推导与真机/夹具验收实证状态 | 任一引擎升级/降级门禁或新引擎接入 | 显式更新 ENGINE_TIER_CATALOG 并通过 test_engine_tiers 与文档一致性检查 | `06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2` |
| `downloads_delivery_binding` | `authority` | `~ modify` | `delivery-frames-<engine>.tsv + delivery-resources-<engine>.tsv + runtime-evidence.tsv 与 ~/Downloads/*.apk SHA-256 绑定` | `delivery_gate` | 官方 harness 真机重跑输出与最终交付 APK SHA-256 | 任一 APK 重建导致 SHA-256 变更或交付目录残留旧包 | TestDeliveryPath._run_delivery 重跑并将合格 APK 原子替换入 ~/Downloads、移出旧包 | `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.3`, `06-webview-preflight-and-e2e-closure#06.3` |

## 核心逻辑增量（时序分叉与状态机异常三态）

#### 时序分叉 SEQ-RENDER-CENSUS-GATE：CrySirror 主力交付验收：纸面 unavailable/缺账本 vs 全引擎素材推导 + 单层零未裁定 + Downloads SHA 清白

- **参与者**：pc2android_core、open_census、render_evidence、delivery_harness、delivery_gate | **等价性**：`behavioral_change` | **承载叶**：`01-m2-carryover-and-render-derivation#01.2`, `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.1`, `02-qlie-krkr-census-and-gate#02.2`, `02-qlie-krkr-census-and-gate#02.3`
- **共享前置（shared_prefix）**：`pc2android_core -> pc2android_core`: 探测 CrySirror 目标引擎并启动构建与交付验收
- **分叉点（divergence_point）**：零未裁定清册覆盖、资源/素材推导与交付 SHA 校验

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | 仅 SRPG 支持素材/资源推导，五台结转回 unavailable；QLIE/KiriKiri 游离于 open_census 与五平面门禁之外；Downloads 残留旧 M2 SHA APK | 全部 11 台纳管 CrySirror 引擎强制过 open_census 零未裁定；五台结转+QLIE/KiriKiri 走真实引擎逻辑资源/素材推导；gate 校验帧/资源证据并比对 ~/Downloads APK SHA 零漂移 |
| 控制流分支 | `pc2android_core -> open_census`: 只扫 6 台引擎，跳过 qlie/krkr/T3（QLIE/KiriKiri 无 open-ledger.tsv 仍放行）；`delivery_harness -> render_evidence`: 五台结转返回 unavailable，退化为非黑帧检查（无 delivery-frames/delivery-resources 绑定） | `pc2android_core -> open_census`: scan_engine 强制校验 qlie/krkr/reallive/malie/siglus 零未裁定；`delivery_harness -> render_evidence`: expected_assets + derive_expected_resources 推导真实期望并写双 TSV 证据；`delivery_gate -> render_evidence`: verify_frames_manifest + verify_resource_manifest + Downloads SHA 一致性校验 |

- **共享收尾（shared_suffix）**：`delivery_gate -> delivery_gate`: 输出最终可交付或阻断裁决

#### 时序分叉 SEQ-T3-L10N-OVERLAY：T3 引擎（RealLive/Malie/Siglus）本地化与运行期加载：无抽取+未挂载 vs 标准 extract_units + 原生覆盖包挂载

- **参与者**：studio_options、localization_adapters、t3_localization_scripts、pc2android_core、crysirror_t3_mount | **等价性**：`behavioral_change` | **承载叶**：`03-crysirror-t3-l10n-unification#03.1`, `03-crysirror-t3-l10n-unification#03.2`, `03-crysirror-t3-l10n-unification#03.3`
- **共享前置（shared_prefix）**：`pc2android_core -> studio_options`: studio_inspect 识别 RealLive/Malie/Siglus 引擎签名
- **分叉点（divergence_point）**：适配器抽取能力与运行时覆盖包挂载

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | 三台仅落入 _PACK（extract=None），Studio 隐藏翻译选项、CLI 拒收 hymt3；Malie/Siglus 暂存标 runtime mount pending 且引擎不挂载 *-loc.pack / Scene-loc.pck | 三台全部升级为 can_extract=True 并暴露于 Studio；hymt3/对照表生成零原档改写覆盖包；Malie 挂载 *-loc.pack、Siglus 优先解析 Scene-loc.pck |
| 控制流分支 | `studio_options -> localization_adapters`: translation_capable 返回 False，CLI 硬拒 hymt3；`pc2android_core -> crysirror_t3_mount`: 仅挂 data*.dat / Scene.pck，忽略本地化覆盖包 | `localization_adapters -> t3_localization_scripts`: 调用 extract_units 生成 LocalizationTable 并驱动 hymt3/表合并；`pc2android_core -> crysirror_t3_mount`: 暂存 SEENnnnn.TXT / *-loc.pack / Scene-loc.pck 并由引擎高优先级挂载 |

- **共享收尾（shared_suffix）**：`pc2android_core -> pc2android_core`: hash_tree 复核原始游戏档案零字节改写

#### 时序分叉 SEQ-RGSS-GODOT-UNIFIED：RGSS1/2/3 与 Godot 3/4/C# 全扩构建及统一交付门禁

- **参与者**：pc2android_core、rgss_localization、godot_backend、godot_localization、render_evidence | **等价性**：`behavioral_change` | **承载叶**：`04-rgss-unified-gate#04.1`, `04-rgss-unified-gate#04.2`, `04-rgss-unified-gate#04.3`, `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2`, `05-godot-l10n-and-gate#05.3`
- **共享前置（shared_prefix）**：`pc2android_core -> pc2android_core`: 探测 RGSS(1/2/3 含散装) 或 Godot(3/4/C# 含源码目录)
- **分叉点（divergence_point）**：版本支持、本地化/输入适配与交付证据协议

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | RGSS 仅认 RGSS3+Game.rgss3a、无断点无 Studio cheat、写孤立 JSON；Godot 硬拒 3.x 与 C#、无本地化无通用触屏、打印 device preflight not performed | RGSS1/2/3 全支持 v1/v3 归档与散装目录、断点续跑与 Studio cheat；Godot 按 (3/4, C#) 路由兼容补丁、通用触屏与 godot_localization；两者统一产出并校验 TSV 帧与资源证据 |
| 控制流分支 | `pc2android_core -> rgss_localization`: 硬编码 .rvdata2 与 Game.rgss3a，漏 RGSS1/2 与散装 Data/；`pc2android_core -> godot_backend`: 遇 Godot 3/C# 直接抛错，Godot 4 跳过翻译且无统一 TSV 门禁 | `pc2android_core -> rgss_localization`: 按版本读写 .rgssad/.rgss2a/.rgss3a 与 .rxdata/.rvdata/.rvdata2，记断点检查点；`godot_backend -> godot_localization`: 执行多版本兼容/触屏注入与本地化抽取回写，并做前置工具链校验；`pc2android_core -> render_evidence`: 调用 derive_expected_resources 与统一 TSV 证据门禁校验 |

- **共享收尾（shared_suffix）**：`pc2android_core -> pc2android_core`: 输出通过统一门禁或具名缺工具链/阻断报告

#### 时序分叉 SEQ-WEBVIEW-PREFLIGHT-TIER：WebView 预检与引擎支持分层：误分流/静默放行原生插件 vs 具名阻断 + 显式分层目录

- **参与者**：pc2android_core、webview_preflight、engine_tiers、delivery_gate | **等价性**：`behavioral_change` | **承载叶**：`06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2`, `06-webview-preflight-and-e2e-closure#06.3`
- **共享前置（shared_prefix）**：`pc2android_core -> engine_tiers`: 探测引擎并附带权威 support_tier/maturity 元数据
- **分叉点（divergence_point）**：NW.js/Electron 原生插件扫描与 preflight 模式路由

| 维度 | 变更前（Before） | 变更后（After） |
|---|---|---|
| 守卫条件 | nwjs 误入 run_rpgm_preflight 必然超时；stage_electron 硬要求 base.asar/GameMain.html；含 .node/FFI 插件被静默打包且 COMPAT_JS 返回 {} | 先经 scan_webview_native_addons 扫描并在发现原生插件时具名阻断；无原生插件时按 select_webview_preflight_mode 将 nwjs/electron 路由至 generic preflight、rmmv/rmmz 路由至 rpgm preflight，并接入统一门禁 |
| 控制流分支 | `pc2android_core -> pc2android_core`: 忽略 .node/FFI 依赖并把 nwjs 送进 run_rpgm_preflight | `pc2android_core -> webview_preflight`: scan_webview_native_addons 具名阻断 .node/FFI/native addon；`pc2android_core -> webview_preflight`: select_webview_preflight_mode + discover_electron_entry 准确分流与通用暂存；`delivery_gate -> pc2android_core`: 按统一门禁验收 RMMV/RMMZ/Electron 并核验 CLI --list-engines 分层目录 |

- **共享收尾（shared_suffix）**：`pc2android_core -> pc2android_core`: 返回结构化诊断、分层元数据或已验收交付产物

#### 状态机 SM-ENGINE-CENSUS-GATE：引擎单层零未裁定与素材级交付门禁状态机（UNVERIFIED→CENSUS_OK→DERIVED→DELIVERED/BLOCKED）

- **状态集**：`UNVERIFIED`, `CENSUS_OK`, `DERIVED`, `DELIVERED`, `BLOCKED`
- **不变量**：
  - □ 凡纳管 CrySirror 引擎 open-ledger.tsv 缺席或 unadjudicated > 0 必入 BLOCKED
  - □ 任一目标引擎 derive_expected_resources 返回 unavailable 或 ~/Downloads APK SHA 漂移必入 BLOCKED

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-CENSUS` (`~ modify`) | `UNVERIFIED -> CENSUS_OK` | `执行 open_census.scan_engine` / open-ledger.tsv 存在且全部条目归入五类合法终态、无 tier_exempt / 写出 open-census unadjudicated=0;single-layer 凭据 | 保留扫描错误与未裁定行报告，不放行交付产物 | 只读扫描无驻留状态 | 补齐账本裁定与证据锚后重扫 | `02-qlie-krkr-census-and-gate#02.1`, `03-crysirror-t3-l10n-unification#03.2` |
| `T-DERIVE` (`+ add`) | `CENSUS_OK -> DERIVED` | `执行 expected_assets 与 derive_expected_resources` / 返回真实引擎解析的期望素材与分类资源清单（非 unavailable） / 生成待比对的期望素材集与 image/audio/video/font 清单 | 不写出假绿 manifest | 无驻留状态 | 修复解析器或补齐游戏资源后重试 | `01-m2-carryover-and-render-derivation#01.2`, `02-qlie-krkr-census-and-gate#02.2`, `04-rgss-unified-gate#04.3`, `05-godot-l10n-and-gate#05.3`, `06-webview-preflight-and-e2e-closure#06.2` |
| `T-DELIVER` (`~ modify`) | `DERIVED -> DELIVERED` | `官方 harness 跑完并校验双 TSV + Downloads SHA` / 帧证据全过 ∧ 资源清单不能多不能少 ∧ artifact_sha == Downloads APK SHA / 签发可交付状态并归档证据 | 不合格旧包移入 unqualified-staging，不留在 ~/Downloads | 无 | 修复缺陷重建后全量重跑验收 | `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.3`, `06-webview-preflight-and-e2e-closure#06.3` |
| `T-GATE-BLOCK` (`+ add`) | `UNVERIFIED -> BLOCKED` | `任一清册/推导/帧/资源/SHA 校验失败` / unadjudicated > 0 ∨ unavailable ∨ SHA 漂移 / 阻断交付并输出具名失败原因 | 不污染交付目录 | 无 | 逐项修复阻断原因后重跑 | `01-m2-carryover-and-render-derivation#01.3`, `02-qlie-krkr-census-and-gate#02.1` |

#### 状态机 SM-T3-OVERRIDE-MOUNT：T3 覆盖包生命周期状态机（RAW_GAME→EXTRACTED→OVERRIDE_BUILT→MOUNTED/FAILED）

- **状态集**：`RAW_GAME`, `EXTRACTED`, `OVERRIDE_BUILT`, `MOUNTED`, `FAILED`
- **不变量**：
  - □ 原始游戏目录全程只读，hash_tree 前后完全一致
  - □ Malie *-loc.pack 与 Siglus Scene-loc.pck 仅写入暂存根并优先于原档挂载

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-T3-EXTRACT` (`+ add`) | `RAW_GAME -> EXTRACTED` | `调用 extract_units` / 归档可读且输出非空标准 (key, text) 列表 / 生成带指纹的 LocalizationTable 供 hymt3 或对照表合并 | 不写任何覆盖产物，原档零改写 | 释放临时解压缓冲 | 修复脚本解析或传入正确 key.toml 后重试 | `03-crysirror-t3-l10n-unification#03.1` |
| `T-T3-BUILD-PACK` (`~ modify`) | `EXTRACTED -> OVERRIDE_BUILT` | `生成覆盖包并暂存` / 译文表通过格式/占位符护栏且原档 hash_tree 未变 / 写出 SEENnnnn.TXT / <game>-loc.pack / Scene-loc.pck 至暂存根 | 失败时不保留残缺覆盖包 | 无 | 修复译文表冲突后幂等重建覆盖包 | `03-crysirror-t3-l10n-unification#03.3` |
| `T-T3-MOUNT` (`+ add`) | `OVERRIDE_BUILT -> MOUNTED` | `CrySirror 启动器与运行时挂载覆盖包` / 覆盖包格式合法且位于原档之上优先级 / 运行期读出覆盖文本而非原始脚本 | 只读挂载不修改暂存与原档 | 加载失败具名返回 Error，不静默吞错 | 校验覆盖包格式后重新启动 | `03-crysirror-t3-l10n-unification#03.2` |
| `T-T3-MOUNT-FAIL` (`+ add`) | `OVERRIDE_BUILT -> FAILED` | `覆盖包魔数损坏、路径越出游戏根或缺失必要基座归档` / 覆盖包校验失败 ∨ canonicalize 越界 ∨ 缺失原始 Scene.pck/data1.dat / 阻断挂载并返回具名错误，严禁静默回退假绿或改写原始档案 | 原始游戏目录零改写，损坏覆盖包隔离不污染交付物 | 清空覆盖挂载句柄，不留半挂载会话态 | 修复译文表或重建合法覆盖包后幂等重试 | `03-crysirror-t3-l10n-unification#03.2`, `03-crysirror-t3-l10n-unification#03.3` |

#### 状态机 SM-GODOT-MULTI-VERSION：Godot 3/4 与 C# 多版本构建状态机（DETECTED→COMPAT_LOCALIZED→TOOLCHAIN_CHECKED→EXPORTED/MISSING_TOOLCHAIN）

- **状态集**：`DETECTED`, `COMPAT_LOCALIZED`, `TOOLCHAIN_CHECKED`, `EXPORTED`, `MISSING_TOOLCHAIN`
- **不变量**：
  - □ 不得把 Godot 3/C# 静默当成 Godot 4 非 Mono 导出，也不得在缺少本机编辑器/SDK 时假绿
  - □ 兼容补丁与本地化只改写暂存工程，不改动原始 PCK 或源码目录

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-GODOT-COMPAT` (`+ add`) | `DETECTED -> COMPAT_LOCALIZED` | `按 (major_version, is_csharp) 写兼容补丁、触屏模板与本地化` / 探测到合法 Godot 3/4 PCK 或 project.godot/.csproj / 生成版本匹配的配置、pc2a_touch_overlay.gd 与 pc2a_l10n.po | 暂存工程隔离于 out/.android-port-work，源目录零改动 | 无 | 修复项目元数据或翻译表后重建暂存工程 | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.2` |
| `T-GODOT-TOOLCHAIN` (`+ add`) | `COMPAT_LOCALIZED -> TOOLCHAIN_CHECKED` | `校验对应版本的编辑器、导出模板与 .NET/Mono SDK` / 目标版本的 editor + export_templates (+ dotnet/mono 若 C#) 齐全 / 进入无头导入与 Android Release 导出 | 不生成残缺 APK | 无 | 安装缺失工具链后可从暂存工程重试导出 | `05-godot-l10n-and-gate#05.1` |
| `T-GODOT-EXPORT` (`+ add`) | `TOOLCHAIN_CHECKED -> EXPORTED` | `执行版本匹配的 Godot 无头导入与 Android Release 导出` / TOOLCHAIN_CHECKED 全部前置校验通过且导出预设与签名有效 / 调用 Godot 4 (--headless) 或 Godot 3 (--no-window) --export-release 产出 APK 并生成统一 TSV 交付证据 | 导出失败时不覆盖既有合格交付 APK，保留诊断日志于 out/.android-port-work | 清理全部无头 Godot 导出子进程 | 修复导出预设/签名或依赖后从暂存工程幂等重跑 | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.3` |
| `T-GODOT-MISSING-TC` (`+ add`) | `COMPAT_LOCALIZED -> MISSING_TOOLCHAIN` | `缺少 Godot 3 编辑器或 .NET/Mono SDK` / 本机未安装对应版本工具链 / 具名报错列出缺失组件与安装要求，绝不假绿 | 保留已就绪的本地化/兼容暂存与诊断报告 | 无 | 补齐所需编辑器/SDK 后直接复跑 | `05-godot-l10n-and-gate#05.1`, `05-godot-l10n-and-gate#05.3` |

#### 状态机 SM-WEBVIEW-ADDON-PREFLIGHT：WebView 原生插件扫描与预检路由状态机（SCANNED→ADDON_BLOCKED/PREFLIGHT_GENERIC/PREFLIGHT_RPGM）

- **状态集**：`SCANNED`, `ADDON_BLOCKED`, `PREFLIGHT_GENERIC`, `PREFLIGHT_RPGM`
- **不变量**：
  - □ 只要存在未兼容原生 .node/FFI/native addon 即刻进入 ADDON_BLOCKED，禁止静默打包
  - □ nwjs 绝不得进入 PREFLIGHT_RPGM

| 转移 | 状态迁移 | 事件 / 守卫 / 动作 | 异常后置 disk | 异常后置 memory | 异常后置 retry | 承载叶 |
|---|---|---|---|---|---|---|
| `T-WV-BLOCK` (`+ add`) | `SCANNED -> ADDON_BLOCKED` | `scan_webview_native_addons 检出原生插件` / findings 非空（.node / bindings / ffi-napi / greenworks / steamworks / 非系统 .so/.dylib） / 写入 studio_inspect.problems 并在 dry-run/打包前具名阻断 | 不进入 Gradle 打包，不产出必然崩溃的 APK | 无 | 移除或替换桌面原生插件依赖后重检 | `06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2` |
| `T-WV-GENERIC` (`~ modify`) | `SCANNED -> PREFLIGHT_GENERIC` | `无原生插件且 engine ∈ {nwjs, electron}` / select_webview_preflight_mode(engine) == 'generic' / 执行 run_generic_preflight 校验启动、DOM 与 localStorage | 保留 report.json 与启动截图供排查 | 关闭 Chromium 临时会话 | 修复入口/资源后重跑 preflight | `06-webview-preflight-and-e2e-closure#06.1`, `06-webview-preflight-and-e2e-closure#06.2` |
| `T-WV-RPGM` (`keep`) | `SCANNED -> PREFLIGHT_RPGM` | `无原生插件且 engine ∈ {rmmv, rmmz}` / select_webview_preflight_mode(engine) == 'rpgm' / 执行 run_rpgm_preflight 校验标题/地图/存档往返与资源门禁 | 保留 404/异常报告与截图 | 关闭 Chromium 临时会话 | 补齐缺失资产后重跑 | `06-webview-preflight-and-e2e-closure#06.2` |

## D2 域表

| 域 | 职责 | 依赖 | 被依赖方 | 接口面 | 禁止 |
|---|---|---|---|---|---|
| 01-m2-carryover-and-render-derivation | 清零 CrySirror 上游 crysirror-scene 既有 source_crop 单测失败、修复 Artemis 动态分卷指纹与 krkr 显式适配器优先级；在 render_evidence 为结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）实现真实引擎期望素材与全资源清单推导；补齐五台帧/资源门禁绑定与 ~/Downloads SHA 清白门禁，完成五台真机重跑闭环、同步合格 APK（含 SRPG 合并渲染版）并纠偏回归文档。 | 无 | 02-qlie-krkr-census-and-gate、03-crysirror-t3-l10n-unification | render_evidence.expected_assets / derive_expected_resources (五台); localization_adapters._artemis_fingerprint; test_zero_open_gate Downloads SHA 绑定; docs/rendering-evidence-regression.md | 禁止改动翻译模型或加入源语言硬编码规则；禁止复用旧 SHA 截图或留存漂移 APK 在 ~/Downloads；禁止对五台以 unavailable 放行 |
| 02-qlie-krkr-census-and-gate | 双仓联动补齐 QLIE 与 KiriKiri 的单层零未裁定 open-ledger.tsv 并纳入 open_census 与 CRYSIRROR_CENSUS_ENGINES；收敛 pc2android 中已全量合入 CrySirror fork 的 15 处寄生源码补丁为只读基线校验；补齐 QLIE/KiriKiri 资源与期望素材推导及 test_delivery_path 五平面步骤表，完成两套本机样本真机闭环。 | 01-m2-carryover-and-render-derivation#01.1 | 03-crysirror-t3-l10n-unification、04-rgss-unified-gate | crates/crysirror-{qlie,krkr}/open-ledger.tsv; open_census.scan_engine; pc2android.verify_crysirror_fork_baseline; render_evidence (qlie/krkr); test_delivery_path (qlie_steps/krkr_steps) | 禁止引入分层豁免配置；禁止以 Open/partial/deferred 冒充终态裁定；禁止在未验证 CrySirror fork 原生基线绿灯前静默删除寄生补丁或破坏 krkr 原档零改写与 QLIE 运行时行为测试 |
| 03-crysirror-t3-l10n-unification | 为 RealLive/Malie/Siglus 补齐标准 extract_units 并接入 localization_adapters（can_extract=True）与 Studio 暴露；在 CrySirror 实现 Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载（原档零改写）及三台 open-ledger.tsv 零未裁定清册；解除 pc2android runtime mount pending 占位并补齐三台资源推导与零 mock 合成夹具全链闭环。 | 01-m2-carryover-and-render-derivation#01.1、02-qlie-krkr-census-and-gate#02.1 | 04-rgss-unified-gate、05-godot-l10n-and-gate | {reallive,malie,siglus}_localization.extract_units; localization_adapters; studio_options; crysirror Malie/Siglus 覆盖挂载; open-ledger.tsv | 禁止改写原始游戏档案字节（hash_tree 必零变化）；禁止在渲染后置层粗暴篡改 GlyphRun 替代原生覆盖包；禁止引入翻译词表/规则干涉 |
| 04-rgss-unified-gate | 全扩 RGSS 管线至 RGSS1（.rgssad/.rxdata/散装 Data/）、RGSS2（.rgss2a/.rvdata/散装 Data/）与 RGSS3（.rgss3a/.rvdata2/散装 Data/），补齐 RGSSAD v1 写回器、Ruby 1.8/1.9 Marshal 兼容、pipeline_state 断点续跑与 Studio cheat/翻译暴露；接入 render_evidence 资源/帧推导与统一 TSV 交付门禁并完成 RGSS3 本机样本/RGSS1-2 合成夹具闭环。 | 02-qlie-krkr-census-and-gate#02.2、03-crysirror-t3-l10n-unification#03.1 | 05-godot-l10n-and-gate | rgss3_archive.build_v1; rgss3_localization (RGSS1/2/3); pc2android.run_rgss3_pipeline (rgss1/2/3 + .pc2android-state.json resume); studio_options (RGSS cheat); tools/rgss3_runtime_evidence.py (统一 TSV) | 禁止破坏已有 RGSS3 归档/本地化/打包兼容行为；禁止对 RGSS1/2 丢失原档零改写原则；禁止继续以独立 JSON 绕过统一 TSV 门禁 |
| 05-godot-l10n-and-gate | 将 Godot 后端扩展支持 Godot 4、Godot 3（GLES2/GLES3、PoolStringArray、.import/、--no-window）与 Godot 3/4 C#（.csproj/Mono/.NET 工具链前置具名检查）及源码工程目录；落地通用 Android 触屏输入 Autoload 模板取代仅修补 2 个脚本名；新建 godot_localization 实现 .po/.csv/.tscn/.tres/.gd/.cs 文本抽取回写、TranslationServer 注册与中文字体回退并接入 hymt3/Studio；接入 render_evidence 与统一 TSV 交付门禁，完成本机 Godot 4.7.2 实导出 + Godot 3/C# 零 mock 合成夹具闭环。 | 03-crysirror-t3-l10n-unification#03.1、04-rgss-unified-gate#04.1 | 06-webview-preflight-and-e2e-closure | godot_backend (v3/v4/C# + touch overlay); godot_localization (extract_units/apply_table); localization_adapters('godot'); studio_options; render_evidence('godot') | 禁止在缺少 Godot 3 编辑器或 .NET/Mono SDK 时假绿跳过；禁止改写原始 PCK 或源码目录；禁止把 Godot 3 与 Godot 4 配置语法混写 |
| 06-webview-preflight-and-e2e-closure | 修复 NW.js preflight 误落 run_rpgm_preflight 与 stage_electron 单作硬编码；落地原生 Node/二进制插件阻断诊断（webview_preflight）；建立权威引擎支持分层目录（engine_tiers，Tier 1/2/3 与 L0 显式边界）并通过 --list-engines 与 studio_inspect 对外暴露；将 RMMV/RMMZ/Electron 接入统一交付门禁，完成本机 RMMZ/Electron 及全家族真机样本总验闭环、首日症状锚全绿与文档/契约冻结。 | 05-godot-l10n-and-gate#05.1 | 无 | webview_preflight (scan_webview_native_addons/select_webview_preflight_mode/discover_electron_entry); engine_tiers (--list-engines/studio_inspect.support_tier); RMMV/RMMZ/Electron 统一门禁; README/SKILL/CHANGELOG/docs | 禁止静默放行含原生 .node/FFI 插件的 WebView 项目；禁止让 nwjs 进入 run_rpgm_preflight；禁止把 L1 透传引擎标为 Tier 1；禁止修改或删弱首日症状锚测试 |

## D3 波次表

| 波次 | 工作项 | 并发与合单依据 | 解锁前置 |
|---|---|---|---|
| W1 | 01-m2-carryover-and-render-derivation#01.1 ∥ 01-m2-carryover-and-render-derivation#01.2 | 拓扑波次自动推导与触碰集合单 | S5 主动审阅 --ack 签字与首日红在档 |
| W2 | 01-m2-carryover-and-render-derivation#01.3 ∥ 02-qlie-krkr-census-and-gate#02.1 | 拓扑波次自动推导与触碰集合单 | W1 前置叶完成落账 |
| W3 | 02-qlie-krkr-census-and-gate#02.2 ∥ 03-crysirror-t3-l10n-unification#03.1 | 拓扑波次自动推导与触碰集合单 | W2 前置叶完成落账 |
| W4 | 02-qlie-krkr-census-and-gate#02.3 ∥ 03-crysirror-t3-l10n-unification#03.2 ∥ 04-rgss-unified-gate#04.1 | 拓扑波次自动推导与触碰集合单 | W3 前置叶完成落账 |
| W5 | 03-crysirror-t3-l10n-unification#03.3 ∥ 05-godot-l10n-and-gate#05.1 | 拓扑波次自动推导与触碰集合单 | W4 前置叶完成落账 |
| W6 | 04-rgss-unified-gate#04.2 ∥ 06-webview-preflight-and-e2e-closure#06.1 | 拓扑波次自动推导与触碰集合单 | W5 前置叶完成落账 |
| W7 | 04-rgss-unified-gate#04.3 ∥ 05-godot-l10n-and-gate#05.2 | 拓扑波次自动推导与触碰集合单 | W6 前置叶完成落账 |
| W8 | 05-godot-l10n-and-gate#05.3 | 拓扑波次自动推导与触碰集合单 | W7 前置叶完成落账 |
| W9 | 06-webview-preflight-and-e2e-closure#06.2 | 拓扑波次自动推导与触碰集合单 | W8 前置叶完成落账 |
| W10 | 06-webview-preflight-and-e2e-closure#06.3 | 拓扑波次自动推导与触碰集合单 | W9 前置叶完成落账 |

## D4 合并规则

### 叶级精确写面

- `01-m2-carryover-and-render-derivation#01.1`：`crates/crysirror-scene/src/layer.rs`, `crates/crysirror-scene/tests/source_crop.rs`, `skills/pc2android/scripts/localization_adapters.py`, `tests/test_localization_adapters.py`
- `01-m2-carryover-and-render-derivation#01.2`：`skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`
- `01-m2-carryover-and-render-derivation#01.3`：`tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `docs/rendering-evidence-regression.md`
- `02-qlie-krkr-census-and-gate#02.1`：`crates/crysirror-qlie/open-ledger.tsv`, `crates/crysirror-krkr/open-ledger.tsv`, `skills/pc2android/scripts/open_census.py`, `tests/test_open_census_qlie_krkr.py`
- `02-qlie-krkr-census-and-gate#02.2`：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/render_evidence.py`, `tests/test_render_evidence_gate.py`, `tests/test_crysirror_qlie_patch.py`, `tests/test_crysirror_qlie_button_patch.py`, `tests/test_crysirror_qlie_collision_patch.py`, `tests/test_crysirror_qlie_external_patch.py`, `tests/test_crysirror_qlie_input_thread_patch.py`, `tests/test_crysirror_qlie_position_patch.py`, `tests/test_crysirror_qlie_sound_fallback_patch.py`, `tests/test_crysirror_qlie_system_cleanup_patch.py`, `tests/test_crysirror_audio_patch.py`, `tests/test_crysirror_snapshot_patch.py`, `tests/test_pc2android_qlie_patch_backport.py`
- `02-qlie-krkr-census-and-gate#02.3`：`tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `docs/rendering-evidence-regression.md`
- `03-crysirror-t3-l10n-unification#03.1`：`skills/pc2android/scripts/reallive_localization.py`, `skills/pc2android/scripts/malie_localization.py`, `skills/pc2android/scripts/siglus_localization.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_t3_l10n_unification.py`
- `03-crysirror-t3-l10n-unification#03.2`：`crates/crysirror-launch/src/detect/malie.rs`, `crates/crysirror-launch/src/detect.rs`, `crates/crysirror-siglus-integrated/src/adapter.rs`, `crates/crysirror-siglus-integrated/src/native_vm/resource.rs`, `crates/crysirror-reallive/open-ledger.tsv`, `crates/crysirror-malie/open-ledger.tsv`, `crates/crysirror-siglus-integrated/open-ledger.tsv`, `skills/pc2android/scripts/open_census.py`, `tests/test_open_census_t3.py`
- `03-crysirror-t3-l10n-unification#03.3`：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/render_evidence.py`, `tests/test_t3_l10n_unification.py`
- `04-rgss-unified-gate#04.1`：`skills/pc2android/scripts/rgss3_archive.py`, `skills/pc2android/scripts/rgss3_localization.py`, `tests/test_rgss3_pack.py`, `tests/test_rgss3_localization.py`
- `04-rgss-unified-gate#04.2`：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_rgss3_engine.py`, `tests/test_studio_options_catalog.py`
- `04-rgss-unified-gate#04.3`：`skills/pc2android/scripts/render_evidence.py`, `tools/rgss3_runtime_evidence.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_rgss3_device.py`
- `05-godot-l10n-and-gate#05.1`：`skills/pc2android/scripts/godot_backend.py`, `skills/pc2android/templates/godot/export_presets.cfg`, `skills/pc2android/templates/godot/export_presets_v3.cfg`, `skills/pc2android/templates/godot/pc2a_touch_overlay.gd`, `tests/test_godot_backend.py`, `tests/test_godot_multi_version.py`
- `05-godot-l10n-and-gate#05.2`：`skills/pc2android/scripts/godot_localization.py`, `skills/pc2android/scripts/godot_backend.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_godot_l10n_and_gate.py`
- `05-godot-l10n-and-gate#05.3`：`skills/pc2android/scripts/render_evidence.py`, `skills/pc2android/scripts/godot_backend.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_godot_l10n_and_gate.py`
- `06-webview-preflight-and-e2e-closure#06.1`：`skills/pc2android/scripts/webview_preflight.py`, `skills/pc2android/scripts/engine_tiers.py`, `tests/test_webview_preflight.py`
- `06-webview-preflight-and-e2e-closure#06.2`：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/render_evidence.py`, `tests/test_delivery_path.py`, `tests/test_zero_open_gate.py`, `tests/test_webview_preflight.py`, `tests/test_engine_tiers.py`
- `06-webview-preflight-and-e2e-closure#06.3`：`docs/rendering-evidence-regression.md`, `docs/auto-translation.md`, `skills/pc2android/README.md`, `skills/pc2android/SKILL.md`, `skills/pc2android/CHANGELOG.md`, `tests/test_engine_maturity_unification.py`, `tests/test_localization_defaults.py`, `tests/test_localization_fixtures.py`

### 架构禁止依赖边

- 禁止依赖边 `render_evidence -> godot_backend`：禁止底层 render_evidence 反向导入顶层依赖 pc2android 的 godot_backend，避免 2-环/3-环循环导入；Godot PCK/工程推导在 render_evidence 内保持纯标准库自包含解析
- 禁止依赖边 `render_evidence -> delivery_gate`：生产素材推导工具严禁反向依赖门禁测试
- 禁止依赖边 `render_evidence -> delivery_harness`：素材推导工具独立于设备 harness，确保离线合成夹具可复跑
- 禁止依赖边 `open_census -> delivery_gate`：零未裁定清册扫描器严禁反向依赖测试套件
- 禁止依赖边 `webview_preflight -> pc2android_core`：预检与原生插件扫描模块保持独立无环，禁止循环导入 pc2android
- 禁止依赖边 `engine_tiers -> pc2android_core`：引擎支持分层目录为纯只读事实源，禁止反向依赖构建管线
- 禁止依赖边 `godot_localization -> pc2android_core`：Godot 本地化解析与写回模块不依赖主构建脚本，便于单测与适配器独立调用

## D5 三级验收

- 一级直译症状锚：`python3 -m unittest tests.test_engine_maturity_unification -v`（首日红日志 `acceptance/red/engine-maturity-day1.log`）
- 域级规格验收：各域 `specs/*/spec.md` 场景与 `acceptance/claims.tsv` 双向闭合
- 叶级三锚验收：每叶绑定正锚、负锚与非测试消费者锚并经 `leaf done` 落账

## 约束

- [C1] (MUST, witness=test) Artemis 动态分卷指纹、krkr 显式适配器优先级与 CrySirror crysirror-scene source_crop 单测全绿：当 对任意分卷数（1/2/5 卷）Artemis 游戏调用指纹计算、以 localization_engine='krkr' 查询适配器并运行 crysirror-scene source_crop 测试，则 _artemis_fingerprint 动态匹配全部 root.pfs* 分卷且无分卷具名报错；显式 krkr 适配器保持 can_extract=True；crysirror-scene source_crop 全绿
- [C2] (MUST, witness=test) 结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）真实引擎素材/资源清单推导与 Downloads SHA 一致性门禁：当 对结转五台调用 derive_expected_resources 与交付门禁检查，则 五台均返回非 unavailable 的真实推导清单，且交付门禁强制要求五台帧/资源 TSV 与 ~/Downloads APK SHA 绑定无漂移
- [C3] (MUST, witness=test) QLIE 与 KiriKiri 单层零未裁定清册（open-ledger.tsv）完备且零未裁定：当 运行 open_census.scan_engine 扫描 CrySirror 仓的 qlie 与 krkr，则 两者均存在合法五类终态 open-ledger.tsv 且 unadjudicated == 0，非法类别或缺失证据均被阻断
- [C4] (MUST, witness=test) QLIE 与 KiriKiri 接入引擎逻辑资源推导、五平面步骤表与统一交付门禁：当 对 qlie 与 krkr 调用 derive_expected_resources 并在 test_delivery_path / test_zero_open_gate 校验交付绑定，则 两者返回真实资源清单、DELIVERY 含 qlie/krkr 步骤表（gap=0）且门禁强制绑定帧与资源 TSV
- [C5] (MUST, witness=test) RealLive/Malie/Siglus 全支持标准 extract_units、hymt3 适配器与 Studio 翻译选项暴露：当 查询 adapter_for 与 studio_options.build_options 针对 reallive/malie/siglus（及显式 krkr），则 全部返回 can_extract=True 适配器、可执行 extract_units 且 Studio 暴露 localization/target_lang；原档 hash_tree 零改写
- [C6] (MUST, witness=test) Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载生效且三台 open-ledger.tsv 零未裁定：当 对 RealLive/Malie/Siglus 执行 open_census.scan_engine 并验证 Malie/Siglus 运行时覆盖包挂载与暂存，则 三台 open-ledger.tsv 均零未裁定；CrySirror 优先读出覆盖包文本且 pc2android 暂存不再挂起 runtime mount pending
- [C7] (MUST, witness=test) RGSS1/2/3 全扩归档读写（含 RGSSAD v1）与 .rxdata/.rvdata/.rvdata2/散装 Data/ 文本抽取回写与作弊：当 对 RGSS1(.rgssad/.rxdata)、RGSS2(.rgss2a/.rvdata)、RGSS3(.rgss3a/.rvdata2) 与散装 Data/ 执行归档打包与抽取回写，则 RGSSAD v1/v3 均往返保真、三代 Marshal（含 RPG::System.@words/@terms 与裸串）正确抽取回写并保持原档只读
- [C8] (MUST, witness=test) RGSS1/2/3 断点续跑、Studio cheat/翻译暴露与统一 TSV 帧/资源交付门禁：当 对 RGSS1/2/3 执行 studio_inspect、断点续跑校验与统一 TSV 证据门禁校验，则 Studio 对 rgss1/2/3 均暴露 cheat 与 localization，构建支持 pipeline_state 续跑，且统一产出/校验 TSV 帧与资源证据
- [C9] (MUST, witness=test) Godot 4 与 Godot 3/C# 多版本探测、通用触屏输入注入与前置工具链具名检查：当 对 Godot 4、Godot 3、Godot 3/4 C#（含源码目录与 PCK）执行探测、兼容补丁与工具链校验，则 准确识别 major_version/config_version/is_csharp，按版本写入兼容配置与通用触屏 Autoload；缺 Godot 3 或 .NET/Mono SDK 时具名报错而不假绿
- [C10] (MUST, witness=test) Godot 本地化抽取/回写/中文字体回退接入 hymt3 与 Studio，并接入统一交付门禁：当 对 Godot 3/4 与 C# 夹具执行本地化抽取、回写、资源清单推导与交付门禁校验，则 adapter_for('godot') 返回 can_extract=True，正确生成 .po/TranslationServer 注册且原档零改写，derive_expected_resources('godot', ...) 非 unavailable 且过统一 TSV 门禁
- [C11] (MUST-NOT, witness=test) 禁止 NW.js 误落 run_rpgm_preflight，禁止静默放行含原生 Node/二进制插件的 NW.js/Electron 包：当 对 NW.js 与 Electron（含标准单 app.asar 及含 .node/FFI 依赖夹具）执行预检与原生插件扫描，则 nwjs 强制走 generic preflight；含 .node/node-gyp/ffi-napi/greenworks/steamworks 或非系统 .so/.dylib 时在 studio_inspect/dry-run/构建前具名阻断
- [C12] (MUST, witness=test) CLI/Studio 显式公开权威引擎支持分层（Tier 1/2/3 与 L0 边界）、pc2android 原生插件阻断集成与 WebView 统一交付门禁：当 调用 --list-engines、studio_inspect/preflight 原生插件阻断集成与 RMMV/RMMZ/Electron 统一交付门禁测试，则 显式返回 Tier 1/2/3 与 L0 边界且不把透传引擎混入生产级；pc2android 预检/探测实阻断原生插件；RMMV/RMMZ/Electron 过统一资源与门禁校验
- [C13] (MUST, witness=test) 结转五台帧/资源双 TSV 绑定门禁与 ~/Downloads 产物 APK SHA-256 零漂移校验：当 对结转五台及全部 ~/Downloads 交付 CrySirror APK 执行帧/资源证据绑定与 SHA-256 一致性门禁校验，则 五台均绑定通过的 delivery-frames/delivery-resources TSV，~/Downloads 中全部合格 APK 与最新证据 SHA 一致，旧 M2 漂移 SHA 被显式拒收
- [C14] (MUST, witness=test) QLIE/KiriKiri 资源推导落地且 pc2android 15 处寄生源码补丁收敛为只读 CrySirror fork 基线校验：当 运行 CrySirror crysirror-qlie 原生单测、verify_crysirror_fork_baseline 基线检验及 qlie/krkr 期望素材与资源清单推导测试，则 crysirror-qlie 原生测试全绿、verify_crysirror_fork_baseline 放行已合入 fork 并拒收陈旧未合入树、qlie/krkr 推导非 unavailable 且缺归档具名报错
