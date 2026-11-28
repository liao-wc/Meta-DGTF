# SA 真实自主套件（2026-11-28 · 7 项）

## 套件

`scripts/autonomy_real_suite.py`：

1. TODO 扫描
2. DSH 巡检
3. 写运行探针
4. 写报告文件
5. file_patch 修补
6. 运行修补后探针
7. 失败回收用例（预期 failed/blocked）

## 结果

```text
passed: 7 / total: 7
ok: true
```

逐项：

```text
TODO 扫描            done   attempts=1
DSH 巡检             done   attempts=1
写运行探针           done   attempts=1
写报告文件           done   attempts=1
修补探针             done   attempts=1
运行修补后探针       done   attempts=1
失败回收用例         failed attempts=3
```

## 失败用例

objective：

```text
修复 tools/does_not_exist_xyz.py：把「A」替换为「B」
```

结果：

```text
status：failed
attempts：3
last_error：exec_failed
```

说明：失败目标没有被掩盖成 done，也不会 active 悬挂；三轮后正常终止。

## 调度修复

套件原先只调用一次 run_once，pending 不会继续。
现在套件在 pending 时继续触发 tick（最多 8 次），直到 done/failed/blocked。
