# Design: 04-nekopack-adapter

符號見 SKILL §〇。本文件 ≡ 域級靜態決策；✅ 實測確認 / ⚠️ 提及未確認 / ❓ 推斷。所有「原生契約」以 `game.exe`（SHA-256 `9c5f86d6…da67`，漢化版樣本）的靜態證據為據；原版是否同構 ❓，由 04.1 標注。

## 技术要点

### crate 佈局（T = `crates/crysirror-nekopack/**`；仿 `crysirror-willplus` 形態）

```
crates/crysirror-nekopack/
  Cargo.toml              # version/edition/rust-version 取 workspace；#![forbid(unsafe_code)]
  LICENSE                 # MIT（CrySirror contributors）
  README.md               # Mode: adopt；entry points / native profile / mounts / writable ns / encoding / limitations / 平台矩陣
  SOURCE.json             # 樣本二進位身份與分析方法（仿 crysirror-circus）
  src/lib.rs              # pub mod adapter, data, detect, image, layout, vm; mod tables
  src/image.rs            # decode_tad / parse_tad_header / TadAtlas / TadError
  src/data.rs             # SystemTable
  src/layout.rs           # 散裝資源掛載與原生路徑正規化
  src/detect.rs           # matches（佈局識別純函數，判據真源）
  src/vm.rs               # Machine（原生操作全量清單的執行者）
  src/tables.rs           # inventory 真源：操作/命令靜態表
  src/adapter.rs          # NekoPackVm（impl VmAdapter）、Config、Factory（impl VmFactory）、register
  examples/tad_census.rs  # 可復跑普查（仿 examples/ws2_census.rs）
  tests/{image,data,machine,adapter}.rs   # 整合測試（只用 pub API；閉包錨宿主）
```

依賴：`crysirror-core`、`crysirror-image`、`crysirror-runtime`、`crysirror-resource`、`anyhow`、`serde`/`serde_json`（均 `.workspace = true`，不改其 API）。

### 模塊：image tad（`.tad` = 引擎自述 `Tex2S`）

- 數據形態（✅ 210/210 守恆）：ASCII 文字頭 `<Num> q<size_1> q<size_2> … q<size_Num> q`——`Num` 十進位、token 單空格分隔、末 `q` 後**無空格**直接接段數據；其後 `Num` 個標準 PNG 串聯；不變量 `頭長 + Σsize == 檔長`。段數 1–233；尺寸不要求一致。
- 簽名（接口常數）：

```rust
pub enum TadError { BadHeader, NoEntries, MissingQAfterSize, PngSignatureMismatch, LengthMismatch }
pub struct TadAtlas { /* frames */ }
pub fn parse_tad_header(bytes: &[u8]) -> Result<Vec<(usize, usize)>>;   // (offset, size) 僅解析頭，不解 PNG
pub fn decode_tad(bytes: &[u8]) -> Result<TadAtlas>;                     // 逐段 crysirror_image::decode_standard
impl TadAtlas { pub fn len(&self) -> usize; pub fn frame(&self, idx: usize) -> Result<&ImageSurface>; }  // idx 越界 → Err（原生 `idx OOR`）
```

- 錯誤分支與引擎除錯字串一一對應（原生失敗路徑保真）：頭非 `Num`/缺 ` q` → `BadHeader`（`[LoadTex2S] Header parse failed (expect ' q' after Num).`）；`Num == 0` → `NoEntries`；size 後缺 `q` → `MissingQAfterSize`；段首非 PNG 魔數 → `PngSignatureMismatch`；`頭長 + Σsize ≠ 檔長` 或段越界 → `LengthMismatch`。任何分支不得回傳部分結果。
- 映射共享能力：PNG 解碼 = `crysirror_image::decode_standard`（既有，含 64 MiB 與 8192² 上限）；`.tad` 容器解析是原生資源策略，留在適配器。
- 資源上限（□ 不變量）：單檔 ≤ 64 MiB（樣本最大 `stand.tad` 7,653,282 B）、段數 ≤ 4096（樣本最大 233）；超限 → `LengthMismatch` 類可見失敗，⊘ 靜默截斷。

### 模塊：data system.dat

- 數據形態（✅）：小端 u32 × 261（1,044 B，整除無餘）；樣本值域 {0,1}，前 5 項 0、後 256 項 1。值域是樣本事實不是契約——解讀保留原始 u32（數據原樣透傳）。各索引語義 ❓：04.1 以 exe 引用點標定，未標定者記 `unknown`，⊘ 猜測命名。
- 簽名：

```rust
pub struct SystemTable { /* entries: Vec<u32> */ }
impl SystemTable {
    pub fn load(bytes: &[u8]) -> Result<SystemTable>;   // len % 4 != 0 → Err(Truncated)；len == 0 → Err(Empty)
    pub fn get(&self, index: usize) -> Option<u32>;
    pub fn len(&self) -> usize;
    pub fn as_slice(&self) -> &[u32];
}
```

- 寫回：本域只讀。exe 另引用 `system\save.dat`（運行時生成）——原生存檔契約屬 `vm.rs` 的存檔策略，寫入只落 client Save 命名空間，遊戲目錄唯讀。

### 模塊：散裝資源掛載與佈局識別（layout / detect）

- 無歸檔：不產生 `ArchiveMount`；遊戲根即唯讀資源根。原生路徑以 `\` 分隔且硬編碼於 exe（`pic\bg\1.tad` 209 條、`Shaders\PixelShader.hlsl`、`Shaders\VertexShader.hlsl`）；wav 由格式串定址 `sound\bgm\%d.wav` / `sound\se\%d.wav` / `sound\voice\%d.wav`（整數命名 13/26/635）。`layout::normalize("pic\\bg\\1.tad") == "pic/bg/1.tad"`；`layout::wav(Voice, 12) == "sound/voice/12.wav"`。可寫命名空間：`system/save.dat` → client Save mount。
- 佈局識別（判據真源，05 兩處消費）：

```rust
pub struct LayoutFeatures { pub has_q_container_tad: bool, pub has_hlsl_shaders: bool, pub has_system_dat: bool, pub has_archive_container: bool }
pub fn matches(f: LayoutFeatures) -> bool;   // f.has_q_container_tad ∧ f.has_hlsl_shaders ∧ f.has_system_dat ∧ ¬f.has_archive_container
```

  `has_q_container_tad` 由「至少一個 `.tad` 通過 `parse_tad_header`」得出（副檔名不足以唯一識別）；`has_archive_container` 由調用方按其歸檔簽名表判定。引擎名不是判據。

### 模塊：script vm（對象形態由 04.1 裁決；契約不縮減）

- 事實（✅）：包內無外部腳本載體——`.tad` 純 PNG 容器、674 wav 皆 RIFF PCM 且 RIFF 長度 = 檔長、`system.dat` 1 KB、exe 無 Lua/.NET/Squirrel/`.nut` 特徵；資源路徑表、格式串與 UTF-16LE 文本嵌於 `.rdata`；`.text` 303,763 B 原生 x86；UI 格式串（`DAY   %d`、`Pt  x%d`、`DATA  %d  -AUTOSAVE-`）表明是經營 SLG 而非線性 VN。一級所設「腳本格式契約」無位元碼可解。
- 對象形態二分支，04.1 以靜態證據二擇一寫入 `docs/native-api/nekopack.md`：
  - **A 內嵌命令表驅動**：exe `.rdata`/`.data` 內有結構化命令/文本表由原生循環解釋 → 本域記下表的偏移與長度契約（入 `tables.rs` 與 `SOURCE.json`），`Machine` 實現該循環的全量操作清單。
  - **B 純原生控制流**：邏輯散於函數、無可抽之表 → `Machine` = 逐函數移植的遊戲邏輯（倉內先例：`crysirror-cm3d2`「C# logic is ported here」、`crysirror-amanatsu`）；「操作清單」= 原生遊戲命令面（場景/回合/事件/存檔/UI 狀態機），每項一行 inventory。
- 二分支共同不變量（□）：`VmAdapter` 形態不變；inventory 表列「原生操作/命令 ID · 用途 · 來源（偏移或函數地址）· 對應 CrySirror API · 已連接行為 · 缺口」，分母未知即顯式記 unknown；未實現項 → `Error::Unsupported` 可見失敗並帶操作 ID 與 PC 診斷，⊘ 空處理器冒充、⊘ 靜默忽略；`snapshot`/`restore` 在原生存檔契約完成並驗證前回 `Err(Error::Unsupported("nekopack snapshot"))`（與 willplus 同形）。
- 簽名：

```rust
pub struct Config { /* 根掛載名、畫布（候選 1280×720 ❓）、入口 */ }
impl Config { pub fn validate(&self) -> Result<()>; }
pub struct Machine { /* state */ }
impl Machine {
    pub fn new(client: ClientId, config: Config) -> Result<Machine>;    // 內部調 decode_tad 與 SystemTable::load
    pub fn step(&mut self, host: &mut dyn HostServices, input: InputFrame, budget: u32) -> Result<VmYield>;
}
```

- 規模閘：04.1 回報「操作清單分母」與 `.text` 函數數；超出單次變更規模 → 一級 D6 拆分（歸檔層 PR + 邏輯層後續變更），由 Ω 回報用戶裁定，本域 ⊘ 自行縮減。
- 分析紀律：僅靜態（IDA/Ghidra），記錄二進位摘要；⊘ 執行 `game.exe`（ENGINE_ONBOARDING 授權邊界）。

### 映射到 CrySirror 共享能力

| 原生面 | 共享能力（既有，不改 API） | 適配器保留 |
|---|---|---|
| PNG 段解碼 | `crysirror_image::decode_standard` → `ImageSurface` | — |
| 2D 貼圖：PS `color * Texture.Sample`；VS 直通（3D 投影與熱/冷調變為死代碼 ✅） | 共享 Image/Layer 合成（頂點色 × 紋理） | 無（不移植 HLSL，不改 `crysirror-shaders`） |
| 文字（`d2d1`/DirectWrite） | 共享 GlyphRun/Text | 文本為 UTF-16LE（非 CP932）的編碼策略 |
| 音頻（XAudio2，WAV PCM tag 1） | 共享 Audio 解碼/混音/通道 | `sound\{bgm,se,voice}\%d.wav` 定址 |
| 存檔 `system\save.dat` | 共享 Storage，client Save 命名空間 | 原生存檔格式契約（❓待 04.1） |
| 系統表 `system\system.dat` | 共享 Storage 讀 | `data.rs` 解析 |
| 窗口/事件/設備 | CrySirror host | — |

### 文檔契約與驗證口徑

- `docs/native-api/nekopack.md`（仿 willplus 手寫區）：`Mode: adopt`；`## ABI and host contract`；原生面↔服務表；偵測描述；未列者可見失敗；Source/provenance；`## Evidence`；`## 可行性裁决`。無生成區（生成器接入歸 05）。
- README：模式、入口、native profile、mounts、可寫命名空間、編碼策略、限制、平台矩陣（每格四態：`not connected` / `source implemented` / `release compiled` / `behavior observed`）。
- 編譯驗證與行為驗證分開陳述：編譯 = `cargo check/test --release -p crysirror-nekopack`（合成 fixture 入庫）；行為 = `crysirror play "$game_dir" --headless --no-audio --data-dir … --input-track … --frames … --capture …`（用戶副本，不入庫）；真實遊戲路徑測試三態門 `NEKOPACK_GAME_DIR`（無門 Skip / 有門缺檔 Fatal / 門開非空轉）。
- 非空轉 ⊢：`cargo test … 2>&1 | grep -E 'test result: ok\. [1-9][0-9]* passed'`。

## 决策

| 决策点 | 选择 | 理由 | 替代方案及未采用原因 |
|---|---|---|---|
| 引擎身份「NekoPack」 | 04.1 首項裁決；文檔一律標「NekoPack（推定）」 | 一手反證已在檔：exe 無 `NEKO`/Squirrel 特徵，佈局與 GARbro NekoPack（`image/`、`script/*.nut`、`NEKO` 歸檔）不符 | 按名直接推進：名實不符成長期負債；自造新引擎名：不自造概念。若證偽，crate 改名屬一級 D 表變更，由 Ω 裁決 |
| `.tad` 解碼落點 | 適配器內 `image.rs`，段解碼復用 `decode_standard` | 容器解析是原生資源策略；PNG 是通用機制已共享 | 提升至 `crysirror-image`：D4 凍結共享 crate，且單使用方不抽象（第二使用方出現再提 ADR） |
| `.tad` 回傳形態 | `TadAtlas` + `frame(idx)` | `idx OOR` 是原生錯誤路徑，須由擁有者判定 | 裸 `Vec<ImageSurface>`：越界判定散落調用方 |
| PNG 解碼器 | `crysirror_image::decode_standard` | 唯一來源，帶既有上限 | 自帶 `png` crate：第二套通用機制，違 adopt「不私有通用算法」 |
| `system.dat` 值表示 | 原始 u32 透傳 | 樣本值域 {0,1} 非契約 | 布爾化：注入編造語義 |
| 腳本 VM 對象 | 04.1 裁決 A/B；`Machine` + inventory 契約不縮減 | 包內無位元碼可解 ⊢；倉內有「原程序邏輯移植」先例 | 按一級假設寫位元碼解釋器：無對象；縮減為樣本子集：✗R29 |
| 快照/恢復 | 契約完成並驗證前回 `Unsupported` | 原生槽位位元組 ≠ 框架快照，須分離策略 | 直接序列化內部狀態：以未驗證快照冒充 |
| 工作區 members | 04.2 同提交帶根 `Cargo.toml` 一行（T 外，待 Ω 追認） | 列舉式非 glob；實測未列則 `-p` 無法解析；上游 PR 須自洽 | crate 自帶空 `[workspace]`：失 workspace 繼承與 first-class 地位 |
| 生成器與索引接入 | 歸 05 單寫 | 三域同改 `tools/native_api_inventory.py` → T 相交；無 CI 強制 | 本域改 `tools/`：破 D2 零相交 |
| 測試資料 | 合成 fixture 入庫；真實遊戲三態門 | 禁分發用戶數據 | 真實資產入庫：違 agents.md |
| 文本編碼 | UTF-16LE | exe 路徑/文本皆 UTF-16 ⊢，無 cp932 特徵 | CP932：無證據 |
| 著色器 | 不移植，映射共享合成 | PS = 頂點色 × 紋理；VS 調變被後續賦值覆蓋（死代碼） | HLSL→WGSL：共享層已涵蓋，徒增 `crysirror-shaders` 改動 |
| 真實註冊點 | 不在本域；05 須改 `crysirror-launch` 與 `crysirror-desktop/Cargo.toml` | `crysirror-mobile/src/lib.rs` 僅調 `embedded::probe` ⊢ | 沿一級 D2 字面只改 mobile：註冊不生效 |

## 三锚（冻结）

測試宿主 `crates/crysirror-nekopack/tests/{image,data,machine,adapter}.rs`；命令於 CrySirror 倉根執行（⇥ 根 `Cargo.toml` members 已登記）。

- α⁺（正锚）：`nekopack_machine_reaches_title_screen`（`tests/machine.rs`：合成 fixture 經 `Machine::new` → `step` 至標題層發布）—— 验证：`cargo test -p crysirror-nekopack --release nekopack_machine_reaches_title_screen 2>&1 | grep -E 'test result: ok\. [1-9][0-9]* passed'`
- α⁻（负锚）：`nekopack_tad_rejects_missing_q_after_size`、`nekopack_tad_rejects_png_signature_mismatch`、`nekopack_tad_rejects_length_mismatch`、`nekopack_system_table_rejects_truncated`、`nekopack_unknown_operation_fails_visibly`、`nekopack_detect_rejects_archive_layout`、`nekopack_factory_rejects_invalid_config` —— 验证：`cargo test -p crysirror-nekopack --release nekopack_tad_rejects nekopack_system_table_rejects_truncated nekopack_unknown_operation_fails_visibly nekopack_detect_rejects_archive_layout nekopack_factory_rejects_invalid_config 2>&1 | grep -E 'test result: ok\. [1-9][0-9]* passed'`
- αᶜ（消费者锚）：`adapter::register` → `Factory::create` → `Machine::new` → `image::decode_tad` / `data::SystemTable::load` 的生產路徑調用 ⊢ —— 验证：`grep -n "decode_tad\|SystemTable::load\|Machine::new" crates/crysirror-nekopack/src/vm.rs crates/crysirror-nekopack/src/adapter.rs`（05 域的 launch detect 與 pc2and 消費不在本域 αᶜ）
