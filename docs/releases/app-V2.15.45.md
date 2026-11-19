# App V2.15.45（2026-11-19）

## 熔断动态控制
- 配置页新增「解除全部熔断」按钮。
- 前端调用 POST /api/sa/backends/circuit/reset，并刷新熔断/动态诊断。
- API 实测：reset → backends={}；测试后恢复原熔断状态。

## 验证
- quick gate + milestone acceptance