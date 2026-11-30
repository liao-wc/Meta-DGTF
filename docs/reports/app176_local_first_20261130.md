# App 176：Mission 快动作 + 本地优先（2026-11-30）

## 1. Mission 快动作
```text
App SA 自主任务面板新增：
  状态 / 窗口 / 进程 / 磁盘 / CPU内存 / 最新报告
只填目标+确定性 actions，权限只读，点开始才执行。
服务端验证：PRESET_HTML=True，PRESET_JS=True。
```

## 2. 本地优先路由
```text
backend_dispatch 新增 local_first 模式：
  动作/引擎/任务/本地模型加权，云端兜底；
  .env 兜底读取（进程未导出变量时也生效）；
  DGTF_BUDGET_MODE=local_first
  DGTF_LOCAL_BONUS=2.0

plan 对比：
  balanced:  remote → dsh → workbuddy_tools → engine → ...
  local_first: engine → mission → remote → dsh → ...
```

## 3. 意图误判修复
```text
host_profile 不再把裸“系统”当成硬件问题；
self_kernel 增加“混合系统打法/混合分工”本地概念回答。

实测：
  请用一句话说明什么是混合系统打法
  → 2.3s done，backend=sa_core
  → 正确返回混合架构说明，不再走审计长链/硬件盘点。
```

## 测试
```text
test_self_kernel：4 passed
App：2.16.176，warnings=[]
```