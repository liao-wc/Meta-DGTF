# -*- coding: utf-8 -*-
"""校验 DSH 异常轮次修复提示词文案：不得再用自然语言/重开目标兜底。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "dgtf_app" / "server.py"
REQUIRED = [
    "上一轮 DSH 轮次异常结束且没有助手回复。",
    "update_goal",
    "action=resume",
    "修复工具参数 JSON 后重试",
    "不要用自然语言结束替代执行。",
]
FORBIDDEN = [
    "直接用自然语言给出最终答案",
    "或者重新开启目标",
]

text = SERVER.read_text(encoding="utf-8")
missing = [x for x in REQUIRED if x not in text]
forbidden = [x for x in FORBIDDEN if x in text]
print({"ok": not missing and not forbidden, "missing": missing,
       "forbidden": forbidden, "file": str(SERVER)})
raise SystemExit(0 if (not missing and not forbidden) else 1)
