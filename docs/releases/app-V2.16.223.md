# Meta-DGTF App V2.16.223

## health 效率

- playbook 统计改为 5 分钟缓存 + 后台刷新，health 不再全量读审计大文件。
- 修复 full health 后台刷新长时间阻塞导致缓存 age 持续增长。
- DSH 忙时 health 仍快速返回，不阻塞请求线程。
