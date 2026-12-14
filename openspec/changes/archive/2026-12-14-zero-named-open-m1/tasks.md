<!-- 只编排：一级任务不产实现，实现全部在 changes/ 域内；进度=一级 checkbox 由 Ω 核对 leaf status 后更新 -->
<!-- 启动门：W0 启动门 = S5 独立语义审查与直译红锚就绪；W1 启动门 = 01.2 红锚落盘；W3 共享层启动门 = 用户逐项 ◉ 批复；W4 逐台启动门 = 01.3、09.2（WillPlus 另需 09.3）与该引擎域全部叶回收；W5 启动门 = 六台与 09.4 全部真机过门 -->
<!-- 波次=汇报分组；解锁=依赖叶入基线（⊘整波等待）；同波触碰集 T 零相交；因磁盘紧张（余58G）六引擎统一复用单一集成树 `CRYSIRROR_SOURCE` 与单一 target 缓存，开发由 implement 子代理分 crate 写码，编译/打包/真机由 Ω 统一串行调度 -->

# Tasks: zero-named-open-m1

```mermaid
graph TD
  W0["W0 门禁与垂直切片：01.1 移出暂存 ∥ 01.2 首日红锚 ∥ 05.1 SRPG音频垂直切片"]
  W1["W1 音频与低债并发：01.3 五平面harness ∥ 02.1-02.3 WillPlus ∥ 03.1 Aoi BGM ∥ 04.1 Pasture音频+四屏 ∥ 06.1 Artemis音频/键位 ∥ 07.1 Bishop音频"]
  W2["W2 存读与核心玩法（按域逐叶解锁）：03.2-03.4 ∥ 04.2-04.4 ∥ 05.2-05.5 ∥ 06.2 ∥ 07.2-07.5 ∥ 09.1-09.3"]
  W3["W3 共享层逐项报批（◉）：03.5 Aoi视频 ∥ 06.3 Artemis Pluto/Lua ∥ 06.4 Artemis转场/视频"]
  W4["W4 逐台集成与真机重验：08.1-08.6 ∥ 09.4 KiriKiri反馈样本实操复现（单模拟器串行跑机）"]
  W5["W5 统一文档与收口：08.7 CHANGELOG/README/M2清册 + F1-F4"]
  W0 --> W1 --> W2 --> W3 --> W4 --> W5
```

## 域清单（实现全部下沉二级域，进度由 `validate.sh leaf status` 派生）

- [x] 01 交付硬门禁与旧包暂存（W0–W1，无前置）→ [changes/01-delivery-gate/tasks.md](changes/01-delivery-gate/tasks.md)
- [x] 02 WillPlus 全部 8 项 Partial 清零（W1，复用单集成树专属 crate 目录）→ [changes/02-willplus-m1/tasks.md](changes/02-willplus-m1/tasks.md)
- [x] 03 Aoi M1 可玩闭环清零（W1–W3，`03.5` 共享视频 ◉ 报批）→ [changes/03-aoi-m1/tasks.md](changes/03-aoi-m1/tasks.md)
- [x] 04 Pasture M1 可玩闭环清零（W1–W2，核心体检+四屏+音频+存读）→ [changes/04-pasture-m1/tasks.md](changes/04-pasture-m1/tasks.md)
- [x] 05 SRPG Studio M1 可玩闭环清零（W0–W2，`05.1` 音频垂直切片先行）→ [changes/05-srpgstudio-m1/tasks.md](changes/05-srpgstudio-m1/tasks.md)
- [x] 06 Artemis M1 可玩闭环清零（W1–W3，`06.3`/`06.4` 共享层 ◉ 报批）→ [changes/06-artemis-m1/tasks.md](changes/06-artemis-m1/tasks.md)
- [x] 07 Bishop M1 可玩闭环清零（W1–W2，音频+存读+消除 Blocked+菜单/动画）→ [changes/07-bishop-m1/tasks.md](changes/07-bishop-m1/tasks.md)
- [x] 08 逐台集成、五平面真机重验与文档统一收口（W4–W5，按台叶前置解锁）→ [changes/08-integration-and-delivery/tasks.md](changes/08-integration-and-delivery/tasks.md)
- [x] 09 译文控制字符清洗与引擎字形防御（W2–W4，纳入用户反馈 KiriKiri `invalid positioned glyph` 崩溃闭环与实机复现）→ [changes/09-glyph-control-and-l10n-guard/tasks.md](changes/09-glyph-control-and-l10n-guard/tasks.md)

## 收尾门（F 阶段：全部域勾完且 DoD 逐条落凭据后执行）

- [x] F1 共享层与契约 diff 核验：核验 CrySirror 共享 crate 仅含经用户 ◉ 批准并登记的改动，未批准共享层 diff=∅，且 `docs/api` 同步更新
- [x] F2 全量门禁复跑：`python3 -m unittest discover -s tests`、`tests/test_zero_open_gate.py`、`tests/test_glyph_control_l10n_guard.py` 与六台 M1 + `crysirror-krkr` `--release` 全套单测/零售测试 exit 0
- [x] F3 DoD 逐条对账与独立验证：直译锚红→绿双证据、六台五平面真机与 KiriKiri 反馈样本 `validate.sh runtime-evidence` 绑定最终 APK SHA-256、独立验证报告末轮 `frontier=[]` 且 `verdict=放行`、`validate.sh claims f` & `closure` & `verify f` 全绿
- [x] F4 归档与 M2 导览：二级域 delta 转正主 spec、`openspec archive zero-named-open-m1` 并输出 M2 结转清册启动导览
