# 真实业务第2轮：状态答复三链路修复

## 问题

- 上一轮真实业务场景发现：状态答复只报心跳，未显式回答对话/小SA链路。

## 修复

- xiaosa runtime_status 增加：
  对话链路：读取 unified control 最近 run。
  守护链路：autonomy/guard 心跳。
  小SA链路：learning/feedback runs。
- App 2.16.256。

## 真实业务复验

- 同一请求经 App unified run：
  MS=5373，ok=true，status=done，owner=sa_self_kernel。
- 回答包含：对话链路/守护链路/小SA链路。
- HAS_DIALOG=True / HAS_GUARD=True / HAS_XIAOSA=True。
- health=[]；pending=0。

## 结论

- 发现的问题已闭环修复并验证。