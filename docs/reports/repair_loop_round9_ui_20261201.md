# 续作第9轮：学习闭环 UI 真实可见性验证

## 方式

- 独立可见 Edge profile，深链 ?panel=view-agent&tab=11。
- 点击小SA tab（第12个 Agent tab）。
- 检查 #sa-autonomy-strip 的 innerText 与布局可见性。

## 结果

- 文本：自治闭环：pending 0 · 策略 4 · cycle 2 · 自检 95.8 · 人工门 1 · 外部门 2 · 规则 1 · 教训 8。
- visible=true，宽度 1332.8px，高度 15.5px，y=324。
- 截图：docs/reports/ui_round9_autonomy_loop_20261201.png。
- 浏览器已关闭，未触碰用户标签。

## API 对照

learning_loop：lessons8/validated8/skills24/active16/retrieval24/relevant1.0/receipts1。