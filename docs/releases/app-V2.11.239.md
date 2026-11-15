# App V2.11.239 发布说明

日期：2026-11-15
主题：目标续跑提示词 5s 上限（本地提交不再被 DSH 状态读取阻塞）

## 改动

- `dgtf_app/server.py` 本地提交线程：`_dsh_goal_resume_prompt()` 改为线程执行 + **5s 上限**，超时/异常直接使用原始任务文本；
- 依据：`dgtf_memory/local_submit_trace.log` 实测 `iso_done → before_async` 间隔达 **85s / 178s**，根因是目标状态读取；
- 此前已把控制文件从 1.06GB 收敛到 70–110KB、隔离准备 15s 上限、提交受理即返回；
- 版本 2.11.238 → 2.11.239。

## 验证

- `py_compile` 通过；重启后本地 run 应在数秒内进入 running，`local_sa_e2e` / `batch_stress` 应恢复。
