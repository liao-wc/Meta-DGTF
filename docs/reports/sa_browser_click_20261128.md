# SA 浏览器交互闭环（2026-11-28）

## 流程

打开本地测试页 → 截图前快照 → 填表 → 点击按钮 → 读取结果 → 截图 → 关闭。

## 实测

```text
goto：title=SA Browser Test
snapshot：BROWSER_READY / Go / WAITING
fill #name：chars=13
click #go：clicked
结果文本：SUBMITTED:SA_BROWSER_OK
截图：docs/reports/sa_browser_click_20261128.png（13624B）
close：ok / closed=true
```

## 意义

SA 已能上网并通过浏览器表单与按钮完成交互，读取页面结果并留证。
复现：`scripts/browser_click_roundtrip.py`