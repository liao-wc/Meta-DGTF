# App V2.15.57（2026-11-20）

## 源码交付详情
- 源码交付面板新增「查看详情」：id/branch/commit/状态/tests/files/diff/测试输出。
- 详情按 id 从交付记录读取；缓存为空时自动拉取 latest。
- 实机：sd-3d64a673c322 → diff、py_compile 输出均可见。

## 验证
- UI delivery detail PASS
## 单任务长链路对话框验收（补充）
- 一条对话框任务串行执行：read acceptance → source_delivery(merge) → read 交付文件。
- 结果：长任务完成 3/3；branch=autonomy/20261120-022206-1c7ac7，commit=8311baea329d，merged=True。
- 主工作区 long_dialog_smoke.py 存在，内容 LONG = 1。
- 证据：docs/reports/dialog_long_task_20261120.json、docs/ui_dialog_long_task.png

## 长任务步骤扩展 + 断点续跑（补充）
- 新增 write / verify / test 步骤；保留 read/source_delivery/py_compile。
- 失败自动保存长任务状态，返回「长任务续跑 <id> 确认执行」。
- 实机：write tmp/long_dialog_v2.py → verify → py_compile，3/3 PASS。
- 单测：write/verify/compile、失败→创建文件→续跑成功。
- 证据：docs/reports/dialog_long_task_v2_20261120.json、docs/ui_dialog_long_task_v2.png

## 长任务 test 步骤实机 + 最新完整验收（补充）
- 对话框 read → test unittest → write，3/3 PASS；test dgtf_super_agent.tests.test_executor_permission ok。
- 证据：docs/reports/dialog_long_task_test_20261120.json、docs/ui_dialog_long_task_test.png
- 最新 full acceptance：PASS 40 / SKIP 9 / FAIL 0（含长任务 write/verify/test/续跑代码）。

## 10 步长任务实机 + 续跑状态清理（补充）
- 对话框 10 步：read → 4×write → 4×verify → py_compile，10/10 PASS，6.11s。
- 长任务状态目录自动清理：>7 天或超过 200 条。
- 证据：docs/reports/dialog_long_task_12_20261120.json、docs/ui_dialog_long_task_12.png
