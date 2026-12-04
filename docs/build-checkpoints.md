# 构建阶段断点（stage checkpoints）

一次失败的打包不该从头再来。翻译缓存只解决文本，不解决构建；阶段断点记录“哪些阶段已经完成且产物仍在”，在失败或中断后从第一处缺失处继续。

## 身份模型

- 一次真实运行（非 dry-run）对应一个状态文件：`<输出目录>/.pc2android-state.json`。
- 运行身份 = **游戏目录** + **游戏树指纹** + **重建相关选项指纹**：
  - 游戏树指纹 = 排序后的相对路径 + 文件大小 + `mtime_ns` 的 SHA-256（只读元数据，不读内容）；
  - 选项指纹 = `vars(args)` 去掉不影响产物的开关（`out`、`source`、`dry_run`、`keep_work`、`fresh`、`export_workbook`、`preflight`、`browser`），再加入引擎补充（如 CrySirror 的 `abi`），稳定 JSON 序列化后 SHA-256。
- 身份任一不同 → 冷启动：丢弃记录、删除工作目录。

## 阶段与产物

| 流水线 | 阶段（线性顺序） | 记录产物 |
|---|---|---|
| WebView（RPG Maker / NW.js / Electron） | `prepare`（复制、工程脚手架、清单、作弊） → `translate`（对照表/模型、字体） → `build`（Gradle） | 暂存 `assets` 目录 + `AndroidManifest.xml`；APK |
| CrySirror | `native`（cargo-ndk） → `project`（模板、暂存与翻译、许可） → `apk`（Gradle） | `jniLibs/<abi>/*.so`；`local.properties` + 暂存游戏标记；APK |
| 两者 | `verify`（签名/对齐/CRC/结构） | 不参与断点，每次必跑 |

`--crysirror-skip-native` 时顺序为 `project → apk`。

## 状态结构

```json
{
  "schema": 1,
  "source": "/games/mygame",
  "tree": "<游戏树指纹>",
  "options": "<选项指纹>",
  "stages": [
    {"name": "prepare", "done": true, "fingerprint": "<阶段指纹>",
     "artifacts": [{"path": ".../assets", "size": null},
                   {"path": ".../AndroidManifest.xml", "size": 1234}]}
  ]
}
```

## 跳过判定（`can_skip`）

1. **前序全部有效**：该阶段之前的每个阶段在记录中存在、`done` 且产物有效；
2. **本阶段有效且指纹一致**；
3. **产物集合一致**：记录中的产物路径集合等于本次期望，且每个产物存在、文件大小等于记录值（目录只查存在）。

任一不满足即重跑。`complete()` 写入记录时**只保留前序阶段**并截断其后所有阶段——前序一重跑，后序全部作废，断点永远不会站在半新半旧的树上。

```mermaid
flowchart TD
    S["运行开始"] --> O["读取 .pc2android-state.json"]
    O --> I{"source / tree / options 一致？"}
    I -->|"否"| C["清空记录，删除工作目录（冷启动）"]
    I -->|"是"| K{"前序阶段全部有效？"}
    K -->|"否"| R["从首个缺失/失效阶段重跑"]
    K -->|"是"| N{"本阶段有效且指纹一致？"}
    N -->|"是"| SKIP["[checkpoint] 跳过"]
    N -->|"否"| RUN["执行阶段"]
    RUN --> W["complete：原子写记录（截断后序）"]
    SKIP --> NEXT["下一阶段"]
    W --> NEXT
```

## 写入与失败语义

- 每完成一个阶段立即原子写状态（`.tmp` + `os.replace`）；进程崩溃最多丢掉当前阶段。
- 阶段失败即停：已记录阶段保留，工作目录保留；下一次同身份运行从第一处缺失/失效阶段继续。
- 成功且未用 `--keep-work`：删除工作目录与状态文件（下一次冷启动）；用 `--keep-work`：两者保留，下一次运行可跳过全部阶段并重新导出 APK。
- APK 以**复制**而非移动写入最终位置，否则断点产物会被搬走、`build` 阶段永远失效。
- CrySirror 的 `native` 阶段指纹额外包含补丁后的 `crates/**` 树、`Cargo.toml`/`Cargo.lock` 与 rust 工具链；补丁或工具链一变即重建原生库。

## 三个典型时序

| 场景 | 行为 |
|---|---|
| 首次构建在 Gradle 失败 | 记录 `prepare`、`translate`；重跑跳过两者，只重做 `build` 及其后 |
| 构建成功后改了游戏文件 | 游戏树指纹变化 → 冷启动，全部重跑 |
| 同参数再次运行（`--keep-work` 保留工作目录） | `prepare`/`translate`/`build` 全部跳过，`verify` 重跑并重新导出 APK |

## 与 TiMiHOK 状态位图的差异

| 维度 | TiMiHOK | 本实现 |
|---|---|---|
| 断点身份 | 运行目录 + 布尔状态位 + 业务数据自动落盘 | 游戏树与选项的**内容指纹**；不落业务数据，改为校验产物 |
| 后序失效 | 状态各自记录 | 前序重跑即截断后序 |
| 跨天尾巴 | `last_*` 状态回收昨日 pending | 不涉及（无人工审校平台） |
| 重来开关 | `--fresh` / `--batch` | `--fresh` |

## 边界

- **mtime 敏感**：复制游戏目录会改变 `mtime_ns` → 冷启动。方向是安全的（宁可重跑）。
- 产物只比对大小，不比对内容哈希；APK 由 `verify` 再做签名、对齐、CRC 与结构检查。
- dry-run 不读写状态，每次重新暂存。
- 状态文件位于输出目录；删除它即冷启动。
