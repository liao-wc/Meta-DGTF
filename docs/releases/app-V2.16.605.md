# Meta-DGTF App V2.16.605

## 内容

死 DOM 引用历史债减债（137 → 100）：

- 2.16.593「remove 9 redundant blocks」与 2.16.594「drop hidden container」两次有意 UI 重构后，旧「DGTF Agent 面板」的一批按钮/控件 DOM 被删，但 `app.js` 里对应的 `$('#…')` 绑定没清干净，累积成 137 个死引用（查询恒返回 null，`if (x)` 恒 false，属死代码不是运行 bug）。
- 本轮按「清理」方向（对应功能已并入 SA 可视化页面，恢复会制造重复 UI）删除 37 个死引用对应的 no-op 绑定（39 处 `const x = $('#…'); if (x) x.addEventListener(…)` 单行绑定），全部经「变量全文件出现次数 ≤3」守卫确认零引用、删除零风险。
- 基线 `docs/dead_dom_refs_baseline.json` 同步重建为 100 项；`check_dead_dom_refs.py` 门禁保持「只许减不许增」。

## 门禁

- `check_dead_dom_refs`：total=100、baseline=100、new=0（137 → 100）。
