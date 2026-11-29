# 所有自主 Goal 终态自动清理（Round 89，2026-11-29）

## 实现
```text
GoalStore.finish() 末尾调用 _post_goal_cleanup()：
  仅当仓库存在 scripts/sa_cleanup.py
  子进程执行，60s 超时，失败不影响 goal 结果
  覆盖 done / failed / blocked 所有终态
```

## 实测
```text
成功 goal：
  运行命令：echo GOAL_CLEANUP_OK
  status=done，attempts=1
  cleanup 报告 mtime 更新

失败 goal：
  运行命令：cmd /c exit 1
  status=failed，attempts=3，exec_failed
  cleanup 报告 mtime 再次更新

BEFORE：1795965778
AFTER ：1795965827（成功）
AFTER2：1795965882（失败终态）
```

## 说明
```text
清理只清测试资源：
  example.com tab、测试 Notepad、测试临时文件、过期 webdriver；
  不动用户窗口和用户文件。

需要重启 autonomy forever daemon 才会加载新 goal_store；
已重启，guard 自动拉起新 daemon。
```

## 单测
```text
goal_store_atomic + autonomy_runtime + action_governor：24 passed
```