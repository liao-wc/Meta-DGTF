# 跳转调用栈语义（2026-11-05）

## 用户定义
- 跳层：执行完该层，再回到父路线，最终完成父 policy 终点；
- 跳 policy：执行到该 policy 自己的终点，再返回父 policy 终点；
- 子 policy 中间仍可跳层/跳 policy，形成递归；
- 最后回到最初入口路线并完成其终点。

## 实现
`dgtf_engine/dgtf_v2/jump_stack.py`：
- 根帧：入口 policy + endpoint；
- `jump_layer`：压层帧，执行完即弹回；
- `jump_policy`：压 policy 帧，只有该帧 endpoint 到达才弹回；
- 每帧独立 `executed`，子帧可重新执行父帧已跑过的层；
- `max_depth` 限递归；
- trace：`jump_layer / jump_policy / executed / return_layer / return_policy / root_done`。

## 已验证
- 根 ascend；
- 跳层 both → 执行完弹回；
- 跳 policy descend → 完成 1→0 终点后才弹回；
- 嵌套：child policy 内再跳层；
- 根终点到达才 root_done。

## 边界
- 当前是**纯状态机**与单测；
- 引擎主循环仍是扁平队列，尚未把这套返回栈接进执行；
- 因此不能宣称“引擎已按调用栈执行”。

证据：scripts/test_jump_stack.py。
