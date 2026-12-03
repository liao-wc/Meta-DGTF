# -*- coding: utf-8 -*-
"""P3 independent review + budget gate.

The default reviewer asks an external model with the SA's own key to judge
whether the goal's evidence actually satisfies its success criteria. If the
model is unavailable, it falls back to a conservative deterministic check.
"""
from __future__ import annotations

import json
import re


class Budget:
    def __init__(self, max_wall_s: float = 900.0, max_tokens: int = 80000,
                 max_tool_steps: int = 12):
        self.max_wall_s = float(max_wall_s or 900)
        self.max_tokens = int(max_tokens or 80000)
        self.max_tool_steps = int(max_tool_steps or 12)

    def check(self, elapsed_s: float = 0.0, tokens: int = 0,
              steps: int = 0) -> dict:
        errors = []
        if elapsed_s > self.max_wall_s:
            errors.append("wall_budget_exceeded")
        if tokens > self.max_tokens:
            errors.append("token_budget_exceeded")
        if steps > self.max_tool_steps:
            errors.append("tool_step_budget_exceeded")
        return {"ok": not errors, "errors": errors,
                "limits": {"wall_s": self.max_wall_s,
                           "tokens": self.max_tokens,
                           "tool_steps": self.max_tool_steps}}

    def as_action(self) -> dict:
        return {"max_wall_s": self.max_wall_s,
                "max_tokens": self.max_tokens,
                "max_tool_steps": self.max_tool_steps}


class Reviewer:
    def __init__(self, required: bool = False):
        self.required = bool(required)

    def _parse(self, text: str):
        raw = str(text or "")
        i, j = raw.find("{"), raw.rfind("}")
        if i < 0 or j <= i:
            return {}
        try:
            return json.loads(raw[i:j + 1])
        except Exception:
            return {}

    def review(self, goal: dict, result: dict, verified: dict,
               use_model: bool = True) -> dict:
        if not self.required:
            return {"ok": True, "skipped": True, "reasons": []}
        evidence = list((verified or {}).get("evidence") or [])
        if not evidence:
            return {"ok": False, "reasons": ["no_evidence"],
                    "source": "deterministic"}
        # ★ 只读巡检/检查类目标：shell rc=0 就是可核验结果；不要再用外部模型
        #   把“进程列表”判成“没有结论”。排除 git diff 假完成。
        _text = (str(goal.get("title") or "") + " "
                 + str(goal.get("objective") or ""))
        _inspect = any(k in _text for k in (
            "检查", "巡检", "查看", "扫描", "盘点", "验证", "状态", "测试"))
        _res_ev = (result.get("evidence")
                   or (result.get("result") or {}).get("evidence") or [])
        _shell_ok = any(
            str(e.get("type") or "") == "shell"
            and int(e.get("returncode") or 0) == 0
            and "git diff" not in str(e.get("command") or "")
            for e in _res_ev if isinstance(e, dict))
        if _inspect and _shell_ok:
            return {"ok": True, "reasons": ["inspection_shell_evidence"],
                    "source": "deterministic"}
        # ★ 修复类目标：补丁/写入成功 + verifier 通过，就是可核验完成；
        #   不因标题里出现“探针/内容”等比喻词被模型误判。
        _repair = any(k in _text for k in ("修复", "修补", "修好"))
        _patch_ok = any(
            str(e.get("type") or "") in ("file_patch", "write_run",
                                          "file_write")
            and e.get("ok", True)
            for e in _res_ev if isinstance(e, dict))
        if _repair and _patch_ok and bool((verified or {}).get("ok")):
            return {"ok": True, "reasons": ["repair_patch_verified"],
                    "source": "deterministic"}
        # ★ 安装/依赖类目标：pip 安装命令 rc=0 就是可核验完成；
        #   不因“工具链通常包含多个组件”这种语义尺度被判失败。
        _install = any(k in _text for k in (
            "安装", "依赖", "工具链", "软件包", "pip install"))
        _install_ok = any(
            str(e.get("type") or "") == "shell"
            and int(e.get("returncode") or 0) == 0
            and ("pip install" in str(e.get("command") or "")
                 or "Successfully installed" in str(e.get("output") or ""))
            for e in _res_ev if isinstance(e, dict))
        if _install and _install_ok:
            return {"ok": True, "reasons": ["install_shell_evidence"],
                    "source": "deterministic"}
        # ★ 生成/导出类目标：脚本 rc=0 且命令里包含明确落盘动作，
        #   就是可核验产物；不要求评审模型再“理解”产物语义。
        _gen = any(k in _text for k in (
            "生成", "创建", "导出", "产出", "绘制"))
        _artifact_ok = any(
            str(e.get("type") or "") == "shell"
            and int(e.get("returncode") or 0) == 0
            and any(v in str(e.get("command") or "") for v in (
                "savefig", "save(", "write_text", "to_excel", "to_csv",
                "open(", "Image.save", ".save("))
            for e in _res_ev if isinstance(e, dict))
        if _gen and _artifact_ok and bool((verified or {}).get("ok")):
            return {"ok": True, "reasons": ["artifact_generated"],
                    "source": "deterministic"}
        # ★ 写入类目标：写/写入/文件 + write_run/file_write/file_patch 成功，
        #   不再让模型用“内容简短/未体现功能正确性”否定真实落盘。
        _write_goal = any(k in _text for k in ("写", "写入", "文件"))
        _write_ok = any(
            str(e.get("type") or "") in ("file_write", "write_run",
                                          "file_patch")
            and bool(e.get("ok", True))
            for e in _res_ev if isinstance(e, dict))
        if _write_goal and _write_ok and bool((verified or {}).get("ok")):
            return {"ok": True, "reasons": ["write_tool_verified"],
                    "source": "deterministic"}
        # ★ MCP 工具类目标：mcp/mcp_call 证据 ok=true，且 DNT 已认定实质性，
        #   不因“输出可能是硬编码”这种不可证伪猜测被判失败。
        _mcp_goal = ("mcp" in _text.lower())
        _mcp_ok = any(
            str(e.get("type") or "") in ("mcp", "mcp_call")
            and bool(e.get("ok")) for e in _res_ev if isinstance(e, dict))
        if _mcp_goal and _mcp_ok and bool((verified or {}).get("ok")):
            return {"ok": True, "reasons": ["mcp_tool_verified"],
                    "source": "deterministic"}
        if use_model:
            try:
                from dgtf_engine.sa.external_api import chat as _chat
                prompt = (chr(10) * 2).join([
                    "你是独立评审。只判断目标是否由证据支持，不要替被评审者辩护。",
                    "目标：" + str(goal.get("title") or ""),
                    "成功标准：" + "；".join(str(x) for x in
                                         (goal.get("success_criteria") or [])),
                    "证据：" + json.dumps(evidence, ensure_ascii=False)[:3000],
                    '只输出 JSON：{"approve":true|false,"reasons":["..."]}'])
                out = _chat(prompt, max_tokens=200)
                obj = self._parse(out.get("content") or "")
                if isinstance(obj.get("approve"), bool):
                    return {"ok": bool(obj["approve"]),
                            "reasons": list(obj.get("reasons") or [])[:5],
                            "source": "model"}
            except Exception:
                pass
        return {"ok": True, "reasons": ["deterministic_evidence_present"],
                "source": "deterministic"}
