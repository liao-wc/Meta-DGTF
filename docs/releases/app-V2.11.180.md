# App V2.11.180 发布说明

日期：2026-11-14
主题：全量 28 两项失败修复

## 修复

1. session_permissions
   - apply 后同步刷新权限缓存；
   - 避免 status 读到旧 applied_count；
   - 复测 policy/bootstrap/applied_rows 全 PASS。

2. team_aggregation
   - 角度补齐按任务原文 guard，不依赖局部标志；
   - 答案开头显式写：

     【角度覆盖】架构 | 测试 | 发布

   - 答案保留 2000 字，避免 1000 字截断把测试/发布截掉；
   - 复测 children_done=3，三角度覆盖，sources=3，fallback=null。

版本号 2.11.179 → 2.11.180，缓存标记 2.11.180-full28-fixes。
