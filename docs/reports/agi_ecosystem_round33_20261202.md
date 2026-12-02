# AGI 生态闭环 · 第 33 轮：跨项目记忆 + 主动巡检

## 1) 跨项目记忆

- `project_memory.py`；
- 索引 15 个项目；
- 状态/任务/基线/签署/栈/研究/教训/陈旧天数；
- 写入 dgtf_memory/project_memory.json；
- 任务：项目记忆 [query]。

## 2) 主动巡检

- `proactive_scan`；
- 失败任务/基线缺失/未签署/陈旧/发布失败/生态异常/依赖复核；
- 写 proactive_proposals.json；
- 任务：主动巡检。

## 3) 面板

- 项目记忆 / 主动巡检按钮；
- dashboard project_memory / proactive；
- API 端点。

## 性能修复

- 初版扫描 node_modules 超时；
- 改为只统计关键目录 mtime；
- 实测 0.07s 索引；
- 接口 0.77s / 0.31s。

## 实机

```text
APP 2.16.412
warnings=[]
pending=0
PROJECTS 15
PROACTIVE 10
PM 0.77s / PP 0.31s
DASH 15 / 10
```

## 测试

```text
23 passed
```