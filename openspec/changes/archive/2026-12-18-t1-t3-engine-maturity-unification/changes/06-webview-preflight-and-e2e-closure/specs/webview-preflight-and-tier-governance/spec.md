# webview-preflight-and-tier-governance：06-webview-preflight-and-e2e-closure

#### Scenario: 禁止 NW.js 误落 run_rpgm_preflight，禁止静默放行含原生 Node/二进制插件的 NW.js/Electron 包 [C11]
- 当 对 NW.js 与 Electron（含标准单 app.asar 及含 .node/FFI 依赖夹具）执行预检与原生插件扫描
- 则 nwjs 强制走 generic preflight；含 .node/node-gyp/ffi-napi/greenworks/steamworks 或非系统 .so/.dylib 时在 studio_inspect/dry-run/构建前具名阻断

#### Scenario: CLI/Studio 显式公开权威引擎支持分层（Tier 1/2/3 与 L0 边界）、pc2android 原生插件阻断集成与 WebView 统一交付门禁 [C12]
- 当 调用 --list-engines、studio_inspect/preflight 原生插件阻断集成与 RMMV/RMMZ/Electron 统一交付门禁测试
- 则 显式返回 Tier 1/2/3 与 L0 边界且不把透传引擎混入生产级；pc2android 预检/探测实阻断原生插件；RMMV/RMMZ/Electron 过统一资源与门禁校验
