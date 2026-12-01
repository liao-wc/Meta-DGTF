# Meta-DGTF App V2.16.284

## 未知后端自愈

- dispatch 对 registry 缺失的后端记录 backend_not_found 并继续降级。
- 修复未知后端触发 AttributeError。
- 真实修复闭环：复现→修→测→重跑→教训→技能→验证。
