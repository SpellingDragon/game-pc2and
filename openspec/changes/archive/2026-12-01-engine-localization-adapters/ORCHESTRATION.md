# ORCHESTRATION: engine-localization-adapters

## 一、结论

四引擎适配器（01-krkr∥02-reallive∥03-malie∥04-siglus）以 00-core 为启动门分两波并发推进；无游戏语料，静态验证（合成 fixture 往返 + CrySirror reader 交叉读）为唯一判据，实机只留钩子。派发原子=叶簇（文件簇零相交），不整域派发（R28）。

## 二、编排四问

- 次序：W1（00-core，含症状锚首日红）→ W2/W3（四引擎域，启动门=00-core 契约可 import ∧ D6 冻结）→ W4（收尾 F1–F4）。波次=汇报分组，解锁=依赖入 main（R3）。
- 授权：各域白名单=本域文件簇（design D2）；00-core 白名单含 `pc2android.py` 唯一接线点；CrySirror 树与他域文件 ⊘ 改写；跨域缺陷情报报 Ω 裁决（R8）。
- 凭据：每叶 `验证：` 命令 exit 0（R5）；⚙closure/claims/verify 机判；红日志入 `acceptance/red/`；探针输出原文 ⊢；Ω 收汇报必复验（R7）。
- 释放：叶完成→Ω 复验→依赖文件簇解锁即派就绪单，不等逐波指令（R31）；◉ 停点：资源门缺凭据、提交/归档需明示、重大取向裁定、blocked、DoD。

## 三、明细

- 派发单粒度：单=叶集合，同文件必合单、异簇全并发；W2/W3 各两单并行。
- 执行环境：主工作区统一执行（用户裁定 ⊘ 起 worktree）；代理互斥文件簇防互踩（R21/R17）。
- 启动门声明：W2/W3 派发单首行注明「启动门已开：00-core import 绿 + D6 冻结」，未开则代理只读设计写测试骨架。
- 等待表：02.3（偏移重定位）、03.4（加密复刻）、04.4（容器写侧）为高不确定叶，探针失败→登记等待表→◉ 升用户裁定，⊘ 自行降级验收面（R29）。
- 长跑单规避（R32）：探针构建类单独立成叶，不与实现叶混派；每单预期 ≤20min。
- 波后评估（R30）：每波收尾派独立只读子代理核查五面（正式入口/失败路径/重开一致/锚强度/报告 schema），偏差返工止于波内。
- 审核包络（R41）：每轮派发前冻结 {待验声明=claims 行, T=各叶文件簇, 不变量=哈希不变+零钩子+未命中保真, 排除=qlie 既有实现/CrySirror 树, 探针预算=3/叶, 收敛判据=frontier 空+根因关闭}。

## 四、台账

| 单号 | 叶 | 波 | 状态 | 凭据 | 备注 |
|---|---|---|---|---|---|
| W1a | 00.1–00.5、01.1 | W1 | 完成（已勾） | 13 tests OK + CLI dry-run + 哈希不变 | 麻雀切片；00.5 ◉ 已裁（见下） |
| W2a | 02.1–02.5 | W2 | 完成（已勾） | 域套件 OK + 交叉读 exit 0 + 10/10 稳定 | RealLive；场景全有或全无裁决 |
| W3a | 03.1–03.5 | W3 | 完成（已勾） | 13 tests OK + 交叉读 exit 0 | Malie；加密 profile Deferred-D1 |
| W3b | 04.1–04.5 | W3 | 完成（已勾） | 13 tests OK + 变异 4/4 击杀 | Siglus；BOM 裁决、mdl Deferred-D2 |
| tool-1 | — | — | 完成 | selftest 37 项 exit 0 | closure/claims 已支持 Python |
| W1b | 01.2–01.5 | W2 | 完成（已勾） | 域套件 OK + 变异活性 + 144 全量 | 01-krkr 余叶 |
| F-ev | claims 证据组 | F | 完成 | claims f exit 0（21/21 变异击杀）+ 146 全量 OK | 含 corrupt_override 目录兼容、四引擎路由复核 |
| r1 | — | S5 | 完成（不放行） | round-1.md（2 blocker） | B1 krkr 同文件未命中行转码；B2 零钩子断言面缺失 |
| fix1 | B1/B2 修复 | S5 | 完成 | 变异自证 + 148 全量 ×4 + claims f exit 0 | krkr 同族改写/跨编码跳过；零钩子写集断言；四探针竞态修复 |

fix1 裁决受理（Ω）：①「文本单元」= 含非 ASCII 字符的行（ASCII 字节跨编码恒等，纯控制行不计——否则 cp932 全文件改写分支成死码）；② C7 措辞回写「同族改写/晋升 UTF-8 BOM」（已改 spec）；③ 产物内 metadata JSON 允许、含译文 JSON 拒绝（贴零钩子语义）；④ 全跳过仍硬失败（防静默空包）。

r2 处置记录（verdict 放行，frontier 空）：O1 closure 账按域建（skill 规定产品域建 closure.tsv），域级五份 exit 0；顶级跑 closure 不适用（会把域叶聚合判缺账），W2/W3 行编号已唯一化为 W2a/W2b/W3a/W3b，台账措辞改「域级 closure 五域 exit 0」。O2 非 JSON 译文查找表不在契约禁面字面内——接受为已知边界（行为断言已挡 JSON 侧车；引擎无钩子+无消费方为实证）。O3 报告键语义按引擎冻结入 design D6 附注。O4 回滚红日志=基线态红（模块移除），如实标注，非断言红。

r3 处置记录（增量终审 verdict 放行，frontier 空）：O1（override_path 绝对性前提）→ 已修：localization_core.validate_report 增绝对性校验（相对即 ValueError）+ core 测试补负例 test_report_relative_override_rejected；O2（staged 落点断言弱化）→ 已修：改 is_absolute + is_relative_to(root/'staged') + is_file 三断言。两修复后全量 148 OK、claims f exit 0（C5/C9 变异按新代码重生成并击杀还原）、verify f exit 0。krkr override_path 相对→绝对统一（O3 漂移收口）后曾致共享交叉读入口 exit 2，修为绝对后四引擎 exit 0（crossread-x4.log 在档）。

## 终账（F1–F3 收口）

- 25/25 产品叶勾选，各叶验证命令 exit 0；域级 closure 五域 exit 0；claims f 21/21 变异击杀 exit 0；⚙review exit 0；全量 unittest 148 OK；交叉读四引擎 exit 0。
- 独立验证三轮：r1（不放行，B1/B2）→ fix1 → r2（放行）→ r3（增量放行）；报告在 acceptance/verification/。
- DoD D1–D10 全勾；红绿三证在 acceptance/{red,green,f}/。
- F4 归档 = 法定停点（◉ 提交/归档需明示），未执行；工作区未 commit。

## 合并前代码审计（用户指令：检查清理不合理代码后 merge）

- 审计报告：acceptance/code-audit.md（verdict 需修复后合并；must-fix 2 + polish 9）。
- ◉ 裁决（M2）：取「收窄宣称」不补运行时钩子——本变更范围=静态适配器（无语料不实机，用户裁定），引擎侧零钩子为硬约束；运行时挂载半补=不可验证的半交付，劣于如实收窄。四引擎运行时挂载立 **Deferred-D3**：krkr（launcher KrkrPatch.json.patchArchives 声明）、malie（挂载过滤 data*.dat 命名/优先级）、siglus（Scene.pck 按名解析）、reallive（拷根后 boot loose 扫描，M1 补齐即视为交付）。语料/实机阶段按 device-checklist 逐引擎接线并验收。
- M1 不属可收窄项：RealLive「安装=拷入游戏根」为 design 已承诺、项目侧暂存层可实现、boot 路径静态可证 → 修复实现（暂存层拷贝，仅新增不覆盖）。
- 修复单 fix-audit 在飞（M1/M2 收窄/polish 1–9）；完成后复跑全门 + 独立复核 → 归档 → squash commit → push。

r1 处置记录（R41 分流）：B1 → 裁决「同编码文件保持原编码改写（未命中行字节不变）；cp932 文件仅全命中才整文件重编码，否则整文件跳过（计 unmatched）」，fix1 实施+变异自证；B2 → 补行为断言（localize 写集恰为覆盖产物、无 JSON 侧车），字面扫描保留作辅。observations 处置：C19/BOM 措辞回写（已改）；D6 交叉读签名改「覆盖产物路径」（已改）；冻结锚名 `test_crossread_mismatch_rejected` 由实现改名对齐（fix1）；多行措辞改「多行计数（不注入）」（已改）；unmatched 跨引擎语义在各 docstring 固化（已固化，接受为口径差异）；reallive 探针并发竞态=缺陷（fix1 修）；红日志成色：C3=day-1、余=变异捕获（claims 规则允许，台账在案）；closure 红项系 review 时点旧检查器，现五域 exit 0（已闭环）；hash `*-loc.*` 边缘=安全失败方向（接受）；DOD D2 回滚红日志已补档 C3-rollback.log。

◉ 裁决记录：00.5 门禁与波次次序冲突 → 取方案 (a)：assert_symptom_red.py 只证首日红/回滚态（C3.log `FAILED (errors=4)` 在档 + 回滚态 exit 0 已证），终态以 DoD D1 红→绿双证据收口；验收面未缩小（R29）。W1a 申报偏离两项已受理：`--localization-engine` CLI 参数与 `load_workbook_catalog(adapter=)`（消费者可达性必要，QLIE 旧语义不变）；覆盖包命名取 `game_root.name`（staging 实名）。交叉读多引擎路由待各域回收后由 Ω 统一接线。
◉ 裁决记录（03-malie）：加密 profile（CFI/Camellia）未复刻，覆盖包走 reader 明文 LIBP 分支 —— 接受为本变更静态验收路线（无语料不可构造 exe 派生密钥；另造 key 通道=第二真相）；真实语料接入时另立「加密 writer + material 派生」工作项（Deferred-D1）。多行单元计数不注入（行结构保真）已受理。
◉ 裁决记录（02-reallive）：①「场景全有或全无」（单场景含未命中文本则整场不译，skipped_scenes 记账）——接受，保 C10 字节保真优先；② sel 选项文本一并翻译（GBK 场景内留 SJIS 必乱码）；③ 产物=游戏根同级 `<game>.reallive-override/`（hash_tree 不变量兼容），安装=拷入游戏根。
◉ 裁决记录（04-siglus）：① 译文 UTF-16LE 不写 BOM（读侧 from_utf16_lossy 直读，BOM 会变 U+FEFF 前缀违反 C19 逐字符一致）；② key.toml `override_string_encryption=mdl` 显式拒绝（启发式跨 deflate 不稳）→ Deferred-D2 语料接入时再立；③ 覆盖=完整 `Scene-loc.pck`（无 loose 通道）。
◉ 裁决记录（closure Python 可见性）：closure.py 原以 Go 大小写惯例（首字母小写=内部）判 Python 符号，误伤公开 snake_case 入口（dispatch 动态 getattr 引用，静态不可见）→ 修检查器语义：Python 内部=`_` 前缀（Go 路径不动），与检查器文档「导出公共入口可无仓内生产调用，但 E2E 必须真实引用」对齐；selftest Python 负例符号同步改 `_helper_only`。修复后 selftest exit 0、closure 五域 exit 0。⊘ 改台账骗过机判（F 证据组明确拒绝，正确）。
集成缺口（Ω 收口单）：① 交叉读四引擎路由 —— 已闭环（run_crossread.sh 委派三域脚本，四引擎 exit 0 复核）；② corrupt_override 目录产物兼容 —— 已闭环（新增 test_corrupt_override_accepts_directory_artifact 锚）；③ 02/04 域探针实现差异（`#[path]` 编译 reader 模块 vs 独立 crate 引源）—— 记录在案，读侧独立性已各自反证。
