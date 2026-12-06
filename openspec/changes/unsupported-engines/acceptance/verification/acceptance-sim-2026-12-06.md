# 验收模拟报告（2026-12-06，串行执行）

按 owner 指示：仅收集，不在本轮修复；结束后统一并发派发。

## 一、产品面（全绿）

| 门 | 命令 | 结果 |
|---|---|---|
| 集成全工作区 | `cargo check --release --workspace`（tip `691147fe`） | exit 0，`Finished … 12.23s` |
| pc2and 全量 | `python3 -m unittest discover -s tests` | 410 tests OK（13 skipped：设备门控未开） |
| 五域 crate | bishop 40 / aoi 29 / srpgstudio 65 / artemis 56 / pasture 62 | 全部 `test result: ok`，无失败 |
| 真机证据 | `validate.sh runtime-evidence` ×5 | bishop/artemis（device26）PASS；aoi/srpg/prison 为 **未绑定**（清理时重件被删，需 F 阶段重跑三台设备锚） |
| F1 共享零 diff | 各 PR 分支 vs `upstream/main` | aoi/srpgstudio/bishop/pasture = 0；artemis = 2（ADR-0105 `crysirror-lua` 例外，PR #34 已声明） |

## 二、门禁面（红项已归类，未修复）

| 门 | 红项数 | 类别 |
|---|---|---|
| `sub`（逐域） | 02:25 / 03:28 / 04:19 / 05:34 / 06:25 / 07:40 / 08:46 | 逐叶「正锚/负锚/消费者锚缺失」——新 `anchors.py` 要求三锚随叶行可判；旧叶行只有自然语言锚名 |
| `orch` / `review` | 27 / 244 | 「一级 tasks 混入叶形行」+ 上述逐叶锚类 |
| `closure`（带 `CLOSURE_EXTRA_ROOTS=/tmp/wt-integration`） | 02:1 / 03:1 / 06:1 / 07:0 / 08:16 / 05:8 / 04:16 | ①e2e 锚未在测试体字面引用 entry_symbol；②failure/recovery 锚测试名缺失或已改名；③08 的 `crysirror-prison` 旧路径残留；④04 为已证伪死域但 closure.tsv 仍被扫描 |
| `claims` | 1 | 缺 `acceptance/claims.tsv` |
| `verify` | 6 | r8/r9 轮次报告缺 verdict/observations/convergence 字段，r9 包络不可读 |

## 三、DOD 逐条判定

| 项 | 判定 | 证据 / 缺口 |
|---|---|---|
| D1 直译锚红转绿 | ✅ | `test_detect_recognises_supported_engines` 绿；`acceptance/red/day1-engine-onboarding.log` 在档 |
| D2 真机症状锚 | ⚠️ 措辞需改 | 五台均绿且 bishop/artemis 绑定；但 DOD 写「到标题」，实际标准为「运行帧或具名停点，不得虚报标题」（W5 裁决）；aoi/srpg/prison 需重跑重绑 |
| D3 adopt 契约清单 | ✅ | 各 `docs/native-api/*.md` 全量清单 + 未知分母节 |
| D4 共享 crate 零改动 | ✅（1 声明例外） | artemis 的 ADR-0105 lua escape 已在 PR #34 正文声明 |
| D5 上游 PR | ✅ | 六份在册（#31/32/33/34/36/38），#35 已撤；正文三节齐 |
| D6 独立验证 | ❌ | r8/r9 轮次字段不全（见上） |
| D7 全量门禁 | ✅ | 集成 workspace exit 0；pc2and discover 410 OK |
| D8 范围收缩有据 | ✅ | 04 域證伪档 + 08 重接入；Unity 裁决留 proposal |
| D9 「支持」语义 | ⚠️ 待裁 | CHANGELOG 1.9.0 与用户并行 studio 版本方案（2.6.0）冲突，需 owner 裁决发布口径后补 05.6/05.7 |
| D10 负结果条款 | ✅ | Bishop/Aoi 未决项均已入 native-api Evidence 与台账 |

## 四、并发派遣计划（本报告落盘后执行）

- **A 计划格式迁移**：为全部叶行补「正锚/负锚/消费者锚」可判形态，清除一级 tasks 的叶形行（触碰：各域 `tasks.md` + 顶层 `tasks.md`，单写者）。
- **B closure 修正**：按域更新 `acceptance/closure.tsv`（08 旧路径、05/02/03/06 的 e2e 字面与锚名；优先重指既有测试字面，不改引擎测试；04 死域处置按 Ω 裁决），逐域跑 closure 归零。
- **C 账务补齐**：创建 `acceptance/claims.tsv`，补齐 r8/r9 轮次报告字段与 r9 包络，`verify s5` 归零。

以上三组触碰集互斥，可并发；D2/D9 两项待 owner 裁决，不派发。
