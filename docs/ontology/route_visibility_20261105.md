# 中间过程状态跳转与路线可见性（2026-11-05）

## 结论
- 中间过程**确实按状态机跳转执行**；
- 路线**能看见**，但修复前存在两处可见性缺陷。

## 三条真跑证据
- ascend：0→1；研究层后状态机 `add both` 并真实执行；随后 `add all`，但预算在 all 执行前拦住；
  - `goal.traversed=[0,1,both]`；`all` 只在 trace 的 add 里；
- descend：1→0；无动态增层；
- dialectic：0→1，然后 `jump_policy ascend→descend`，再 both、all；四层全执行。

## 修复前缺陷
1. `before_layer` 在预算检查之前，预算拦下的层也被记成 `run`，造成“all 已执行”的假象；
2. `dispatch.ran` 只记初始 0/1，不记动态加入并真实执行的 both。

## 修复
1. 断点复用与预算检查移到 `before_layer` 之前；
2. 每层真实跑完后新增 `executed` trace；
3. `snapshot.executed_layers` 明确列出真实执行层；
4. md 增加 `**层调度（实际）**` 行：入口、start→end、traversed、reached_end、已申请未执行、policy 跳转；
5. `dispatch.effective_order/ran` 记录动态队列与实际执行。

## 当前证据
`route_view.actual_route` 回放：
- ascend：traversed `0→1→both`，`added_not_executed=['all']`；
- descend：`1→0`；
- dialectic：`0→1→both→all`，jump `ascend→descend`。

证据：docs/route_view_latest.json。

## MD 重渲染验证

用 ascend 旧 pack 重新调用 save_result，生成：

**层调度（实际）**: 入口 ascend 0→1｜traversed 0→1→both｜reached_end=True；已申请未执行 all

证明实际路线已进入 md，而不是只留在 JSON。

## App 可见
App packed 卡片已读取 per-task layer_scheduler，显示：
- 入口 policy、start→end；
- traversed；
- executed；
- reached_end；
- 已申请未执行层；
- policy 跳转；
- dialectic 入口切换；
- policy 帧 push/return 数量与最大深度。
