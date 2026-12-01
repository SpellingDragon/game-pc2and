# Design: engine-localization-adapters

## D1 决策表

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 适配器位置 | 项目侧（Python 生成覆盖包） | QLIE 已验证；引擎侧钩子/运行时 JSON 为明令禁止 | 引擎侧翻译钩子（污染上游、违反非目标） |
| 共享层归属 | 00-core 独立域 | 四引擎为四个独立使用方，满足「第二使用方独立存在」 | 各域内复制（结构性重复）；共享层下沉 qlie 模块（单使用方抽象） |
| 语料 | 合成 fixture + CrySirror reader 交叉读 | 用户裁定：无游戏、先静态 | 真实语料（无）；纯 Python 自洽（写读同源，自证） |
| 编码策略 | 译文一律走引擎 loader 可解码的 Unicode 通道 | CrySirror 各 loader 已支持 UTF-16/UTF-8/GBK 自动判定或 NLS | Shift-JIS 内编码（表示不了中文） |
| 实机验收 | 只留钩子（清单+命令），不强制 | 用户裁定 | 立即实机（无语料） |

## D2 域表

| 域 | 边界（产出） | 依赖 | 被依赖 | 文件簇 |
|---|---|---|---|---|
| 00-core | 适配器契约、fixture 工具、交叉读探针、症状直译锚 | 无 | 01–04 | `scripts/localization_core.py`、`scripts/localization_dispatch.py`、`tests/test_localization_symptom.py`、`tests/localization_fixtures.py`、`tests/crossread/` |
| 01-krkr | KiriKiri 适配器：`.ks` 提取/注入 + XP3 覆盖包 | 00-core | 00-core(dispatch) | `scripts/krkr_localization.py`、`tests/test_krkr_localization.py` |
| 02-reallive | RealLive 适配器：Seen 文本 + NLS/编码重编码 + 覆盖产物 | 00-core | 00-core(dispatch) | `scripts/reallive_localization.py`、`tests/test_reallive_localization.py` |
| 03-malie | Malie 适配器：pack 档案读 + 文本注入 + 覆盖包 | 00-core | 00-core(dispatch) | `scripts/malie_localization.py`、`tests/test_malie_localization.py` |
| 04-siglus | Siglus 适配器：Scene.pck/文本提取注入 + 覆盖产物 | 00-core | 00-core(dispatch) | `scripts/siglus_localization.py`、`tests/test_siglus_localization.py` |

## D3 波次表

波次=汇报分组；解锁=依赖入 main（不是整波等待，R3）。

| 波 | 内容 | 解锁条件 |
|---|---|---|
| W1 | 00-core（含症状直译锚首日红） | 无 |
| W2 | 01-krkr ∥ 02-reallive（并发，文件簇零相交） | W1 import 绿 |
| W3 | 03-malie ∥ 04-siglus（并发，文件簇零相交） | W1 import 绿 |
| W4 | 域级收尾账（claims/closure/verify）+ F1–F4 | 各域叶完成 |

风险前置（R）：格式理解偏差是最不确定项——各域第一个叶即「最小可证伪路径」（合成档案→提取→注入→重打包→交叉读 probe exit 0），失败有回退且不阻他域。

## D4 合并规则

1. 同文件必合单，异簇全并发（R21/R28）；文件簇见 D2。
2. 共享面（`pc2android.py`、`localization.py`）只由 00-core 叶接线；引擎域禁止改他域文件与共享面（域 proposal 禁止事项固化）。
3. 每叶收尾前本模块 import 绿（`python3 -m py_compile`）；波内集成验证 = 全量 `python3 -m unittest`（R9/R21）。
4. 追认不得缩小原验收面；缩水=重开（R29）。
5. 三锚随叶行冻结；改锚=重开叶（R29）。

## D5 三级验收

| 级 | 判据 | 凭据 |
|---|---|---|
| 叶级 | 每叶 `验证：` 命令 exit 0（唯一判据，R5） | 命令输出原文 ⊢ |
| 域级 | ⚙closure 通过 + 域测试绿 + 交叉读探针对本域覆盖包 exit 0 + 原始档案哈希不变断言 | closure.tsv + 测试日志 |
| 顶级 | ⚙review/claims/verify 全绿；症状直译锚「红→绿」双证据（R33）；回滚本变更该锚必红；全量测试绿；实机钩子清单在档（不实跑） | round-N.md + 测试日志 + 清单 |

## D6 接口常数（R22 冻结，各代理以此为准，不等彼此产物）

- 模块名（引擎域产出）：`krkr_localization.py` / `reallive_localization.py` / `malie_localization.py` / `siglus_localization.py`，各导出入口 `localize_<engine>_game(game_root, catalog, executable=None) -> dict`（engine ∈ krkr|reallive|malie|siglus）。
- 报告 schema 键（冻结，缺失=失败）：`engine, scripts_total, matched, multiline, unmatched, override_path, original_unchanged, encoding`。
- 报告键语义（r2 O3 冻结）：`scripts_total`=含文本单元的脚本/场景数；`matched`=已写入译文的 catalog 源数；`multiline`=多行目标数（计数不注入）；`unmatched`=未改写文本单元数（krkr 含被跳过文件全单元；reallive=未写入 catalog 源；malie=未改写脚本条目；siglus=未改写 catalog 行）；`override_path`=覆盖产物绝对路径（四引擎统一）；键集跨引擎统一，语义按此表逐引擎钉死。
- dispatch（00-core 产出）：`localization_dispatch.py::localize_game(engine, game_root, catalog, executable=None)`，懒 import 引擎模块；`pc2android.py` 暂存路径经此调用（αᶜ 消费者锚）。
- 交叉读探针命令（冻结签名）：`bash tests/crossread/run_crossread.sh <engine> <覆盖产物路径>` → exit 0 ≔ CrySirror 对应引擎 reader 可解析。
- 症状直译锚（α⁺）：`tests/test_localization_symptom.py`，命令 `python3 -m unittest tests.test_localization_symptom -v`；断言四引擎端到端（fixture→覆盖包→译文回读一致→原始字节不变→零钩子）。
- 失败锚（α⁻，具名）：`test_symptom_original_archive_hash_changed_rejected`、`test_symptom_unmatched_text_preserved`、`test_crossread_mismatch_rejected`。
- 消费者锚（αᶜ）：`pc2android.py` 生产调用 `localize_game`（非测试直调）。

## D7 禁止与非目标

- ⊘ 改 `~/.pc2android/crysirror` 引擎 crate 源码做翻译钩子；probe 只读，一次性构建允许（产出不入库）。
- ⊘ 原始游戏档案任何形式改写（哈希不变量）。
- ⊘ 运行时 `*-translations.json`。
- ⊘ 以 ⚙ 绿宣称语义正确（⚙ 只判结构/字面）。
