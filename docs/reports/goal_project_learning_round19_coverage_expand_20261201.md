# 新目标第19轮：项目覆盖清单扩展

## 新增域

- conversation：unified/dsh 标志。
- guard：guard_enabled。
- xiaosa：xiaosa_ok。
- routing：最近 unified latest owner/status done。
- health_recovery：health warnings + storage 新鲜度。
- external_links：balance_guard 非 low/error。
- data_products：outputs_audit 计数可用。

## 结果

- 总域数：21。
- passed：20。
- coverage_ratio：0.952。
- 唯一缺口：dsh_mcp 工具直证。

## 修正

- conversation/guard/xiaosa 首轮假阴性：flags 位于 coverage.summary，已修。
- 删除重复 routing 域。