# SA 多窗口切换闭环（2026-11-28）

## 目标

在两个独立桌面窗口之间切换并操作：

```text
SA_WIN_A → 聚焦 → 点击 → 输入 A_CLICK_OK → 截图 OCR
SA_WIN_B → 聚焦 → 点击 → 输入 B_CLICK_OK → 截图 OCR
```

## 实测

```text
pids：9552 / 28104

SA_WIN_A
focus：ok=true, active=true
active list：['SA_WIN_A']
click：ok=true（620,360）
type：A_CLICK_OK（clipboard）
OCR：has A_CLICK_OK = true
截图：docs/reports/sa_switch_a_20261128.png

SA_WIN_B
focus：ok=true, active=true
active list：['SA_WIN_B']
click：ok=true（620,360）
type：B_CLICK_OK（clipboard）
OCR：has B_CLICK_OK = true
截图：docs/reports/sa_switch_b_20261128.png

result：True / True
```

## 结论

SA 已能：

```text
枚举窗口 → 精准切换到目标窗口 → 鼠标点击 → 键盘输入 → 截图 → OCR 自验证
```

多应用/多窗口操作链路打通。
