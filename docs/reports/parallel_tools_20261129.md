# 并行只读工具编排（Round 84，2026-11-29）

## 新增
```text
desktop_parallel：
  tasks 最多 4 个 {tool,args}
  只允许只读：context/windows/process/ui_tree/ui_get_text
  ThreadPoolExecutor 并行执行
  有副作用操作仍必须串行

返回：
  results 每项 ok
  cross_check：前台标题、窗口数、进程数、前台是否在窗口列表
  verified=true
```

## 准确性设计
```text
MCP 输出有 12000 字上限；并行原始结果会截断成非法 JSON。
并行层统一压缩：
  process 只回前 30 条
  ui_tree 只回前 30 个控件
  ui_get_text 只回前 2000 字
  并给 total 计数
```

## 自然语言快路径
```text
“同时查看当前窗口和进程”：
  → desktop_parallel
  → context + windows + process 三路并行

实测：
  并行 3 个：context/windows/process
  前台=app后端设计 — DeepSeek Harness
  窗口=5，进程=30
  闭环回读验证
```

## 测试
```text
playbook：35 条 / desktop 24 / missing=[]
action_governor + coverage：21 passed
```

## 边界
```text
UIA（uiautomation）线程安全需谨慎，只放 ui_tree/get_text 且受紧凑限制；
点击/输入/写入/关闭等有副作用工具不并行，避免竞态。
```