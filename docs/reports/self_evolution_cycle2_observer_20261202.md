# SA 受控自进化 · Cycle 2：UI 证据过期 + 可复用观测器

## 审计发现的缺口

- guard evidence_stale：docs/ui_all_views_latest.json 超过 6h；
- 其余：pending=0、health=[]、links 12/12、acceptance 绿。

## 本轮最小修改

- 新增 `scripts/self_evolution_status.py`：
  只读聚合 health/guard/pending/证据年龄/余额/外部门，
  输出机器可读 gaps + fixable_gaps，供后续每轮选择缺口；
- 新增单测 `test_self_evolution_status.py`；
- 刷新 UI 证据：ui_all_views 16/16。

## 验证

- observer：fixable_gaps=0；
- guard：project_ok=True，anomalies=[]；
- pending=0；health=[]；
- 外部/human gates 保留为非自修项：day3_publish、day2/day3 content。

## 回滚证据

- 新增文件：scripts/self_evolution_status.py、测试、status JSON、本报告；
- 回滚：git revert 本提交即可；不修改现有运行时代码/数据。