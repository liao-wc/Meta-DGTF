"""Autonomous executor selection for the unified Super Agent."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path

EXECUTORS = ("direct", "production", "advanced", "agent_loop", "workspace",
             "answer_local", "answer_remote", "dsh_current")

_WORKSPACE = ("工作区", "文件", "目录", "项目", "仓库", "代码", "readme",
              "changelog", "列出", "检查", "扫描", "整理", "目录结构",
              "顶层文件")
_ADVANCED = ("创建", "写入", "写文件", "修改", "替换", "编辑", "删除",
             "移动", "复制", "重命名", "运行", "执行", "命令", "终端",
             "shell", "python", "浏览器", "打开网页", "访问", "抓取",
             "爬取", "pdf", "docx", "xlsx", "图片", "音频", "视频",
             "识别", "转录", "压缩", "解压", "git")
_AGENT_LOOP = ("帮我", "完成", "实现", "分析并", "然后", "并且",
                "生成报告", "调研", "多步", "自动化", "工作流",
                "总结", "读取", "第一行")

_PRODUCTION = ("生产引擎", "整跑", "完整dgtf", "完整 dgtf", "深度生产",
               "生产链整跑", "生产链", "完整研究", "深度分析", "深度报告",
               "全面调研", "全链路研究", "完整四层")
_REMOTE = ("最新", "新闻", "分析", "比较", "为什么", "如何", "方案",
           "建议", "研究", "解释", "区别", "趋势", "原因")


def local_model_available(base_url="http://127.0.0.1:8773/v1",
                          timeout=1.2):
    base = str(base_url or "").rstrip("/")
    if not base:
        return False
    try:
        with urllib.request.urlopen(base + "/models", timeout=timeout) as r:
            return r.status < 500
    except Exception:
        return False


_PLANS = {
    "direct": ["识别日常/身份意图", "直接回答", "记录结果"],
    "workspace": ["观察工作区", "研究与取证", "对撞与裁决", "整合与行动", "结构复核"],
    "advanced": ["识别工具意图", "选择工具", "执行工具", "检查结果", "合成答案"],
    "agent_loop": ["理解目标", "拆分步骤", "选择工具", "执行观察", "自省修正", "合成答案"],
    "answer_local": ["判断问题类型", "本地模型回答", "质量门控"],
    "answer_remote": ["判断问题类型", "远程模型回答", "质量门控"],
    "production": ["检查生产引擎", "组装生产参数", "执行完整生产链", "收集产物"],
    "dsh_current": ["连接当前 DSH", "提交任务", "轮询会话", "返回结果"],
}


def plan_for(executor):
    return list(_PLANS.get(str(executor or ""), ["执行任务", "复核结果"]))


def local_model_usable(base_url="http://127.0.0.1:8773/v1",
                       timeout=4.0):
    """Probe one tiny completion; catch reachable-but-broken local models."""
    base = str(base_url or "").rstrip("/")
    if not base:
        return False
    body = json.dumps({
        "model": "local",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1, "temperature": 0}).encode("utf-8")
    try:
        req = urllib.request.Request(
            base + "/chat/completions", data=body,
            headers={"Content-Type": "application/json"},
            method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return bool(data.get("choices"))
    except Exception:
        return False


def choose_executor(task, *, permission="read-only", local_available=None,
                    local_base_url="http://127.0.0.1:8773/v1",
                    remote_enabled=False, remote_key_env="Super_Agent_API_KEY",
                    production_enabled=True, advanced_auto=True,
                    prefer_dsh=False, dsh_available=False,
                    feedback=None):
    """Choose one executor and explain why. Pure, no side effects."""
    low = str(task or "").strip().lower()
    reasons = []
    feedback = feedback or {}

    def result(name, confidence, note):
        return {"executor": name, "confidence": round(confidence, 2),
                "plan": plan_for(name),
                "reasons": reasons + [note], "task": str(task or "")[:500],
                "feedback": {k: v for k, v in feedback.items()
                             if k in ("state", "fixed", "advanced",
                                      "production")},
                "ts": time.time()}

    # identity / arithmetic / greetings
    if any(k in low for k in ("你是谁", "你叫什么", "你能做什么", "你会什么",
                              "自我介绍", "你好", "hello", "hi", "嗨",
                              "谢谢", "再见")):
        return result("direct", 0.99, "身份/日常问题")
    if re.search(r"-?\d+(?:\.\d+)?\s*[+\-*/x×÷]\s*-?\d+", task):
        if any(k in task for k in ("等于", "多少", "=", "计算", "加", "减",
                                   "乘", "除")):
            return result("direct", 0.99, "算术直接回答")

    if production_enabled and any(k in low for k in _PRODUCTION):
        return result("production", 0.95, "显式生产引擎任务")
    if advanced_auto and str(permission or "").lower() != "read-only" \
            and any(k in low for k in _ADVANCED):
        return result("advanced", 0.88, "命中写/浏览器/命令工具意图")
    _remote_ready = bool(remote_enabled
                         and os.getenv(str(remote_key_env or "")))
    if _remote_ready and any(k in low for k in _AGENT_LOOP):
        return result("agent_loop", 0.84, "远程模型可用，多步任务走自主工具循环")
    if any(k in low for k in _WORKSPACE):
        return result("workspace", 0.9, "工作区/项目文件任务")
    if any(k in low for k in _AGENT_LOOP):
        return result("agent_loop", 0.78, "复杂多步任务，启用自主执行循环")

    if prefer_dsh and dsh_available:
        return result("dsh_current", 0.86, "用户选择当前 DSH 会话")
    remote_ok = bool(remote_enabled and os.getenv(str(remote_key_env or "")))
    if remote_ok and (any(k in low for k in _REMOTE) or len(low) >= 80):
        return result("answer_remote", 0.84, "复杂问题优先远程 API")
    if local_available is None:
        local_available = local_model_available(local_base_url)
    if local_available:
        return result("answer_local", 0.82, "本地模型可用")
    if remote_ok:
        return result("answer_remote", 0.72, "本地不可用，回落远程 API")
    return result("answer_local", 0.3, "本地不可用，尝试本地并报告错误")


def log_path(root):
    return Path(root) / "runs" / "v2main" / "autonomy_log.json"


def record_decision(root, decision):
    p = log_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        data = []
        if p.is_file():
            try:
                old = json.loads(p.read_text(encoding="utf-8"))
                data = list(old.get("items") or []) if isinstance(old, dict) else []
            except Exception:
                data = []
        data.append(decision)
        p.write_text(json.dumps({"items": data[-100:]},
                                ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:
        pass


def last_decisions(root, limit=20):
    p = log_path(root)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return list(data.get("items") or [])[-max(1, int(limit or 20)):]
    except Exception:
        return []
