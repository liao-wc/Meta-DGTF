# SA 多命令动作执行（2026-11-28）

## 修复

原 fast_plan：

```python
cmd = re.split(r"[；;。]|并把|并返回|然后|，并|\s+并", cmd)[0]
```

会静默丢弃分号后的命令。

现：

```text
按分号拆出多段
过滤确认收尾词
合并回同一条 shell
记 multi_command 审计
破坏性关键字仍扫描整条命令
```

## 单目标实测

目标：

```text
运行命令：python -m pip show pyfiglet; python --version
```

结果：

```text
status：done
attempts：1
answer：
Name: pyfiglet
Version: 1.0.4
...
Python 3.13.15
```

两条命令在同一次动作内顺序执行，输出完整。

## 回归

```text
multi-command plan keeps steps  PASS
BACKEND RESILIENCE PASS 45 / 0
```
