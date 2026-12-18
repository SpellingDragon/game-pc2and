# pc2android 脚本说明与质量契约

本目录的 `scripts/` 是 pc2android Skill 的实现；`SKILL.md` 面向使用者，
本文件面向维护者与 agent，记录脚本必须遵守的质量与验收原则。契约本体在
仓库 `openspec/specs/`，冲突时以当前 spec 为准，并在同一变更内修正本文件。

## 数据与本地化

- 原始数据零改写。本地化只写覆盖产物（XP3 覆盖包、dataN.pack 覆盖、
  WS2/ARC 重写副本）；生成前后对游戏根做 hash_tree 比对，任何原始档案
  字节变化即失败（krkr/reallive/siglus 的「原始档案零改写」C9/C13/C17）。
- 资源预处理归属 pc2and 构建期（owner 2026-12-09）。同一阶段承担两件事：
  ①格式适配——pc2and 维护「CrySirror 支持格式白名单」（图片/音频/文本/字体
  的可消费格式集，随引擎能力更新）；白名单之外、且有成熟开源工具可转的格式
  一律在打包时转码为白名单内格式；转换只用成熟开源工具，不自研编解码器；
  引擎侧不为单一游戏的资源格式新增解码器。②资源压缩——超限大资源压成
  zstd 资产包（`game.pak`），由宿主首次启动解包（05.11 方案，zip32 4GB
  上限的既有对策）。两件事共同的不变量：转换/打包清单随构建记录、可复跑；
  原始数据零改写（产物只进 APK/输出目录）；等价表达，不以转换掩盖操作性
  资源的语义缺陷；白名单内没有可映射目标的类别（如引擎尚不播放的影片）按
  「引擎行为基准」降级；格式/体积门槛以构建闸门落地。
- 覆盖保真。未命中文本条目整条字节原样；译文按原编码族写出（UTF-16LE/
  UTF-8 保持同族与 BOM 态，cp932 仅整文件全命中时晋升 UTF-8 BOM）；
  覆盖产物必须通过交叉读探针，解析失败或字节翻转即红（C6/C7/C8）。
- 五引擎运行时覆盖（09-localization）。Aoi/Pasture/SRPG Studio/Artemis/
  Bishop 的文本由只读抽取器进标准表（`--export-table` 导出到游戏目录外，
  目录内目标按名拒绝）；构建把译文写成暂存游戏根下的 `pc2android-l10n.tsv`
  （标准表同列 + `build` 抽取指纹），原始档案零改写；运行时挂载是单独步骤
  （宿主 `Options.translation` 指向该文件），未命中保留原文并按
  `Status.translation{matched,missed,missing_glyphs}` 计数。`--localization-engine`
  取值 `aoi|pasture|srpgstudio|artemis|bishop`，`--studio-inspect` 的
  `localization_engine` 字段与 `studio_options.translation_capable` 同源。
- 五引擎翻译面口径（D5）。标题、菜单、场景内文本各抽一处；Aoi 与 Pasture 的
  标题菜单是位图（无文本面），记具名缺口并以「标题后首屏」替代观测，不伪造
  标题译文；非 gap 面的 key 均须 `matched`、`missed` 不含、`missing_glyphs` 空。
  `Status.translation.missed` 是会话总量、不逐 key 具名，只随证据回报、不作否决。
  缺口适用于任一面（faces JSON 里写 `gap`+`observation`+`substitute`；界面为
  位图、文案为适配器自有、或引擎态不可达即可记，reason 随面走），同一
  substitute 键可跨多个 gap 面复用（各面 `observation` 须不同），缺口面以
  substitute 的 key 占位参与断言并落一条具名缺口证据。跨位图面的交互由 faces
  JSON 的可选 `navigate` 承载（`keyevent`/`tap`/`sleep_ms`，启动后经
  `adb shell input` 执行，缺省无导航），三面断言以导航后的观测帧为准。
  交付 harness 的译文构建走同一条路径：设 `PC2A_L10N_FACES` 时克隆游戏树、按同一
  faces JSON 填表并加 `--localization-engine`+`--localization-source workbook`
  构建（原始树零改写）；未设时翻译面三处记具名缺口，不把「没挂表」当通过。
  挂表构建上三处是判定步：本面记录命中且 `missing_glyphs=0` 即通过，未命中或缺字
  判红，live-delta 只入证据。
- 设备可读翻译通道（09.2 宿主接线）。`MainActivity.startIfReady` 仅在暂存根
  存在 `pc2android-l10n.tsv` 时把其绝对路径作为 `translation` 传给
  `Native.start`（不存在则请求逐字不变）；status 轮询读
  `Status.translation`，计数变化时写一行 logcat：tag `P2ATranslation`，
  message `matched=<n> missed=<n> missing_glyphs=<n>`，未挂载表的会话不写行。
  运行时逐 key 首命中 `log::info!("translation: matched <key>")` 经同一 tag 进
  logcat（`crysirror-mobile` 在 `Native.initialize` 安装 android_logger，只放行
  `crysirror_runtime::translation`，总量受运行时 1024 key 预算约束）；harness 只读
  本次会话窗口（`adb logcat -d --pid=$(pidof <包名>) -s P2ATranslation`，取不到
  pid 退到本次启动时刻 `-T`），不拿缓冲里上一轮的行凑翻译面。
- 翻译尊重模型输出与流式落盘：本地翻译默认模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf`，
  严禁在术语自举或翻译管线中加入硬编码词表、称谓映射、停用词表、源语言专属语法/
  词形规则、语义/语气正则与后置强制改写；说话人标签与纯本地特异性候选（含纯数学
  重复退化过滤、单邻锁死/自延展截断片过滤及清洗阶段目标语主书写系统正交性护栏；
  标签与候选清洗请求附带按剧情行序截取的至多 3 条只读出现上下文，带上下文清洗分
  块上限 `CONTEXT_CLEAN_CHUNK=10`）均由模型产出译名并仅作提示词软引导，主批仅在批
  次含 `\n` 时按需注入换行约束；
  护栏仅保留控制标签/占位符/换行、`think_leak` 自评泄
  露、提示语泄露及基于目标语允许书写系统的非目标语脚本未译残留校验（`foreign_script`，
  由 `localization_table.has_foreign_script` 单点定义，全目标语生效，不预设特定源
  语言）；换行校验按引擎适配器语义区分（由 `localization_adapters.requires_exact_newlines`
  唯一声明：仅 `rpgm` 按行回写强制等量换行并启用 `[n]` 分隔符保护，`willplus`/`krkr`/
  `rgss3`/`qlie`/CrySirror 运行时覆盖表采用上限校验 `target <= source`，单行仍严
  禁多生换行），并对源文首尾换行外框做保护；单句重试仅带本句相关术语，批处理异
  常先折半重试再退单条；未通过校验的译文携带完整残留词段/具体失败原因作为显式
  负例进入异构重试链（词段级负例修正 → 按根因分流：持续非目标语脚本未译残留由
  同模型在源语言无关的原文语境下自译残留词段并经官方术语模板软引导重翻、提示语
  泄露或等行换行失败切洁净 Delimiters 逃逸、其余走二次累积负例 → 单条结构化终
  局重试，放松重试采样并在主轮结束后对有界剩余未解决条目携累积负例跳过多余批翻
  执行最多 `HYMT3_MAX_RECOVERY_PASSES`（2）轮尾轮回炉）；`prepare_hymt3_catalog`
  采用有界在途批次窗口流式执行，首批完成及每累计 `HYMT3_CACHE_FLUSH_ITEMS`（100）
  条即时经 `write_json_atomic` 原子落盘并打印进度（中断退出前自动保护性补刷未落盘
  批次），且 `unresolved` 条目不写入持久化缓存，真实模型路线加载既有缓存时自动复
  验并剔除未译/损坏条目重排，缓存键由 `glossary.CACHE_IDENTITY` 与
  `HYMT3_PIPELINE_VERSION` 双维隔离。

## 失败与日志

- 失败不静默。读档、覆盖、探针等失败路径不得以 `Ok(false)`、`let _ =`、
  仅 `eprintln` 吞掉；每条失败日志含 step/id/kind；未知场景、非游戏目录、
  缺表/缺基线必须具名报错并以非 0 退出（qlie-save-restore C33、
  qlie-acceptance-harness C1）。

## 验收与证据

- 验收证据行为化。每个修复须有「基线红 → 当前绿」成对证据；缺 baseline/
  fixture 显式 fail 或具名 skip 并计入缺口，不得假绿；L1 全绿重复 ≥10；
  后续不得减弱既有断言（qlie-acceptance-harness C3/C4、qlie-submission C34）。
- 交付按互动路径五平面验收。路径覆盖五个平面，游玩跨过一个场景即止（2026-12-10
  补齐渲染视觉面与模态浮层闭环门；2026-12-12 升级为五平面交付验收并启用零 M1 具名
  Open 硬门禁，六台 CrySirror 引擎 WillPlus/Aoi/Pasture/SRPG Studio/Artemis/Bishop
  统一执行同一门槛）：
  - 控制面：方向、确认、取消及其余映射键（以该引擎键位表为准）在实机各
    操作一次，画面随操作可见变化。操作经宿主虚拟键盘完成（见「输入面（宿主
    虚拟键盘）」）；`adb input keyevent` 只是第二通道，不作为真实用户可达性
    证据。
  - 菜单与模态浮层闭环面：打开游戏内菜单/模态浮层，优先覆盖存/读档与设置页：
    1. 写操作即时反馈与持久化：空槽存档后当帧立即刷新缩略图/时间戳/摘要
       （不得因重复派发误弹覆盖确认），读档或重启后可恢复一致状态；
    2. 嵌套确认弹窗与非穿透退回：对已占用槽触发覆盖/读档确认弹窗，完成
       弹窗开关后，点击浮层空白区域底层剧情不得前进（对照进出浮层前后对白），
       且点浮层返回/关闭键能洁净退回原剧情画面；
    3. 其余菜单项（快存/快读、回溯、自动、跳过、设置切页、回标题、选项、
       翻页）按该游戏实际菜单且在验收点位可达者覆盖。经实证原游戏不存在的
       能力记为 `absent`；凡引擎/适配器尚未实现导致的不可达一律视为缺陷
       （`gap`），**零 M1 具名 Open 硬门禁直接阻断交付，不得再以「具名缺口
       不阻断」放行**。
  - 渲染视觉面：在跨过至少一次背景/场景切换且包含「背景 + 立绘/表情或部件
    叠加 + 对白框」的实机截屏上人工目视审图（仅做非空帧判断或无审图脚本
    点击不计）：确认背景完整铺满画布无残留动画拖移/黑边裁切，立绘部件/表情
    与 UI 叠加无暗边/亮边接缝或错位，浮层退回后无残影与裁切残留。
  - 翻译面：标题、菜单文案与场景内文本各抽一处，中文渲染完整（无豆腐/缺字）
    且译文落位（不是原文残留或乱码；表外贴图或引擎自带未译文案显式记入说明）。Aoi/Pasture/Artemis 的标题位图缺口按具名说明处理（Artemis 的标题按钮即菜单，菜单面同在 click2 链上取替代记录）；替代观测点须在证据里写明「标题后首屏」，不得以位图替换或首句截图冒充标题翻译。
  - 音频面（实机非静音核验）：实机运行期间通过 `dumpsys media.audio_flinger`
    活跃音轨统计与本会话窗口 logcat 实证至少存在一条真实非静音音频轨（BGM/SE/
    语音）且零音频 `Open:` 错误，由 `pc2android.evaluate_audio_plane_evidence`
    判定；全静音或命中音频 Open/Pending 桩直接阻断交付。
  - 游玩深度：从标题进入后跨过一个场景（一次场景/地图切换或等价的剧情段
    切换）即视为游玩通过；更深的战斗、经济与多章节推进不在验收路径内。
  路径内全部可适用步骤均须通过（`pc2android.evaluate_delivery_steps_zero_open`
  仅放行 `passed` 与实证 `absent`，任何引擎侧 `gap`/`failed`/`blocked` 均判红；
  该门禁已升级为下述单层零未裁定规则）。
- 单层零未裁定交付门禁（M2 `m2-zero-unadjudicated-open` → M6 全量扩展至 11 台）。交付口径从「零 M1
  具名 Open + 长尾挂起」切为单一层的实质零 Open，覆盖全部 11 台 CrySirror 托管引擎
  （`aoi`/`pasture`/`srpgstudio`/`artemis`/`bishop`/`willplus`/`qlie`/`krkr`/
  `reallive`/`malie`/`siglus`，`siglus` 对应 `crates/crysirror-siglus-integrated`）：
  每台引擎在 `crates/<engine-crate>/open-ledger.tsv`（列
  `id/surface/native_status/category/evidence`）逐行登记长尾 Open/SATD/未达
  分母项，`category` 只接受五类终态之一——`implemented`（已实现）、
  `unsupported`（Unsupported）、`host-substitute`（宿主替代）、`unreachable`
  （静态不可达）、`preprocess-substitute`（资源预处理替代），每行须带非空证据；
  未知类别、空证据、以 `Open`/`partial`/`deferred` 等非终态词冒充裁定一律判未
  裁定并被拒（`Open` 绝非终态）。任何分层豁免配置都不存在合法形态：
  `open_census.scan_engine`/`unadjudicated` 只读扫描全部 11 台清册，拒绝未裁定行
  与任何豁免声明；`pc2android.stage_crysirror_game` 依次扫描 `CRYSIRROR_CENSUS_ENGINES`
  写出 `open-census` 步骤行（`unadjudicated=<n>;single-layer`），
  `evaluate_delivery_steps_zero_open` 对未裁定数 > 0、扫描错误或豁免声明一律阻断交付
  （即使该行 status 自称 `passed`）。资源类项可由 pc2android 打包期格式转换替代：账本标
  `preprocess-substitute` 的行须绑定 `resource_preprocess.preprocess_assets`
  （`AUDIO_CONVERSIONS`/`IMAGE_CONVERSIONS`）或
  `pc2android.transcode_aoi_iv50_movies` 中真实存在的转换凭据，缺转换凭据即
  拒收阻断，引擎侧不新增单游戏解码器。共享层不实现 Lua VM 全态快照序列化，
  `SATD-bishop-snapshot` 以 `unsupported` 归档且具名 `Error::Unsupported` 拒绝
  保留；共享文本布局在 `crysirror-text` 侧统一过滤非布局控制字符，场景层
  `Paint::GlyphRun` 的控制字符拒绝仍为硬边界。五类术语、反例与账本锚点以
  CrySirror `docs/native-api/open-adjudication.md` 为准。
- 全引擎统一 TSV 交付门禁（`t1-t3-engine-maturity-unification`）：
  - `render_evidence.DERIVED_RESOURCE_ENGINES` 统一纳管结转 5 台（`aoi`/`pasture`/
    `artemis`/`bishop`/`willplus`）、`srpgstudio`、主力 `qlie`/`krkr`、T3
    （`reallive`/`malie`/`siglus`）、`rgss1`/`rgss2`/`rgss3`、`godot` 与 WebView
    （`rmmv`/`rmmz`/`electron`/`nwjs`）；统一输出三份绑定最终 `artifact_sha` 的 TSV
    （`delivery-frames-<engine>.tsv`、`delivery-resources-<engine>.tsv`、`runtime-evidence.tsv`），
    经 `pc2android.evaluate_render_evidence_bound` 与 `pc2android.evaluate_resource_evidence_bound`
    联合校验。`inventory_source=unavailable`、帧/资源 SHA 漂移或 `allow_synthetic_frames=True`
    冒充真机交付一律阻断。
  - WebView 预检与原生插件阻断（`skills/pc2android/scripts/webview_preflight.py`）：
    `select_webview_preflight_mode` 强制 `nwjs`/`electron` 走 `generic` 预检、仅 `rmmv`/`rmmz`
    走 `rpgm` 预检；`scan_webview_native_addons` 只读扫描物理树、多/单 `*.asar` 头部索引与
    `package.json`/JS `require`，检出 `.node`、`ffi-napi`/`greenworks`/`steamworks` 等原生绑定或
    非运行壳框架动态库（`.dll`/`.so`/`.dylib`）时在 `studio_inspect`、`--dry-run`、构建前与
    `preflight_apk` 全链路抛 `WebViewNativeAddonError` 具名阻断且不产出 APK。
- 渲染素材证据（素材级渲染证据，堵住纸面通过）。「非空帧」不再算渲染通过：
  ① 期望素材由引擎逻辑推导：SRPG Studio 标题背景来自 scene table `titleback` →
  `runtime.rts` PoolSet A slot 11 record 0「风景」（retail 为 640x480 基线 JPEG；
  `scripts/render_evidence.py` 的 `srpgstudio_expected_assets` 解析 SRTS v10 并解码
  PNG/基线 JPEG 的 DC 缩略图，解析/解码失败显式报错，不静默给空）。其他引擎可经
  `PC2A_EXPECTED_ASSETS` 指向的 expected-assets JSON（`expectations_from_manifest`）
  扩展素材期望，无推导素材时记具名 `unavailable`（SRPG Studio 硬要求 title-background）。
  ② 实机帧素材匹配（`match_asset`/`evaluate_frame`）：按 `Viewport::fit` 居中画布区域
  把帧与素材下采样网格比较亮度相关、颜色直方图与 RGB 误差，`score >= 0.45` 且区域
  非近黑/非均匀才算 passed；暗像素（luma<24）占比 >=95% 且亮像素 <5% 判 `near-black`
  （r4_02_title 这类 98% 近黑 + 四行文字帧判红），纯色均匀帧、重复帧（同一步
  before/after sha 相同或变化像素为 0）与随机噪声同样不通过。标题步对 SRPG Studio
  必须匹配 `title-background` 且非近黑，其他引擎至少非近黑；步骤 after 帧近黑/均匀
  或缺可见变化即 failed（保留 `gap`/`absent` 语义，不误伤翻译/音频步）。
  ③ 帧证据落 `delivery-frames-<engine>.tsv`（列
  `engine step frame sha256 asset score verdict`，头部 `# engine=` 与
  `# artifact_sha=` 绑定最终 APK SHA-256）；必须包含 title（SRPG Studio 为
  `title-background`，其他引擎为 `visible`）与 play/visual 步 passed，任何
  near-black/failed、缺失/空文件、仅自报无帧 sha、帧文件缺失或 sha 不符一律 blocker。
  ④ 门禁校验：`evaluate_frame_evidence_bound`（生产辅助
  `pc2android.evaluate_render_evidence_bound`）要求 `delivery-frames-<engine>.tsv`
  与 runtime-evidence 行 `artifact_sha` 一致；`evaluate_downloads_clean` /
  `_is_qualified_downloads_apk` 同样要求 frame evidence 通过，未过素材级验收的 APK
  不得留在交付目录。任何手写 TSV 自报或缺少素材/帧证据的构建不得通过。
  ⑤ 资源清单完整性（图片、音视频、字体等，不能多不能少；可做格式/素材替换但不得异常）：
  - 期望资源按类别 `image/audio/video/font`（可选 `text`）由引擎逻辑推导
    （`render_evidence.derive_expected_resources`）。SRPG Studio 从 retail `runtime.rts`
    PoolSet A（16 slots 图片）与 C（15 slots UI 图片）全部记录、PoolSet B slot 1（157 SE）
    以及 `data.dts` 35 项组表解析：图片组 0/1/2/3/4/8/9/10/12/13/14/15..29（零售
    3534 条）、音频组 30 BGM（107）/31 SE（198）、字库组 32（3 条名称
    `MagicRing`/`萝莉体 第二版`/`LGBaseFont`）；数量由数据解析得出，不写死字面常量
    （零售实测 image=4024、audio=462、video=0、font=3）。`data.dts` 第 35 项表项实为
    尾随 name-indexed store run（255 脚本 + 19 PNG），按具名 boundary
    `data.dts:entry34-store-run` 排除在 offset 组清单之外，不静默丢弃也不混入计数。
    关键命名资源：`title-background` = `runtime.rts:A:11:0`「风景」（640x480 baseline
    JPEG）、`title-menu-cursor` = `runtime.rts:C:10:0`「手型光标」、`message-window` =
    `data.dts:15:0`「青ウインドウ改」；标题菜单 JS 音效键 `commandselect`/`operationblock`
    与 sound 表记录映射本轮未推导，在 `unassigned_roles.audio` 具名列 `unassigned`，
    不编造对应记录。其他引擎经 `PC2A_EXPECTED_ASSETS` manifest 的
    `resources: [{kind,name,format,substitutions}]` 扩展；推导不到清单的引擎返回
    `status/inventory=unavailable`（`no-derived-resources:<engine>`），harness 仍须写
    image/audio/font 基础观测行并通过可见性/非静音/缺字检查，不臆造资源名。
  - 判定“不能多不能少”：期望集合与观测集合精确比较，缺项 →
    `resource-missing:<kind>:<name>`，多余未登记 → `resource-unexpected:<kind>:<name>`，
    类别缺行/计数不符/verdict 非 passed → `resource-inventory-mismatch:<engine>:<kind>:...`。
    允许的替换仅限 expected 项 `allowed_substitutions` 声明的类型：`format`（如
    JPEG→PNG、MP3→Ogg 音频转码、iv50→Ogg/Theora 视频转码）与 `asset`（如字体回退到
    宿主 CJK 字族/素材替换，字库默认只允许 `asset`）；替换必须在清单 `substitution`
    列登记（`format:<from>-><to>` / `asset:<from>-><to>`），未登记、类型不允许或
    `from` 与期望格式不符 → `resource-substitution-unregistered:<kind>:<name>[:why]`；
    替换后异常校验（解码失败/黑帧或画面匹配失败/静音/音频 Open/字形
    `missing_glyphs>0`/视频不可解码）→ `resource-substitution-anomaly:<kind>:<name>:<why>`，
    非替换观测失败 → `resource-verdict-failed:<kind>:<name>:<why>`。
  - 证据文件 `<evidence>/delivery-resources-<engine>.tsv`（`write_resources_manifest`
    原子写、失败行保留作证据）：头部 `# engine=`、`# artifact_sha=<apk sha256>`、
    `# inventory_source=derived|manifest|unavailable`；列
    `engine state kind name expected observed substitution verdict detail`。
    `state=category` 每类一行（image/audio/video/font 必须存在；有可推导清单时
    expected/observed 为数量且与派生计数及资源行数一致，否则 expected=`-`、observed 为
    观测行数；substitution 为该类替换计数；verdict 全 passed）；`state=resource` 每条
    资源一行（name 唯一，expected/observed 为期望/观测格式或素材标识，substitution 为
    `none` 或已登记替换，detail 记 source/检查结果）。同一帧 harness 在 title 行匹配
    `title-background`、audio 行记 `audio_probe_records` 非静音/零 Open、font 行记
    `missing_glyphs=0`（无翻译表时按 gap 语义判 failed 不冒充通过）、video 无资源写空集
    行（有视频须校验转换产物可解码并登记 format 替换）。`verify_resource_manifest`、
    `evaluate_resource_evidence_bound`（生产入口 `pc2android.evaluate_resource_evidence_bound`）
    与 `evaluate_frame_evidence_bound`/`evaluate_engine_delivery_bound`/
    `_is_qualified_downloads_apk` 同源校验；`missing-resource-evidence`、
    `resource-sha-mismatch`、`resource-inventory-mismatch`、`resource-unexpected`、
    `resource-missing`、`resource-substitution-unregistered`、
    `resource-substitution-anomaly` 均为交付 blocker。
- 标题与首句截图、纯烟雾点击均不构成验收；验收证据必须绑定最终交付 APK 的
  SHA-256（source/artifact/installed 三层一致）与日期；任何导致 APK SHA-256
  变化的重建（引擎同步、补丁、翻译表或配置调整）均使旧包验收失效，交付前必须
  对最终产物重跑完整五平面验收，不得复用旧包部分结果；未达标包不得进入交付目录
  （2026-12 交付教训）。
- rgss3 验收门（2026-12，rgss3-onboarding C5/V9）：作弊（`--cheat` 价格取负 /
  经验高位加 1，rvdata2 数值可验，rgss3 属适用引擎、⊘ 静默跳过）与翻译管线
  （`--export-table` → 译文 → `--localization-source workbook|hymt3` 重打包
  `Game.rgss3a`；workbook 回写前过目标语脚本语言门——目标带非目标语脚本未译残留
  即拒绝并记修复，与 hymt3 的 `foreign_script` 口径一致；fontSub 须指向覆盖译文的
  字族，设备中文对话且字形完整）均为硬门，与 V1–V8 同等计入。
- 确定性。求值不依赖随机顺序；RNG 状态入档、随机环分离；旧档兼容保留
  （qlie-determinism C21–C23）。

## 输入面（宿主虚拟键盘）

触摸屏手机没有硬件键盘，宿主若只收 `onKeyDown/onKeyUp`，真实用户就永远产生不了
ENTER/DPAD/ESC；2026-12-10 实测缺口是交付 harness 一直用 `adb input keyevent`
注入，掩盖了「键类操作对真实用户不可达」。真实用户的按键可达性以宿主虚拟键盘
（on-screen pad）为准，硬件键保留为第二通道：验收的控制面操作在虚拟键盘上完成，
`input keyevent` 只作辅助复跑。

- 实现：`MainActivity.buildPad` 在全屏视图上叠一层纯 framework 控件（无三方库），
  启动时读取 `assets/input-profile.json`（由 `crysirror_pad.analyze_input_profile`
  结合引擎输入语义与脚本/配置静态扫描生成，并支持 `--input-mode auto|touch|rich|full|none`
  覆写）：
  - `touch`（纯触屏/指针优先 VN，如 QLIE/WillPlus/Aoi/Pasture/Artemis/标准 KiriKiri 等）：
    默认隐藏键盘面板（零按键遮挡画面），仅保留右上角半透明 `KEY` 手柄（alpha 0.25）；
    长按 `KEY` 可按需展开该引擎对应的精简快捷键，再次长按收起。
  - `rich`（键控/战棋/3D 引擎如 SRPG Studio/Bishop/CM3D2，或脚本检出多向自定义键绑定）：
    默认可见（alpha 0.35），但只显示该游戏/引擎实际需要的精简键集（如 SRPG Studio 为
    6 键、Bishop 为 4 键），不再铺满 12 键。
  - `none`（`--input-mode none`）：完全不挂载键盘层与 `KEY` 手柄；`full`（`--input-mode full`）
    或缺失 `input-profile.json` 时保持全量 12 键默认可见（alpha 0.35）。
  隐藏前先释放键盘自己按住的键位（GONE 的视图收不到 ACTION_UP），不丢硬件键与触摸；
  启动时向 logcat 打印 `P2AInput` 审计行记录实际生效的模式与键集。
- 输入路径复用：按下/抬起走与 `onKeyDown/onKeyUp` 同一个 `setKey`（`keyMask` 的
  位或入/清出 `down` 掩码后发 `{"op":"input","x","y","down"}`）；一次点按 =
  一个按下帧 + 一个抬起帧，引擎收到的帧与硬件键逐位一致；多指按不同键与按住
  多个硬件键等价。
- 键集同步：完整按钮表必须与 `MainActivity.keyMask` 的位集一一对应；`PAD_IDS` /
  `PAD_KEY_CODES` / `PAD_LABELS` 与 `tests/test_crysirror_host_input.py`（解析 Java 键表）
  双向钉住；按画像裁剪时仅隐藏未启用按钮，启用按钮仍落在固定格子坐标上。
  按钮 → keyMask 位：

  | 按钮 | KeyEvent | keyMask 位 |
  | --- | --- | --- |
  | UP / DOWN / LEFT / RIGHT | 19 / 20 / 21 / 22 | 1<<4 / 1<<5 / 1<<2 / 1<<3 |
  | OK | 66（ENTER） | 1<<0 |
  | ESC | 111（ESCAPE） | 1<<19 |
  | CTRL | 113（CTRL_LEFT） | 1<<12 |
  | SHIFT | 59（SHIFT_LEFT） | 1<<11 |
  | SPACE | 62 | 1<<1 |
  | TAB | 61 | 1<<6 |
  | PGUP / PGDN | 92 / 93 | 1<<23 / 1<<24 |

- 几何确定（整数运算；`W×H` 为全屏视图像素，与 `screencap` 一致；`m=min(W,H)`）：
  `unit=9*m/100`（按钮边长）、`gap=unit/4`、`mx=2*W/100`（左右边距）、
  `my=3*H/100`（上下边距）、`hs=7*m/100`（手柄边长）。十字键在左下 3×3 网格：
  `c0=mx`、`c1=mx+unit+gap`、`c2=mx+2*(unit+gap)`；`r0=H-my-3*unit-2*gap`、
  `r1=r0+unit+gap`、`r2=r0+2*(unit+gap)`；UP=(c1,r0)、DOWN=(c1,r2)、
  LEFT=(c0,r1)、RIGHT=(c2,r1)。右下：ESC=(W-mx-unit, H-my-unit)、
  OK=(W-mx-2*unit-gap, H-my-unit)。顶左横排 i=0..5 依次 CTRL、SHIFT、SPACE、
  TAB、PGUP、PGDN 在 `(mx+i*(unit+gap), my)`。手柄左上角 `(W-mx-hs, my)`。
  点击点 = 格左上角 + `(unit/2, unit/2)`，手柄点击点 = 左上角 +
  `(hs/2, hs/2)`，长按即在同一坐标按住（`input swipe x y x y <ms>`）。
  机器可读形态是 `scripts/crysirror_pad.py` 的 `pad_geometry(W, H)`
  （单测钉 2400×1080 金值）：2400×1080 时 UP(217,757)、DOWN(217,999)、
  LEFT(96,878)、RIGHT(338,878)、OK(2182,999)、ESC(2303,999)、CTRL(96,80)、
  SHIFT(217,80)、SPACE(338,80)、TAB(459,80)、PGUP(580,80)、PGDN(701,80)、
  手柄(2314,69)。
- 编译自检：模板在仓库内没有 gradle 工程，Java 面用
  `javac --release 17 -cp <sdk>/platforms/android-36/android.jar` 编译
  `MainActivity.java`（`ZstdInputStream` 以同签名桩类替位，`org.json` 在
  android.jar 内）；编译通过只证明 Java 语法与 API 面成立，设备行为另行
  实机验证，两者分开记录。
- 交付 harness 点按通道：验收轮设 `PC2A_PAD_INPUT=1`，控制面步骤的按键
  改为在虚拟键盘坐标上 `input tap`（一次点按=一对按下/抬起帧），长按形态
  为同坐标 `input swipe x y x y 800`（按住 800ms 再抬）；若 `touch` 模式构建
  初始收起键盘（仅显 `KEY` 手柄），首条键步先长按 `KEY` 手柄展开键盘再点按；
  pad 无键位的 BACK 或裁剪键集未挂载的探针键保持 `input keyevent` 注入。
  坐标取 `scripts/crysirror_pad.py::pad_geometry`，W×H 用当步截图尺寸
  （会话朝向；`wm size` 报自然朝向，竖屏 1080×2400 时不能直接代入），
  与 Java `layoutPad` 由 `tests/test_crysirror_host_input.py` 双向钉住。默认关闭只为让保持注入语义的诊断路径原样可跑。

## 发布与交付

- 版本单一来源。发布版本只在 CHANGELOG 维护；SKILL 不维护独立版本；
  `backend_version` 取 CHANGELOG 当前条目并与发布 tag 一致；desktop/VERSION
  与 README 一致；宣传图 HTML 源在库（release-docs C18/C19）。
- 补丁与提交面。引擎补丁回灌按冻结顺序、幂等、与验收树逐字节等价；
  PR 白名单精确，越界即红（qlie-submission C24–C26/C34/C35）。
- 交付门槛。只有通过五平面互动路径验收且通过单层零未裁定硬门禁（五类终态逐行
  裁定、未裁定=0，含零 M1 具名 Open 与拒绝任何分层豁免配置；范围见「验收与证据」：
  控制面、菜单与模态浮层闭环面、渲染视觉面、翻译面、音频实机非静音面，游玩跨过
  一个场景即止，禁用引擎侧 `gap` 放行）的构建才可交付：未过验收的
  构建（临时兜底、仅加诊断、仅冒烟验证、全静音、残留引擎 `gap` 或存在未裁定
  清册行）只作内部验证件，不进入交付目录、不对外发布；验收证据须绑定最终交付
  APK 的 SHA-256 与日期，重建后须重跑完整五平面验收。

## 引擎支持分层（Tier 1 / Tier 2 / Tier 3 / L0）

权威单一事实来源为 `skills/pc2android/scripts/engine_tiers.py`（`ENGINE_TIER_CATALOG`），通过 `pc2android.py --list-engines`（支持 `--json`）与 `studio_inspect.support_tier` 统一对外暴露。L1 透传引擎明确划归 Tier 3，不得标示为 Tier 1 生产引擎。

### Tier 1（14 台：生产主力，统一门禁 + 零未裁定清册 / 闭环）

| ID | 名称 | 后端 | 本地化 | 交付门禁 | 签名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `aoi` | Aoi/AGS | `crysirror` | `crysirror-override` | `unified-tsv` | `Aoi/AGS` | 生产主力：素材级帧/资源门禁、零未裁定清册与真机闭环已通过 |
| `pasture` | Pasture (Prison) | `crysirror` | `crysirror-override` | `unified-tsv` | `Prison` | 生产主力：CRYSIRROR 清册 id 为 pasture，签名名为 Prison |
| `srpgstudio` | SRPG Studio | `crysirror` | `crysirror-override` | `unified-tsv` | `SRPG Studio` | 生产主力：素材推导、双 TSV 门禁与真机闭环已通过 |
| `artemis` | Artemis | `crysirror` | `crysirror-override` | `unified-tsv` | `Artemis` | 生产主力：动态 `root.pfs*` 分卷指纹与真机闭环已通过 |
| `bishop` | Bishop/BSX | `crysirror` | `crysirror-override` | `unified-tsv` | `Bishop/BSX` | 生产主力：真机五平面闭环与素材门禁已通过 |
| `willplus` | WillPlus/AdvHD | `crysirror` | `extract-units` | `unified-tsv` | `WillPlus/AdvHD` | 生产主力：标准 `extract_units` 与真机闭环已通过 |
| `qlie` | QLIE | `crysirror` | `extract-units` | `unified-tsv` | `QLIE` | 生产主力：零未裁定清册、资源推导与真机闭环已通过 |
| `krkr` | KiriKiri | `crysirror` | `extract-units` | `unified-tsv` | `KiriKiri` | 生产主力：零未裁定清册、资源推导与真机闭环已通过 |
| `rmmv` | RPG Maker MV | `webview-android` | `rpgm-adapter` | `unified-tsv` | `RPG Maker MV` | 生产主力：`rpgm` preflight、资产门禁与真机闭环已通过 |
| `rmmz` | RPG Maker MZ | `webview-android` | `rpgm-adapter` | `unified-tsv` | `RPG Maker MZ` | 生产主力：`rpgm` preflight、资产门禁与真机闭环已通过 |
| `rgss1` | RGSS1 (RPG Maker XP) | `mkxp-z-android` | `rgss-adapter` | `unified-tsv` | `RPG Maker XP` | 生产主力：RGSSAD v1、散装 `Data/` 与统一 TSV 门禁已通过 |
| `rgss2` | RGSS2 (RPG Maker VX) | `mkxp-z-android` | `rgss-adapter` | `unified-tsv` | `RPG Maker VX` | 生产主力：RGSSAD v2（`.rgss2a`）与统一 TSV 门禁已通过 |
| `rgss3` | RGSS3 (RPG Maker VX Ace) | `mkxp-z-android` | `rgss-adapter` | `unified-tsv` | `RPG Maker VX Ace` | 生产主力：RGSSAD v3、断点续跑与统一 TSV 门禁已通过 |
| `godot` | Godot 3/4 (GDScript/C#) | `godot-android` | `godot-l10n` | `unified-tsv` | `Godot` | 生产主力：Godot 3/4 与 C# 多版本、本地化与统一门禁已落地 |

### Tier 2（5 台：条件支持）

| ID | 名称 | 后端 | 本地化 | 交付门禁 | 签名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `reallive` | RealLive | `crysirror` | `extract-units` | `fixture-closed-loop` | `RealLive` | T3 引擎：标准 `extract_units` 与 `SEEN*.TXT` 覆盖挂载，合成夹具闭环 |
| `malie` | Malie | `crysirror` | `extract-units` | `fixture-closed-loop` | `Malie` | T3 引擎：标准 `extract_units` 与 `*-loc.pack` 原生覆盖挂载，合成夹具闭环 |
| `siglus` | Siglus | `crysirror` | `extract-units` | `fixture-closed-loop` | `Siglus` | T3 引擎：标准 `extract_units` 与 `Scene-loc.pck` 优先覆盖挂载，合成夹具闭环 |
| `electron` | Electron | `webview-android` | `none` | `unified-tsv-conditional` | `Electron` | 条件支持：仅纯 JS/HTML 的 `app.asar`；`webview_preflight` 阻断原生 `.node`/FFI 插件，`generic` preflight |
| `nwjs` | NW.js | `webview-android` | `none` | `unified-tsv-conditional` | `NW.js` | 条件支持：仅纯 JS/HTML 源码目录；禁止 `.node`/FFI 原生插件，强制 `generic` preflight |

### Tier 3（22 台：实验性 L1 透传，非生产引擎）

仅 CrySirror 签名识别透传（`maturity=experimental-passthrough`，`backend=crysirror`，`localization=none`，`delivery_gate=none`），无门禁与本地化闭环：
`avg32`（AVG32）、`bgi`（BGI/Ethornell）、`softpal`（SoftPAL）、`rfvp`（RFVP）、`nscripter`（NScripter）、`circus`（Circus）、`catsystem2`（CatSystem2）、`majiro`（Majiro）、`alicesoft4`（AliceSoft System 4）、`systemnnn`（System-NNN）、`sugarpot`（SugarPot）、`codex`（codeX RScript）、`nsystem`（N-System）、`n2system`（N2System）、`cmvs`（CMVS）、`exhibit`（ExHibit）、`minori`（minori）、`cvns`（CVNS）、`cm3d2`（CM3D2）、`com3d2`（COM3D2）、`amanatsulocation`（AmanatsuLocation）、`kirikiri_plugins`（KiriKiri plugins）。

### L0（10 项：显式不支持边界，具名阻断）

| ID | 名称 | 签名 | 说明 |
| --- | --- | --- | --- |
| `renpy` | Ren'Py | `Ren'Py` | CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界 |
| `unity` | Unity | `Unity` | 原生 Unity 运行时（IL2CPP/Mono）不在支持范围内，显式 L0 边界 |
| `tyrano` | TyranoScript | `TyranoScript` | CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界 |
| `cocos2d` | Cocos2d | `Cocos2d` | CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界 |
| `naughty_dog` | Naughty Dog | `Naughty Dog` | CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界 |
| `unreal` | Unreal Engine | `Unreal` | Unreal 原生运行时不受支持，显式 L0 边界 |
| `gdextension` | Godot GDExtension/GDNative | `GDExtension`, `GDNative` | Godot 含 `.gdextension`/`.gdnlib` 原生扩展时明确拒绝，显式 L0 边界 |
| `windows` | Windows native x86 executable | `Win32`, `Windows executable` | 原生 x86 Win32 可执行不在支持范围内，应使用 Winlator |
| `webview_native_addon` | Electron/NW.js native .node/FFI addons | `native addon` | 含原生 `.node`/FFI/动态库插件的 Electron/NW.js 包由 `webview_preflight` 具名阻断 |
| `unknown` | Unknown engine | — | 未识别引擎，按显式不支持边界（L0）处理 |

## 引擎行为基准（CrySirror）

降级只适用于不影响游玩操作与体验的缺口：缺失/不可解码的装饰性或非操作性
资源（对象为空、声音跳过、影片结束、字体缺字画框）记一次诊断并进入 VM
diagnostics，脚本继续；凡影响游玩操作或体验的缺口（翻页/转场、存读档交互、
输入反馈、剧情推进所依赖的资源）一律按缺陷修复，不以降级结案。未实现的
标准表现能力可先以同 duration/交换/等待语义的临时兜底避免中断，但必须
登记为待修复缺陷并跟进实现，不得记为已接受的降级；脚本/数据语义、未知
格式/opcode、存档写入与身份守卫仍显式失败；任何失败路径必须留日志。
资源预处理（格式适配与资源压缩）由 pc2and 构建期承担，见「数据与
本地化」；引擎侧不为单一游戏的资源格式新增解码器。
