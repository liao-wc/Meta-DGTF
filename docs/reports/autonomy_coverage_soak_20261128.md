# Engine 11 层覆盖稳定性（2026-11-28）

连续 3 个真实自主目标全部达到 11/11 层运行时覆盖。

```text
coverage-a：done，observed=0..10，coverage=1.0，critical_missing=[]
coverage-b：done，observed=0..10，coverage=1.0，critical_missing=[]
coverage-c：done，observed=0..10，coverage=1.0，critical_missing=[]
passed：3 / 3
```

## 覆盖层

```text
0 DNT calibration
1 DNT phase trace
2 action proposal / native control
3 autonomy.policy
4 DNT gate trace
5 工具执行证据
6 输出/答案
7 审计/证据行
8 产物发布前已有证据行
9 verifier passed
10 失败归因/外部验证留痕
```

## 复现方式

`scripts/autonomy_coverage_soak.py`

## 说明

三个目标均为 shell 动作，均一次 done，均无关键层缺失。
## 工具型任务复现（2026-11-28）

```text
cov-write-run：done，observed=0..10，coverage=1.0
cov-file-patch：done，observed=0..10，coverage=1.0
cov-run-patched：done，observed=0..10，coverage=1.0
passed：3 / 3
```

覆盖 write_run（写代码+运行）、file_patch（精确修补）、再次运行。
