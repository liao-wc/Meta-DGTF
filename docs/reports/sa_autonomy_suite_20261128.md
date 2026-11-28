# SA 真实自主套件（2026-11-28）

## 套件

`scripts/autonomy_real_suite.py` 顺序跑三类真实自主动作：

1. TODO 扫描：PowerShell 仓库扫描
2. DSH 巡检：进程 + 63262 端口
3. 写运行探针：write_run 写 Python + 运行

## 结果

```text
[suite] TODO 扫描     done  attempts=1
[suite] DSH 巡检      done  attempts=1
[suite] 写运行探针    done  attempts=1

passed: 3 / total: 3
ok: true
```

## 意义

- 三类动作都一次通过，无重试。
- 每类动作都有机器可核验证据。
- DNT gate / layer runtime / verifier 全部放行。
- 说明自主循环已能稳定执行“扫描、巡检、写代码并运行”。

## 说明

套件目标跑完后已从 goals.json 清理，避免污染生产统计。
