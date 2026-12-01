# Design: 04-siglus

## 技术要点

- 文本单元：Scene.pck 内场景文本（UTF-16 为主通道，gameexe 先猜 UTF-16LE）；译文以 UTF-16LE+BOM 写出。
- 容器加密：Scene.pck 若为加密容器（decode table/key_toml 机制），writer 须按 crysirror-siglus 读取实现复刻写侧；复刻失败即升 ◉。
- 覆盖产物：`Scene-loc.pck`（命名常数）或 loose 覆盖（叶 04.4 裁决回写本表）；原始 pck 零改写。
- 提取保真：未命中条目整条字节原样；文本段之外的场景结构（指令、偏移、校验）随重打包重建。
- 哈希不变：生成前后 hash_tree 断言。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：tests/test_siglus_localization.py::TestMinimalPath::test_siglus_roundtrip（合成 pck→提取→UTF-16LE 注入→覆盖产物→回读一致）。
- α⁻（负锚）：test_corrupt_pck_rejected、test_siglus_unmatched_text_preserved、test_siglus_original_hash_changed_rejected。
- αᶜ（消费者锚）：pc2android.py 生产路径 → localization_dispatch.localize_game → localize_siglus_game。

## 裁决记录（叶 04.4 回写）

依据均来自只读参照 `~/.pc2android/crysirror`（下称参照树）与叶 04.1–04.5 实测输出。

1. **覆盖语义 = 完整 pck 替换，产物名 `Scene-loc.pck`。** 参照树 `crysirror-siglus-integrated/src/native_vm/resource.rs::find_scene_pck_path_for_append(project_dir, append_dir)` 只在 `project_dir[/append_dir]/Scene.pck`（空 append 时兼容 `Data/Scene.pck`）按名取包，不存在 loose 散文件或增量合并通道。故写出的必须是自足的完整场景包，放在原始 `Scene.pck` 同目录；`Select.ini` 指向该目录即完成切换。原 `Scene-loc.pck` 命名常数据此保留。

2. **容器写侧按参照读侧复刻。** `scene_pck.rs` 判定 `original_source_header_size > 0` 即场景块为「LZSS + XOR(SCENE_KEY，256 字节固定表；`scn_data_exe_angou_mod != 0` 时先叠 16 字节 key.toml key)」。写侧同构：未命中场景整块**存储字节原样搬运**（不重压缩），命中场景用纯字面量 LZSS 重编码后再叠同一 XOR 链；`original_source_header_size == 0`（easy-link）时按裸块写出。

3. **字符串表通道 = UTF-16LE code units + XOR(28807 × string_id)。** 与 `scene_stream.rs::get_string` 一致；命中串重新编码（含尾部 0 终止单元），未命中串按原始 code units 搬运，故解码差异不会污染未命中条目（实测：全未命中时重建产物与原始包逐字节相同）。

4. **不写 BOM（与「UTF-16LE+BOM」字面表述的显式偏离）。** 参照读侧 `SceneStream::get_string` 用 `String::from_utf16_lossy` 直接读字符串表，BOM 会成为 U+FEFF 前缀，破坏 spec C19 场景「译文字符串与 catalog 逐字符一致」；BOM 只在 `gameexe.rs::decode_utf16le_text`（Gameexe 通道）被识别并剥离。故场景字符串本体为 BOM-less UTF-16LE code units，report `encoding="utf-16le"`，读侧保留 BOM 剥离容忍。BOM 属手段，逐字符一致属可验收语义，取后者。

5. **`key.toml` 只复刻能保证一致的字段。** `key`/`key_hex`（16 字节 exe key，仅当 `scn_data_exe_angou_mod != 0` 生效）与 `override_string_encryption = xor|none` 已复刻；`mdl`（参照读侧靠 deflate 长度比较启发式判定 Plain/Xor）**明确拒绝并报错**：跨 deflate 实现可能翻转判定，写侧无法保证与读侧同解，属 ◉ 升级项而非静默降级。

6. **哈希不变量口径。** `hash_tree` 默认跳过 `Scene-loc.pck`（本适配器自有产物），断言的是「原始文件字节不变」，与 00-core `localization_fixtures.GENERATED_OVERRIDES = ('*-loc.*',)` 同口径；`original_unchanged` 仅在该断言通过时为 True。`test_siglus_original_hash_changed_rejected` 用「结构仍可解析、仅字节改变」的篡改证明该守卫确实生效（断言错误文案指向哈希守卫，而非解析失败）。

7. **交叉读探针不经 capability VFS。** 参照树 `crysirror-siglus-vm/src/io_fs.rs` 是挂载式 capability 文件系统（非 `asset/`、`save/` 前缀即 `native path outside client mounts`），故探针用 `std::fs::read` + `ScenePck::load_lazy_from_bytes`，解码材料取自公开入口 `decode_material::apply_defaults`（仍是该 crate 自带的 `SCENE_KEY`，读侧保持独立，不复制常量）。

8. **探针工具链门槛。** 参照树 `Cargo.toml` 声明 `rust-version = "1.95"`，本机 PATH 上的 Homebrew cargo/rustc 为 1.94，直接 `cargo build` 报 `rustc 1.94.0 is not supported`。`run_crossread_siglus.sh` 因此按版本挑选 rustup 工具链，并在构建时前置 `$HOME/.cargo/bin`，否则 `rustup run` 仍会解析回 1.94 的 rustc（实测）。

9. **共享入口集成差异（需 00-core 域补一行）。** 共享入口 `tests/crossread/run_crossread.sh` 的 `crate_for` 目前只登记 `krkr`，`run_crossread.sh siglus <path>` 返回 3。本域脚本 `tests/crossread/run_crossread_siglus.sh <path>` 独立可用；路由建议 `siglus) exec "$ROOT/tests/crossread/run_crossread_siglus.sh" "$2" ;;`。该文件不属本域白名单，未改。
