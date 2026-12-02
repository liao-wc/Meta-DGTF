# SA 前沿智能体 · 20 轮最终报告

## 目标

```text
让 SA 的 App 对话达到前沿智能体水平（可评测、可回滚、安全）
```

## 最终判定

```text
目标：未达成
原因：外部事实准确率 58.2%，工具/多模态/大型陌生代码库仍有明显差距
不宣称前沿；不伪造完成
```

## 20 轮实测证据

### 内部 38 任务（2026-12-03）

```text
loop: 37/38 = 97.4%
router: 28/33 = 84.8%（旧集）
codebase: 5/5
失败：1 题开放推理（项目比较）
```

### 外部 SimpleQA n=400

```text
judge:         58.2%
extracted exact:42.0%
raw exact:       1.8%
非官方 grader，公开 CSV 子集
```

### 可靠性

```text
真实中断恢复：kill → resume → done
工具审计：audit.jsonl，参数脱敏
运行时限：deadline_exceeded
反思校验：verify=True
答案短答：App 实测 Michio Sugeno
```

### App

```text
/api/agent/loop
factual 自动路由
多轮 session
长任务 checkpoint/resume
审计/路由面板
```

## 相对前沿的优势

```text
自发布/回滚/健康验证闭环
工具调用审计与可回滚
单机自治运维
真实中断恢复
```

## 关键差距

```text
外部事实准确率 58%
没有官方 benchmark/grader
无多模态
无通用浏览器/电脑操作
只验证过本仓库代码库
开放推理有波动
长程目标仍单会话/单项目级
```

## 结论

```text
SA 已成为：可评测、可恢复、可审计的工具循环代理
SA 仍不是：通用前沿智能体
下一阶段需要：官方 benchmark、陌生大型代码库、浏览器/电脑操作、多模态
```

## 状态

```text
APP 2.16.437
health warnings=[]
pending=0
余额 ¥4.11
测试 37 passed
```