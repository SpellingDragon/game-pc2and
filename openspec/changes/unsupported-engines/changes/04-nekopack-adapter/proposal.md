# Proposal: 04-nekopack-adapter（NekoPack（推定） adopt 適配器：`.tad` 圖片、`system.dat` 表、遊戲邏輯契約）

> **Ω 裁决（2026-12-05）：本域前提证伪，移出本次范围；目录保留为证据档，⊘ 派发。**
>
> 04.1 探针在规划期由域代理静态完成并经 Ω 复验（四条论断逐条核实 ⊢）：
> 1. **无脚本载体**：包内无 `.nut/.lua/.ks`，仅三个说明 txt；剧情文本以 UTF-16 **硬编码在 `game.exe`**（106 段严格假名判据的真实日文，如「の使用で対象を無力化する薬。」）。
> 2. **引擎身份有反证**：exe 无 `neko`/`squirrel`/`.nut` 特征；PDB 路径 `C:\Users\86187\Desktop\Prison\Release\Prison.pdb`；布局与 GARbro NekoPack（`script/*.nut` + `image/` + 归档）不符。「NekoPack」是 Ω 依 `.tad`+`.hlsl` 的误推定。
> 3. **形态**：`.text` 303 KB 原生码 + 文本内嵌 → 原生逻辑经营 SLG。「VM + 操作码清单」这一 adopt 对象不存在；支持它等于重写整个游戏逻辑（同 CrySirror `CM3D2`/`AmanatsuLocation` 的逻辑移植类），不是适配器。
> 4. **`.tad` 契约已确证（留档备用）**：`<数量> q<字节长> q` + PNG 字节流串联（`pic/bg/1.tad`：`1 q1037735 q` 后接 PNG @12；210 件同形），exe 自述 `[LoadTex2S]`。
>
> 处置：按一级 D6「探针证伪」处理。可逆——如需重启，以「Prison/cabi 逻辑移植」另立变更，本域文档与第 4 条可直接复用。

## 边界与依赖

- 依赖：無（前人成果僅 GARbro NekoPack 歸檔 opener，且經核與本樣本結構不符，見現狀事實 8）。消費既有共享能力而不改其 API：`crysirror_image::{ImageSurface, decode_standard}`、`crysirror_core::vm::{VmAdapter, VmYield}`、`crysirror_runtime::runtime::VmFactory`、共享 Audio（WAV PCM）。
- 被依赖方：05-integration 消費三項——① crate 名 `crysirror-nekopack` 與 `adapter::register`/`adapter::Config`（CrySirror `crysirror-launch` 註冊點）；② 佈局識別判據 `detect::matches`（pc2and `detect_engine` 簽名常量與 CrySirror launch 偵測器同一判據，spec「引擎識別」條款為唯一真源）；③ 引擎 id 字串 `nekopack`。
- 接口面：一級 D2 凍結、本域具體化、不改三符號名——`crysirror_nekopack::{image::decode_tad, data::SystemTable, vm::Machine}`；補充慣例面 `adapter::{NekoPackVm, Config, register}`（CrySirror 適配器接入 `AdapterRegistry` 的既定形態，05 註冊所需）、`layout::mounts`（散裝資源掛載）、`detect::matches`（佈局識別純函數）。
- 禁止事项：不改 `crysirror-mobile` 註冊點、`docs/NATIVE_ADAPTERS.md`（05 域）；不改共享 crate API（`crysirror-{core,runtime,text,image,…}`，F1 diff=∅；確需擴展先提 ADR 0105 由 Ω 裁決）；不執行 `game.exe`（僅靜態分析）；不入庫用戶遊戲數據、漢化組譯文、字體；不越域改 01–03、05 內部實現；不因樣本未觸達而縮減 adopt 契約（✗R29）。

### T 外必要觸碰（一級 D2 未列，提請 Ω 追認；✗R2 隱藏依賴）

| 觸碰面 | 原因（⊢） | 建議歸屬 |
|---|---|---|
| 根 `Cargo.toml` `[workspace] members` 加 `"crates/crysirror-nekopack"` | 工作區 members 為逐一列舉式非 glob；倉外實測：未列時 `cargo test -p crysirror-nekopack` → `package ID specification … did not match any packages`，`--manifest-path` → `believes it's in a workspace when it's not`。上游 PR 須自洽可編譯（D4） | 本域 04.2 葉同提交帶一行；02/03 同理，合併衝突機械可解 |
| `tools/native_api_inventory.py`（加 nekopack 分支）與其生成的 `docs/native-api/README.md` 索引行 | 生成器硬編碼引擎清單並重寫索引；無 CI 強制（`.github/` 無引用）。三域同改一檔 → T 相交 | 05 接線域（Ω 單寫，一次加三引擎）；本域提供 crate 內 inventory 真源表與手寫 `docs/native-api/nekopack.md` |

現狀事實（2026-12-05；✅ 實測確認 / ⚠️ 提及未確認 / ❓ 推斷）：

1. ✅ 遊戲根 `~/Downloads/cabi-被隔离的人们-解压/M/07/`：`game.exe`（PE32 GUI i386，926,720 B）、`Gam.e.ini`（內容為被替換的廣告文本，非真實配置）、`ffmpezg.ini`（廣告文本）、`Shaders/{PixelShader.hlsl 400 B, VertexShader.hlsl 838 B}`、`pic/`、`sound/{bgm,se,voice}`、`system/system.dat`（1,044 B）。全目錄 895 檔、1.9 GB；擴展名：674 `.wav`、210 `.tad`、4 `.ini`、3 `.txt`、2 `.hlsl`、1 `.exe`、1 `.dat`。**無歸檔容器**，資源散裝。
2. ✅ 下載包為**漢化整合包**（`游玩前说明.txt` 署名「甜族星人」2026-11-06，自述為漢化 SLG；exe 含 `SimHei`、`zh-cn` 字串與漢化組注入的 `.trstr` 節）。結論基於漢化版樣本；原版是否同構 ❓。
3. ✅ `.tad` 契約（規劃期靜態複核 ⊢，210/210）：ASCII 文字頭 `<Num> q<size_1> q<size_2> … q<size_Num> q`（token 單空格分隔，末 `q` 後無空格）+ `Num` 個標準 PNG 串聯；`頭長 + Σsize == 檔長` 零違例；段總數 7,727，段魔數 100% PNG；每檔 1–233 段（1 段 48 檔、2 段 32、6 段 22、75 段 37…）；尺寸 303 種，`(1280,720)`×357、`(275,695)`×480、`(80,80)`×168。分佈：`pic/` 6、`pic/bg` 5、`pic/hframe` 159、`pic/icon` 12、`pic/menu` 11、`pic/unit` 17。**引擎自述同一契約**：exe 內 UTF-16 除錯字串 `[LoadTex2S] Header parse failed (expect ' q' after Num).`、`[LoadTex2S] No entries.`、`[SetTex2S] missing q after size.`、`[SetTex2S] PNG sig mismatch.`、`[SetTex2S] idx OOR`。
4. ✅ `system/system.dat` = 小端 u32 × 261（整除無餘），值域 {0,1}，前 5 項為 0、後 256 項為 1。exe 引用 `system\system.dat` 與 `system\save.dat`（後者包內不存在，運行時生成）。各索引語義 ❓（04.1 標定）。
5. ✅ exe 節表：`.text` 303,763、`.rdata` 184,934、`.data` vsize 201,676,312（raw 268,800）、`.rsrc` 104,456、`.reloc` 51,472、`.trstr` 3,504。PDB 路徑 `C:\Users\86187\Desktop\Prison\Release\Prison.pdb`；UTF-16 `Prison`、`DATA  %d  -AUTOSAVE-`。技術棧：`D3D11CreateDeviceAndSwapChain`、`D3DCompileFromFile`、`D3DCOMPILER_47.dll`、`d2d1.dll`、`DWriteCreateFactory`、`XAudio2Create`、`xaudio2_9.dll`。樣本 SHA-256 `9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67`。
6. ✅ **資源定址與文本嵌於 exe**：`.rdata` 含 UTF-16LE 逐檔路徑表 `pic\bg\1.tad`…`pic\hframe\150.tad`…（`pic\` 209 條，210 檔中差 1 檔未顯式列出 ❓）、`Shaders\PixelShader.hlsl`、`Shaders\VertexShader.hlsl`；格式串 `sound\bgm\%d.wav`、`sound\se\%d.wav`、`sound\voice\%d.wav`（674 個 wav 皆整數命名：13/26/635）；UI 格式串 `DAY   %d`、`Pt  x%d    ->   %d`、` %d%%`、`%d/3`、`%d.%dK`；含假名 UTF-16 文本串約 218 條（NUL 分隔法上限，含誤報 ❓）。`.trstr` 節 = 簡體譯文 120 條（1,455 字）。包內無其他腳本載體：`.tad` 純 PNG、wav 674 檔皆 RIFF PCM（format tag 1）且 RIFF 長度 = 檔長、`system.dat` 1 KB。
7. ✅ `game.exe` 字符串未命中 Lua/.NET/Squirrel/`.nut`/`NEKO`/`image/`/`start.bin`/cp932。
8. ✅ 前人成果：GARbro `ArcFormats/Nekopack/{ArcNEKO.cs, ArcNEKO2.cs, ArcNEKO3.cs}` 為 `NEKO`（`0x4F4B454E`）簽名歸檔 opener，其已知目錄 `image/{actor,back,mask,visual,face…}`、`sound/{bgm,env,se,bgv}`、`voice`、`script`、`system`，腳本類型 `txt`/`nut`（Squirrel）。**與本樣本不符**（無歸檔、`pic/` 非 `image/`、無 `script/`、無 Squirrel 特徵）。GARbro 無 `.tad` 圖片解碼器；VNTranslationTools `Scripts/` 無 NekoPack。
9. ✅ CrySirror 倉內：adopt 先例 `crysirror-cm3d2`（「the game's C# logic is ported here」）、`crysirror-amanatsu`（「game logic is ported from the original program」）——adopt 模式容許「原程序邏輯移植」形態；適配器接入形態 = `adapter.rs` 內 `impl VmAdapter` + `impl VmFactory` + `pub fn register(registry: &mut AdapterRegistry)`；真實註冊/偵測點在 `crates/crysirror-launch/{Cargo.toml, src/core.rs, src/detect.rs, src/detect/<engine>.rs}` 與 `crates/crysirror-desktop/Cargo.toml`；`crates/crysirror-mobile/src/lib.rs` 僅調 `embedded::probe`。

## 目标

1. 引擎識別落在可觀測佈局上而非引擎名上（`.tad` q-容器 ∧ `Shaders/*.hlsl` ∧ `system/system.dat` ∧ 無歸檔），本域提供判據真源 `detect::matches`，05 據此接線（溯源 S1「梳理一下目前download下还不支持的游戏引擎有哪些」）。
2. `.tad` 圖片解碼與 `system.dat` 表讀取成為可獨立交付的格式層（溯源 S2「评估支持难度」——格式層難度已由靜態複核降為低）。
3. 遊戲邏輯契約：以 `vm::Machine` 承載原生操作全量清單，未知操作可見失敗；對象形態（exe 內嵌命令表 vs 純原生控制流）由 04.1 探針裁決，契約不縮減（溯源 S4「完整 adopt 契约」）。
4. 能力提取：PNG 解碼、文字、音頻、存儲一律走 CrySirror 共享 API，適配器只留原生佈局與策略（溯源 S4）。
5. crate README 記錄 adopt 模式、平台矩陣與編譯/行為驗證的分開陳述；文檔契約 `docs/native-api/nekopack.md`（溯源 S6「独立提交PR给crysirror原仓库」的前置）。
6. 探針先行：引擎身份、腳本載體、規模量化在 W0 首葉回答，證偽即停回報 ◉，不由 Ω 單方縮減契約（溯源 S3「并行分头做」+ 一級 D6）。
