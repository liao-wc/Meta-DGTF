# App V2.16.663

## 修复：人类签署「待签署产物库」里的产物点不开

### 现象

进入「人类签署」→「待签署库」，点击库里任一产物条目，详情打不开、没有反应。

### 根因

`dgtf_app/static/app.js` 的 `[data-sig-action]` 派发器里：

```js
else if (a === 'select') selectSignoff(b.getAttribute('data-run-id') || '');
```

但 `function selectSignoff` 在 2.16.606 的孤儿函数清理（`023e01584`）中被误删
——它只由字符串动态调用，静态 `app.js` 全文 `\bNAME\b` 只出现 1 次 ⇒ 被判成
「定义了没人调」。同批被误删的 `openSignoffLib` 已于 2.16.612 补回，
`selectSignoff` 一直漏着；点击时直接 `ReferenceError: selectSignoff is not defined`。

`scripts/browser_e2e_check.py` 只覆盖了「已签署库」条目的 `[data-sig-action="signed"]`，
没覆盖待签署条目，所以这个故障在浏览器端到端检查里没暴露。

### 修复

- 按 2.16.606 前的实现补回 `selectSignoff(id)`（待签署详情 + 签署表单 +
  硬件密钥操作，最终调用 `renderSignoff()`）。
- `scripts/test_signoff_app.py` 新增**派发表判据**：解析 `[data-sig-action]`
  派发块，断言所有 `a === '...'` 分支调用的函数在 `app.js` 中都有定义，
  并自带删除 `selectSignoff` 的变异体自检。
- `APP_VERSION = "2.16.663"`；`index.html` 四处缓存串换为 `2.16.663-release`
  （已开页面自动重载，避免吃旧缓存）。

### 验证

- `scripts/test_signoff_app.py` 通过（含 20+ 派发目标与变异体自检）；
- `node --check dgtf_app/static/app.js` 通过；
- `fast_gate.py` 全绿。

### 说明

本版只修 UI 打不开；历史待签署记录 `20261226_051155`（"水的沸点是多少摄氏度"）
的 `answer_excerpt` 仍是 V2.4.19 真跑失败时的 `ledger_fallback` 过程读数，
不是 100 摄氏度结论。V2.4.20 已修复 `answer_at_stop` 的本地 `json_schema`
必填字段，后续真跑不会再产生空答案；该历史记录是否清理由用户决定。
