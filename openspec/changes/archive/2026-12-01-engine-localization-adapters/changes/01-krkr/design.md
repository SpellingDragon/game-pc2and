# Design: 01-krkr

## 技术要点

- 文本单元：XP3 内 `.ks`/`.tjs` 文本条目；译文写出 UTF-8 BOM（`decode_auto` 命中 BOM 分支，绕过 Shift-JIS 歧义）。
- 提取保真：文本行内控制码/标签（`@click`, `[r]`, `%` 等）不参与匹配切分；未命中条目整条字节原样保留。
- 覆盖包：`<game>-loc.xp3`（命名常数）；覆盖语义两条候选路线在叶 01.4 裁决并回写本表——(a) CrySirror compound 多档挂载（storage.rs 优先级）；(b) `KrkrPatch.json` launcher overlay。探针 exit 0 是唯一判据。
- 哈希不变：生成前后对游戏根做 hash_tree 断言，原始 XP3/档案零改写。
- 取舍记录：不走「整包重打 data.xp3」——原始档案改写违反非目标；若 (a)(b) 均不满足，升级用户裁定（◉）。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：tests/test_krkr_localization.py::TestMinimalPath::test_krkr_roundtrip（合成 XP3→提取→注入→覆盖包→回读一致）。
- α⁻（负锚）：test_corrupt_xp3_rejected、test_krkr_unmatched_text_preserved、test_krkr_original_hash_changed_rejected。
- αᶜ（消费者锚）：pc2android.py 生产路径 → localization_dispatch.localize_game → localize_krkr_game。

## 裁决记录（01.2–01.5 实施期）

1. 源编码分支（01.2）：`extract_scripts` 返回档案内原始字节；`decode_script` 依次判定 UTF-16LE BOM → UTF-8 BOM → 无 BOM UTF-8 → Shift-JIS。fixture 覆盖三种源编码（UTF-8 分 BOM/无 BOM 两变体，共四条目），四分支都以「提取字节 == fixture 自写字节」与「解码行 == 授权行」双断言钉住。依据：proposal 依赖节所列 CrySirror `decode_auto` 优先级；实测 C7 译文 BOM 回读一致。
2. `.tjs` 范围（01.2）：技术要点写「`.ks`/`.tjs` 文本条目」，本域只提取 `.ks`。依据：tasks.md 01.2 冻结「`.ks` 文本单元」；`.tjs` 常为编译字节码（推断，未获真实语料证实），按文本行匹配无成立根据。失败模式安全：命中 0 时入口显式 RuntimeError，不静默产出空覆盖包。真实语料若含文本型 `.tjs`，另立叶处理（等待表）。
3. 多行目标（01.3）：含换行的译文不注入，只计入 `multiline`；行结构保真优先（与 03-malie 受理口径一致）。
4. 目录适配器契约（01.3）：`apply_catalog` 拒绝 `adapter != 'krkr'` 的 catalog。依据：`apply_catalog` 是 01.3 声明的 entry symbol（acceptance/closure.tsv），入口契约与 `localize_krkr_game` 同级；变异实测（去守卫）qlie catalog 会静默命中 krkr 行。
5. 覆盖语义（01.4）：取路线 (a) LauncherOverlay 多档挂载；`KrkrPatch.json` 是 (a) 的清单投递通道，不是并列备选。依据（只读 CrySirror 源码）：`crysirror-launch/src/detect.rs:494-503` 定义 `gameExecutableFile/patchArchives/patchProtocols/patchNoProtocol`，`:517-560` 读清单并构造 `LauncherOverlay { archives: patchArchives }`；`crysirror-krkr/src/storage.rs:25-31` 声明「first existing member taking priority」，`:43` validate 拒绝 `data.xp3`，`:638` 安装覆盖，`:669` `launcher_override` 在 compound 哈希与 auto path 之前命中。⇒ 命名常数 `<game>-loc.xp3`（basename、`.xp3`、非 `data.xp3`）满足 validate；挂载前提是该文件名被 `KrkrPatch.json.patchArchives` 声明，清单由 porting 侧 launcher 生成，不在本域白名单。静态边界：探针 exit 0 只证格式可解析；挂载优先级有源码依据，无实机证据（无语料，实机只留钩子）。
6. 哈希不变量的检测域（01.5）：`localize_krkr_game` 的 before/after snapshot 只能发现「单次调用内」对游戏根的改写；fault-injection（写包后追加原始档案字节）实测守卫抛错，变异实测（去守卫）同一篡改会带着 `original_unchanged: True` 正常返回。跨调用/外部改写由 corrupt 负锚与 `hash_tree` 断言覆盖；报告项的 `True` 是常量，其真实性由守卫保证，不由报告值自证。
