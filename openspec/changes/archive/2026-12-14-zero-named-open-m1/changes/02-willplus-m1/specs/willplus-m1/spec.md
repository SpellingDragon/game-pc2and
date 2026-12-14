# Spec: willplus-m1

## Requirements

### Requirement: WillPlus 图层文本样式与属性组可见语义闭环 [C7]

`crysirror-willplus` MUST 接通 `lua_Layers:add` 文本样式多参形式、`0x42` 图层属性记录与 `0x46` 图层属性组 10/11 的可见渲染语义，MUST NOT 仅保留字段或以 `is not connected` 拒绝合法多参调用。

#### Scenario: lua_Layers:add 文本样式多参成功应用

- Given Lua 脚本调用 `lua_Layers:add` 传入文本样式参数
- When `layers.rs` 处理该调用
- Then 图层记录样式属性并反映到渲染帧，不触发 `is not connected` 错误

#### Scenario: 0x42 与 0x46 组 10/11 产出可见属性变化

- Given WS2 脚本执行 `0x42` 或 `0x46`（组 10/11）指令
- When VM 刷新帧状态
- Then 图层可见渲染参数发生变化且单测断言通过

### Requirement: WillPlus 运算符与 0x1B 系统屏全覆盖 [C8]

`crysirror-willplus` MUST 补齐 WS2 `0x01` 全部原生比较运算符、`0x09` 全部原生变量算术/赋值运算符与 `0x1B` 全部原生系统屏分派，对非法/越界编码 MUST 显式返回具名错误。

#### Scenario: 0x01/0x09 扩展运算符与 0x1B 系统屏正常执行

- Given 合成 WS2 脚本依次执行扩展比较、算术赋值与系统屏打开指令
- When VM 步进执行
- Then 分支跳转、变量值与系统屏切换状态均符合原生语义

### Requirement: WillPlus 天气指令实证化与 0 Partial 文档闭环 [C9]

`crysirror-willplus` MUST 为 `0x56`/`0x5C` 建立原生语义实证与可见渲染输出，且 `docs/native-api/willplus.md` 的 `Partial` 计数 MUST 归 0。

#### Scenario: 门禁检验 WillPlus 文档与源码零 Partial

- Given `02.1`–`02.3` 全部合入
- When 运行 `tests/test_zero_open_gate.py` 中 WillPlus 门禁测试
- Then `willplus.md` `Partial` 数为 0 且 8 项对应回归测试全绿
