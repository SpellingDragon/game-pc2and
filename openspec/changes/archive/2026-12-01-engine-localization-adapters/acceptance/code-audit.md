# Code Audit：engine-localization-adapters（独立只读审查）

审计人：只读代码审查员（≠实施者）。全程未改任何被审文件、未 commit；唯一产物为本文件。

## 一、审计范围

生产代码（全读）：
- `skills/pc2android/scripts/localization_core.py`、`localization_dispatch.py`
- `skills/pc2android/scripts/{krkr,reallive,malie,siglus}_localization.py`
- `skills/pc2android/scripts/pc2android.py`（仅本次接线相关改动：`--localization-engine`、`load_workbook_catalog(adapter=)`、暂存分流 `elif requested_engine`、`localize_game` 调用及其相邻集成函数 `stage_crysirror_game` / `prepare_crysirror_project` / `run_crysirror_pipeline` / `parse_args`）

测试与工具（全读）：
- `tests/test_localization_{core,dispatch,fixtures,symptom}.py`、`tests/test_{krkr,reallive,malie,siglus}_localization.py`
- `tests/localization_fixtures.py`、`tests/fixtures_{krkr,reallive,malie,siglus}.py`、`tests/assert_symptom_red.py`
- `tests/crossread/run_crossread{,_malie,_reallive,_siglus}.sh`、`tests/crossread/probe/src/main.rs`、`tests/crossread/{malie/probe,reallive/probe,siglus}/…`（3 个探针 `main.rs` + 4 份 Cargo 清单）

对照材料（只读，用于判定承诺与装载面，不作审计对象）：`openspec/changes/engine-localization-adapters/design.md`、`changes/{01-krkr,02-reallive,03-malie,04-siglus}/design.md`、`~/.pc2android/crysirror` 只读源码。

不在范围：`qlie_localization.py`/`localization.py` 既有代码、openspec 文档与 acceptance 证据本身。

## 二、探针命令与 exit

| 命令 | exit | 结果 |
|---|---|---|
| `git status --short`（game-pc2and） | 0 | 现场确认：`pc2android.py` 修改 + 22 个未跟踪新文件，其中含 `krkr_localization.py.orig` |
| `python3 -m py_compile` × 6 个新生产文件 | 0 | 全部可编译 |
| `python3 -m pyflakes …` | 1 | 模块未安装，未获 lint 结果 |
| `python3 -m flake8 --version` | 1 | 模块未安装 |
| `python3 -m unittest discover -s tests -p "test_localization*.py"` | 0 | 20 tests OK |
| `python3 -m unittest discover -s tests -p "test_*_localization.py"` | 0 | 48 tests OK |
| `python3 -m unittest … -v`（定位杂散输出） | 0 | `Error: resource range outside source` 为 `test_crossread_mismatch_rejected` 期间探针 stderr，系损坏产物预期输出 |
| `diff krkr_localization.py.orig krkr_localization.py` | 0 | 逐字节相同（备份残留实证） |
| `python3 -c "import importlib; print(importlib.util)"` | 1 | AttributeError，证实 fixtures `_load` 依赖 unittest 传递导入 `importlib.util` |
| `grep` × N（消费方/装载面/调试残留） | — | 结论随各条目引用 |

CrySirror 装载面只读核查（⚠️实测，源码在 `~/.pc2android/crysirror`）：`crysirror-launch/src/detect.rs:676,1123-1133`（XP3 全量挂载、companion 落 `__xp3/<stem>`）、`detect.rs:517-560` 与 `crysirror-krkr/src/storage.rs:25-43`（`KrkrPatch.json`→`LauncherOverlay` 是唯一遮蔽通道）、`detect/malie.rs:84-86`（只挂 `data*.dat`）、`crysirror-reallive/src/adapter.rs:268-283`（boot 只扫游戏根的 `SEENnnnn.TXT`）、`crysirror-siglus-integrated/src/native_vm/resource.rs:1019-1035`（场景包按名只取 `Scene.pck`）。

## 三、通读覆盖率

- 新增生产 6 文件 2,714 行：100% 逐行通读（46/25/474/1023/379/767）。
- `pc2android.py`：diff 29 行 + 邻接集成函数全读（范围内）；其余既有代码按对照需要抽查。
- 测试与工具 14 个 `.py`（2,783 行）：100% 通读。
- `tests/crossread/`：4 个 sh + 4 个探针 `main.rs` + 4 份 Cargo 清单：100% 通读。

## 四、分类扫描结果（按「不合理」判定清单逐类）

1. **死代码/无消费方**：有，见 polish P2。
2. **调试残留**：有，见 polish P1。生产 6 文件 grep `print( / dbg / TODO / FIXME / XXX / /tmp` 零命中。
3. **跨引擎不一致**：`unmatched` 等报告键语义按 `design.md:56` 冻结表逐引擎钉死（krkr=文本单元数 / reallive=catalog 源 / malie=脚本条目 / siglus=catalog 行），实现与冻结表逐一相符，**不是缺陷**；真问题见 P3、P7。
4. **解包/文件安全**：**无**。malie `_join_path`/`_split_path` 拒绝 `..`、`.`、空段、绝对路径、盘符、NUL；reallive 条目名定长 `SEEN%04d.TXT`（0..9999）；siglus 固定名 `Scene-loc.pck`；krkr 档案条目名仅作 dict 键从不落盘；无 zip-slip 面，无符号链接展开，索引/条目均有字节上限（`MAX_*_BYTES`）。
5. **错误处理**：裸 except **无**；生产 assert **无**；fail-open **无**（命中 0、损坏档案、哈希变化均显式 raise）。问题见 M1/M2（宣称吞掉未交付事实）、P4、P9。
6. **测试合理性**：主体断言咬产物字节与 CrySirror 交叉读探针（fixture 自写编码器 + 第三读者，非自证）；问题见 P4、P5。
7. **性能/资源**：见 P8；无句柄泄漏（探针缓存为进程外 cargo target，脚本用原子改名防半写竞争）。
8. **命名/接口**：见 P3、P6；（reallive `usable, rejected = _usable_entries(...)` 中 `rejected` 实为全量统计 dict，过小不单列）。

## 五、must-fix 表（不合并不能上线）

| # | 位置 | 问题 | 反事实（删掉/改掉谁会真的坏） | 建议修法 |
|---|---|---|---|---|
| M1 | `pc2android.py:3290-3295`（新增 else 分支）+ `reallive_localization.py:887-889` | RealLive 交付断路（⚠️实测）：`localize_game` 以 `assets/game` 为 game_root，产物写到其**同级** `assets/game.reallive-override/`；CrySirror boot（`crysirror-reallive/src/adapter.rs:268-283`）只扫游戏根内的 `SEENnnnn.TXT`，同级目录从未被读。02-reallive design 定义「安装 = 把 loose 文件复制进游戏根」，但该安装步骤在整条管线中不存在（grep `pc2android.py` 无任何 reallive/override 安装逻辑，⚠️实测），且 02-reallive design 未像 03-malie 那样登记「未接线」。 | 不改：`pc2android --localization-engine reallive` 必然产出无译文 APK（译文躺在 `assets/game.reallive-override/` 这一死路径），用户却看到注入成功；补一步拷贝（把 loose `SEENnnnn.TXT` 拷入 staging 副本 `destination`，不触碰用户源目录）即达成 design 定义的「安装」，用户拿到真译文。 | 在 `stage_crysirror_game` 的 localize 之后按引擎执行安装：reallive 至少把 override 目录内 `SEEN*.TXT` 拷入 `destination`；或对 reallive 显式报「产物已生成、安装未接」并退出非 0。 |
| M2 | `pc2android.py:3292-3295`、`4149` | 接线宣称超出实际交付（⚠️实测，逐引擎核实）：`record_remediation` 报「injected N localized scripts into <override>」，`--localization-engine` help 称「Localization adapter for non-QLIE games」，但四引擎产物均未接入任何运行时装载路径——(a) krkr `<game>-loc.xp3` 挂为 companion `__xp3/<stem>`（`detect.rs:1123-1133`），遮蔽原档需 `KrkrPatch.json.patchArchives` 声明（`storage.rs:25-43`、`detect.rs:517-560`），清单由 porting 侧生成，pc2android 并未生成（grep 零命中）；(b) malie `<game>-loc.pack` 不在 `data*.dat` 挂载过滤内（`detect/malie.rs:84-86`）；(c) siglus `Scene-loc.pck` 不被 `find_scene_pck_path_for_append` 按名解析（只取 `Scene.pck`，`resource.rs:1019-1035`）；design 所称「Select.ini 指向该目录即完成切换」与该解析器行为不符（❓推断，config `scene` 字段直指 `Scene-loc.pck` 的可达性未实测）。同一行日志另有量纲错误：N 取 `matched`（catalog 源数）却称「localized scripts」（脚本数，D6 报告键不含 changed）。 | 不改：`--localization-engine {krkr,reallive,malie,siglus}` 对四个引擎全部静默产出未生效构建并谎报注入完成；删掉/收窄这句宣称与 CLI help，没有任何真实消费者变坏（`result['translations']` 只喂报告），却使用户状态与现实一致。 | 二选一：(1) 补装载钩子（krkr 生成 `KrkrPatch.json`、malie 改挂载名/追加 mount、siglus 按 `Scene.pck` 命名或宿主 config 指名）；(2) 将 CLI help 与 remediation 改为如实陈述（「产物已写至 X；装载钩子未接」），并把 N 的量纲改为 `matched` 个 catalog 源。 |

## 六、polish 表（不阻断合并）

| # | 位置 | 问题 | 反事实 | 建议修法 |
|---|---|---|---|---|
| P1 | `skills/pc2android/scripts/krkr_localization.py.orig` | 编辑器备份残留，与 `krkr_localization.py` 逐字节相同（diff exit 0，⚠️实测），属开发期产物。 | 删除后无人坏（无任何引用，grep 零命中）。 | 不入库，删除。 |
| P2 | `siglus_localization.py:705,716,641`；`reallive_localization.py:788`；各 `apply_catalog` stats 键 | 仅测试/无消费方的生产面：`hash_tree(skip_override=True)` 的 `skip_override` 无任何调用方传非默认值（生产两处均默认）；`stats['codec']` 零消费方；`reallive.extract_texts` 仅测试调用；krkr/reallive/malie/siglus stats 中 `changed_scripts`/`usable_sources`/`catalog_entries`/`replaced_*`/`skipped_*`/`unmatched_units` 等键生产不读（按「测试不纳入衡量」）。 | 删掉这些参数/键/函数，生产路径零变化，仅测试需同步。 | 死参数删除；stats 收敛到报告真正消费的键，或显式声明为诊断面并让报告/日志消费之。 |
| P3 | `siglus_localization.py:729` vs `758-767` | docstring 称 `scripts_total` “counts the scene chunks that carry text”，实现报 `len(scripts)`（含零字符串场景）；冻结表 `scripts_total=含文本单元的脚本/场景数` 的限定词在四个适配器均未实现（全部按条目计数，krkr=全部 `.ks`、reallive=全部场景、malie=全部 `.ms`）。fixture 全部含文本，测试分辨不出。 | 改 docstring 或改计数，二者必居其一；不影响现有测试通过与否。 | 与冻结表对齐口径（实现按「含文本单元」过滤，或改冻结措辞为「条目数」），并给 siglus 加一条含空场景的 fixture 断言。 |
| P4 | `siglus_localization.py:592-597`；`test_siglus_localization.py:181-182` | 防御面漂移：siglus 用 `getattr(catalog,'adapter',None)`+`hasattr(exact_map,'items')` 鸭子防御并抛 `TypeError`，其余三适配器直接 `catalog.adapter` 抛 `RuntimeError`；经 adapter 守卫后该 `TypeError` 分支实际不可达（`object()` 在 adapter 检查处即 RuntimeError），测试又用 `(RuntimeError, TypeError, AttributeError)` 三选一断言，咬不住任何具体契约。 | 删掉 `TypeError` 分支与 `getattr` 防御，改为三适配器同款直接检查，行为不变。 | 统一四适配器的 catalog 契约检查形态与异常类型；测试断言具体异常与文案。 |
| P5 | `tests/test_localization_dispatch.py:58-68` | `test_no_runtime_translation_layer` 声称钉 C5「生产不得长出运行时翻译层」，实现只是扫描 `'runtime_translation'` 子串（并自证扫描面非空）；任何别名的翻译层都能通过，恒真守卫。 | 删掉该测试，承诺照旧无人守护（即现状）。 | 改为结构面断言（生产模块 import 面/调用面清单），或从锚点清单中撤下该承诺。 |
| P6 | `tests/localization_fixtures.py:1-7` | docstring 仍称「Only KiriKiri fixtures exist in this slice; the other engines raise NotImplementedError」，与 `fixtures_{krkr,reallive,malie,siglus}.py` 四者皆在矛盾。 | 改掉文案无人坏。 | 按现状重写该段（四引擎 fixture 均由 `fixtures_<engine>.py` 提供）。 |
| P7 | `tests/crossread/run_crossread*.sh` | 同类脚本各写各的口径：缓存目录变量四种命名（`CROSSREAD_WORK_ROOT` / `PC2ANDROID_CROSSREAD_SIGLUS_CACHE` / `PC2ANDROID_CROSSREAD_CACHE` / `MALIE_CROSSREAD_BUILD_DIR`）与两种默认（krkr/malie 固定 `/tmp/...` 无视 `$TMPDIR`，siglus/reallive 尊重 `$TMPDIR`）；CrySirror 根变量 `CRYSIRROR_ROOT` vs `PC2ANDROID_CRYSIRROR`；重建判定不一（`-nt` 缓存跳过 vs 每次 `cargo build`）；krkr 硬编码 `MIN_MINOR=95` 而 siglus 从 workspace `rust-version` 派生；malie 清单缺 `[workspace]` 段；`run_crossread.sh selftest` 只覆盖 krkr 依赖 crate。固定 `/tmp` 名可被他人预建目录占位（❓推断，本地测试工具威胁有限）。 | 统一口径后行为不变，仅环境变量名需要一次性迁移说明。 | 收口为一份共享 helper（env 名、TMPDIR 尊重、工具链门槛派生、selftest 全引擎）。 |
| P8 | `siglus_localization.py:737-755` | 一次运行对同一 `Scene.pck` 全量读取+解析 3 次（`localize_siglus_game` 的 `load_pack`、`extract_scripts` 的 `load_pack`、`build_override_pack` 的 `load_pack`），再加 `hash_tree` 前后两遍全树哈希；`MAX_PACK_BYTES` 512MB 上界内属「重复解析同一档案」。 | 收口为一次 `load_pack` 透传后，产物与报告不变，只省 I/O。 | `localize_siglus_game` 解析一次后把 `_Pack` 传给 `extract_scripts`/`build_override_pack`（保留旧签名并存迁移）。 |
| P9 | `pc2android.py:3245-3251` | 显式 CLI 参数被静默丢弃：`is_qlie` 时 `--localization-engine` 被忽略；非 QLIE 时 `--localization-source hymt3` 被忽略。 | 加一行 WARN 不影响任何产物。 | 参数与实际路由不一致时记录 remediation/WARN，或参数校验期直接拒绝组合。 |

## 七、verdict

需修复后合并
