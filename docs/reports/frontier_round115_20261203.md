# 前沿路线 · 第 115 轮：数值证据一致性 4/4

## 新能力

_numeric_evidence(answer, subtasks)：
- 提取最终答案中的坐标对
- 每个坐标对必须出现在子任务答案中
- 不一致 → numeric_ok=false + missing 列表 + 审计事件

已接入 multi_agent_run 返回值：
numeric_ok / numeric_missing。

## 单元用例

1. (162.5,219.5) 在子任务中 → ok
2. (999,999) 不在子任务中 → 失败
3. 无坐标 → ok
4. (418.5, 219.5) 空格差异仍匹配 → ok

4/4 = 100%（CI 51.0–100）

## 发布波折（诚实）

- 首次发布 2.16.509 被陈旧 .app_release.lock 卡住
- 清理后显示 version_same（版本标记已写成 509）
- 以 2.16.510 重新发布成功
- APP 2.16.510，warnings=[]，pending=0，余额 ¥20.56

## 限制

- 只校验坐标对文本一致性，不校验坐标是否真对应目标
- 不校验 bbox 的 width/height/单位换算