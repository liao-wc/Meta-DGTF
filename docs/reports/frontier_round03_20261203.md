# 前沿路线 · 第 3 轮：目标测试 before/after

## 前沿检索

- SWE-bench / SERA：before/after 测试决定是否解决；
- TENET：测试即可执行规格，目标测试套件优于全仓库噪声。

## 新能力

```text
/api/agent/loop/engineer?...&test=<目标测试文件>
工程任务自动：before 测试 → agent 修改 → after 测试
after 不通过则自动回滚工作区
```

## 阶段评测：结构化重构 + 目标测试

```text
move_function mul: refac_lab/a.py → refac_lab/b.py
before_ok: false
after_ok:  true
steps:    2
rolled:   false
```

对比上一轮：模型误跑仓库自带 doctest 导致误报；本轮直接以目标测试为准。

## 环境

```text
APP 2.16.451
warnings=[]
pending=0
余额 ¥8.57
```