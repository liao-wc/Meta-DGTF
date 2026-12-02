# AGI 生态闭环 · 第 48 轮：真实中断恢复演练

## 演练

1. 启动长任务子进程（慢 LLM），task_id=deadbeef01；
2. 2.5 秒后强杀进程；
3. checkpoint 状态：running / step=0；
4. 调用 /api/agent/loop/task_resume?id=deadbeef01；
5. 恢复完成：status=done，step=1，answer=Paris。

## 修复

- 任务 ID 正则从仅 hex 放宽到任意 [A-Za-z0-9_-]；
- 状态/恢复响应补 answer 透传。

## 证据

```text
KILLED True
TASK running step=0
RESUME True
STATUS done step=1 answer=Paris
```

## 测试

```text
32 passed（含工具错误恢复）
```

## 状态

```text
APP 2.16.425
warnings=[]
pending=0
余额 ¥8.74
```