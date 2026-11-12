# Super Agent 最近任务与全局状态入口

时间：2026-11-12 18:21 CST

## 新增

- Super Agent 调度台增加「最近任务」列表；
- 展示最近 5 条队列：状态、任务摘要、耗时；
- 完成绿色、失败红色、运行中蓝色脉冲；
- 顶部全局状态条可点击，直接打开 Super Agent 配置面板；
- 首屏输入框和对话视图恢复可见，滚动位置保持不变。

## 实机验证

    最近任务：5 条
    ada237297abb 完成 14.6s
    bcfd64cf8f36 完成 13.8s
    34c67aa3c786 完成 15.8s
    3285d2788430 完成 18.6s
    6e3c269bcccb 完成 12.9s

    全局状态 pointer-events=auto
    点击状态条 → Super Agent 配置页 active=true

截图：docs/ui_super_agent_history_20261112.png

## 门禁

app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0