# DSH 异常轮次修复提示词调整

时间：2026-11-12 19:45 CST

## 修改

自动修复提示词改为：

    上一轮 DSH 轮次异常结束且没有助手回复。如工具 JSON 失败，请直接用自然语言给出最终答案，不要重复复杂工具调用。请继续完成上一条用户任务，或者重新开启目标。

文件：`dgtf_app/server.py`

## 验证

- `python -m py_compile dgtf_app/server.py`：PASS
- `python scripts/guard_prompt_check.py`：PASS
- App 健康接口：ok=true，版本 2.11.31

服务已重启，新提示词即时生效。