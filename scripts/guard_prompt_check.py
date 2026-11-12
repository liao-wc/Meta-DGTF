# -*- coding: utf-8 -*-
"""校验 DSH 异常轮次修复提示词文案。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "dgtf_app" / "server.py"
REQUIRED = [
    "上一轮 DSH 轮次异常结束且没有助手回复。",
    "如工具 JSON 失败，请直接用自然语言给出最终答案，",
    "不要重复复杂工具调用。请继续完成上一条用户任务，",
    "或者重新开启目标。",
]

text = SERVER.read_text(encoding="utf-8")
missing = [x for x in REQUIRED if x not in text]
print({"ok": not missing, "missing": missing, "file": str(SERVER)})
raise SystemExit(0 if not missing else 1)
