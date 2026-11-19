# App V2.15.62（2026-11-20）

## 长任务取消
- 新增 POST /api/super_agent/long/cancel，写入 cancel/<id>.json 标记。
- 长任务每步前检查取消标记；当前步结束后停止，保存 next 状态，可续跑。
- 独立详情页新增「取消」按钮，轮询 progress 显示「长任务已取消」。
- URL 的 id 参数优先于列表首项，避免取消错任务。
- 实机：lt-392e73c4 · 2 步 test → 第 1 步后取消 → step 1/2 · 长任务已取消。

## 验证
- UI 取消 E2E PASS
- source_delivery tests 14 PASS
## 步骤内硬取消（补充）
- test / py_compile 改为可取消子进程，轮询 cancel 标记，命中立即 kill。
- 实机：长任务第 1 个 test 执行中取消，progress 0.5s 内变为 canceled。
- 单测：10s sleep 子进程被取消，耗时 <5s。
- 证据：docs/reports/long_task_cancel_hard_20261120.json

## 长任务整体超时（补充）
- 长任务 spec 支持 timeout_s；每步前检查 deadline。
- 超时停止并保存 next 状态，progress=canceled，可续跑。
- 实机：timeout_s=0.1，第 1 个 test 后停止，step 1/2。
- 单测：timeout_s=1e-6 在首步前停止。
- 证据：docs/reports/long_task_timeout_20261120.json

## 80 步长任务 Soak（补充）
- 80 × test_sa_core 串行，真实执行 1234.1s（20.6 分钟）。
- 结果：done 80/80，无失败、无取消、无超时。
- 证据：docs/reports/long_task_soak_30m_20261120.json

## 120 步 30 分钟级 Soak（补充）
- 120 × test_sa_core 串行，真实执行 1695.8s（28.3 分钟）。
- 结果：done 120/120，无失败、无取消、无超时、无状态丢失。
- 证据：docs/reports/long_task_soak_30m_120_20261120.json

## 并发长任务压力（补充）
- 3 个长任务并行，每个 20 × test_sa_core；401.4s 全部 done 20/20。
- 同时 2 个源码交付并发执行，均 ok。
- 期间 long/tasks API 68 次采样：mean 0.023s，max 0.103s。
- 证据：docs/reports/long_task_concurrency_20261120.json

## 自然语言长任务（补充）
- 支持无 JSON 的自然语言步骤：读取/写入/验证/编译/测试/交付。
- 解析失败一律拒绝，不做部分猜测；至少 2 步才执行。
- 实机：读取 acceptance → 写入 tmp/nl_dialog.txt → 验证，3/3 PASS。
- 单测：自然语言 3 步解析 + 执行 PASS。
- 证据：docs/reports/dialog_nl_long_task_20261120.json、docs/ui_dialog_nl_long_task.png

## 自然语言源码交付（补充）
- 自然语言长任务支持「源码交付 <path> 内容为 <code>」→ 独立 worktree 交付。
- 实机：读取 acceptance → 源码交付 nl_deliver_dialog.py，2/2 PASS。
- branch=autonomy/20261120-053008-6528db，commit=791d8c09a43a，主文件不存在。
- 单测：自然语言源码交付步骤 PASS。
- 证据：docs/reports/dialog_nl_source_delivery_20261120.json、docs/ui_dialog_nl_source_delivery.png

## 自然语言多行源码交付（补充）
- 自然语言长任务支持 fenced code block 源码交付，保留换行/缩进。
- 实机：源码交付 nl_fenced_dialog.py（def hello）→ 读取 acceptance，2/2 PASS。
- branch=autonomy/20261120-053556-c3d371，commit=2ea63e180896，主文件不存在。
- 单测：fenced 源码交付解析/执行 PASS。
- 证据：docs/reports/dialog_nl_fenced_delivery_20261120.json、docs/ui_dialog_nl_fenced_delivery.png

## 自然语言多文件 fenced 交付（补充）
- 一条自然语言任务内多个「路径 + fenced 块」。
- 实机：nl_multi_a.py / nl_multi_b.py 两个 worktree 交付 + 读取 acceptance，3/3 PASS。
- 主工作区无交付文件；两个独立 branch/commit。
- 单测：多文件 fenced 解析/执行 PASS。
- 证据：docs/reports/dialog_nl_multi_fenced_20261120.json、docs/ui_dialog_nl_multi_fenced.png

## 多文件合并单 worktree 交付（补充）
- 连续 fenced 源码步骤自动合并为一个 source_delivery，单 worktree/单 branch/单 commit。
- 实机：nl_single_a.py + nl_single_b.py 同分支交付 + 读取 acceptance，2/2 PASS。
- branch=autonomy/20261120-054929-8622de，commit=df96d446439c，主工作区无文件。
- 单测：多文件合并步骤 PASS。
- 证据：docs/reports/dialog_nl_multi_single_worktree_20261120.json、docs/ui_dialog_nl_multi_single_worktree.png

## 自然语言多文件交付 + 确认合并（补充）
- 一条自然语言任务：2 文件 fenced 交付 + read + 确认合并。
- 实机：2/2 PASS，merged=True，主工作区 nl_merge_a.py / nl_merge_b.py 均存在。
- branch=autonomy/20261120-055433-c5fac0，commit=5b192ce48158，merge=87880adc。
- 单测：自然语言多文件 merge PASS。
- 证据：docs/reports/dialog_nl_multi_merge_20261120.json、docs/ui_dialog_nl_multi_merge.png

## 8+2 混合并发压力（补充）
- 8 个短任务（5 test + 1 write）全部 6/6 done。
- 2 个长任务（20 test）全部 20/20 done，446.4s。
- 2 个源码交付服务端均 ok（branch 独立），但 60s 客户端超时后服务端才完成 → 高并发下交付需 >=120s/异步客户端。
- 期间 long/tasks 44 次采样：mean 0.027s，max 0.05s。
- 证据：docs/reports/mixed_concurrency_actual_20261120.json
