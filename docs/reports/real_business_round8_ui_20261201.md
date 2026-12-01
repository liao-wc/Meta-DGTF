# 真实业务第8轮：UI/API 真实交互

## 场景

- 独立可见 Edge profile 打开 App。
- 验证自治状态条与产物库。

## 实测

- 页面标题：Meta-DGTF · 个人工作台。
- 自治状态条：
  pending 0 · 策略 4 · cycle 2 · 自检 95.8 · 人工门 1 · 外部门 2 · 规则 1。
- 产物库页 view-lib：共 300 份。
- 快车道产物可见：2+3等于几？、1+1等于几？。
- 筛选项：可判定性/取向/分类/层级/时间，搜索、导出、pack-only 区域正常渲染。
- 截图：docs/reports/ui_round8_lib_20261201.png。

## 过程发现

- 首测误用 openSheet('view-outputs')，得到空白浮层；
  正确页面 key 是 view-lib，重测通过。
- 属测试脚本问题，不是 App UI bug。

## 环境

- 使用独立 Edge profile，未触碰用户浏览器标签；测试后关闭。
- API health warnings=[]。