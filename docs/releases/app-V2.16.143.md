# Meta-DGTF App V2.16.143

## 新增

- /api/health 新增 `bg_errors` 读数与 `bg_errors` 告警：
  后台 tick/run_loop/watchdog 异常写入 `dgtf_memory/autonomy/bg_errors.log` 后，
  健康检查可直接暴露；无异常时 warnings 为空。

## 背景

Round 100 发现 loop 语法错误导致 tick 静默停摆，
异常被后台线程吞掉，只能靠目标卡住发现。
本版把异常落盘并纳入健康读数。

## 兼容性

- health.ok 判据不变（bg_errors 只进 warnings，不进 critical）。
- 无新增依赖。