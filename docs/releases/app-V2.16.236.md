# Meta-DGTF App V2.16.236

## self_cycle 纳入 autopilot

- autopilot 每1800s 跑一轮 self_cycle(light)。
- 形成自审计→事实写入→下一步→记忆的周期闭环。
- 新增 action=self_cycle 手动验收入口。
