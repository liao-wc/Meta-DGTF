# Meta-DGTF App V2.16.625

## 修的是什么

**签署库「已签署」tab 点了没反应，96 条已签署记录一条都显示不出来。**

browser e2e 判据报 `signed row missing` 就是这个现象，但它挂在"找不到签署行"，
真因在上一层——`_signoffView` 永远停在 `'pending'`。

## 根因

2.16.606「删 67 个孤儿函数」把 `openSignoffLib(kind)` 一起删了。

它是被 `index.html` 的两个按钮经**字符串**调用的：

```html
<button id="signoff-tab-pending" data-sig-action="lib-pending">待签署库（…）</button>
<button id="signoff-tab-signed"  data-sig-action="lib-signed">已签署库（…）</button>
```

孤儿扫描只认源码里的直接引用，字符串 `'lib-signed'` 它看不见 ⇒ 判成没人用就删了。
而 app.js 里的事件分发**仍在调用** `openSignoffLib(...)`，运行时 ReferenceError，
点击静默失败。

这与 `toggleSaViz`、`_extCardsHtml`/`_extEditorHtml` 是同一类事故：
**判定"孤儿"的扫描器看不见动态调用**，删了才知道那是入口。

## 实测证据

在无头 Edge 里直接读状态：

| 状态 | `_signoffData.signed` | `_signoffView` | `[data-sig-action="signed"]` |
|---|---|---|---|
| 点 tab 后（修前） | 96 | `pending` | **0** |
| 手动设 view 再渲染 | 96 | `signed` | **96** |

数据一直在，纯粹是视图切换入口没了。

## 顺带修的两处

1. **`_extCardsHtml` / `_extEditorHtml` / `_extBool` 补回**（同一次误删）：
   `external_validation_app` 判据要的 `data-ext-action="edit"` 编辑入口。
   事件处理 `a==='edit' → openExternalEditor` 全在，只差这两个渲染函数。
2. **`hybrid_chain_watchdog.py` 弹窗根治**：
   - 8080 那条写的是 `ENV_PY`（python.exe），同文件 forge/lodedb 都用的 `RUN_PY`（pythonw），漏了这一处
   - 子进程标志 `CREATE_NO_WINDOW | DETACHED_PROCESS` 语义冲突，Win11 默认终端会开出 Windows Terminal 窗口
   - 改为 `RUN_PY` + 只留 `CREATE_NO_WINDOW`

## 缓存串

`app.js?v=2.16.624-release` → `2.16.625-release`（index.html 4 处）。
不换的话浏览器继续吃旧 app.js，等于没修。

## 判据

- `gate_browser_e2e.py`：**退出码 0**，全部步骤 ok，`error: ""`
- `test_browser_e2e_evidence.py`：TOTAL 0 FAIL
- `test_external_validation_app.py`：TOTAL 0 FAIL
