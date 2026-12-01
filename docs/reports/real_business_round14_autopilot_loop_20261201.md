# 真实业务第14轮：autopilot 动态闭环观测

## 触发

- POST action=cycle，返回 started=true。
- 首轮未立即完成：App 启动后 autopilot 线程先执行 storage/coverage 等子任务。
- 轮询约 70s：guard_cycles 0 → 2，last_cycle 变为非0。

## 修复

- autopilot 每轮结束写 last_cycle；此前只在自动修复分支写，导致长期为0。
- App 2.16.270。

## 验证

- guard_cycles 推进。
- last_cycle 非0。
- last_project_coverage 更新。
- health warnings=[]。
- autonomy pending=0，policy=4，human_gate=1，external=2。

## 结论

- autopilot 动态闭环真实推进，且状态字段与实际一致。