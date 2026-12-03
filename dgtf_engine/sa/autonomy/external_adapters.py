# -*- coding: utf-8 -*-
"""外部系统适配层：邮件 / IM / CI/CD / 监控告警 的常驻接入端口 + 本地 mock。

用户口径：先做适配层 + 本地 mock，真凭据后配。因此本模块：
- 定义四个统一端口（Port）：send(kind, payload) -> delivery receipt；
- 提供 LocalMockPort：真落盘到 dgtf_memory/autonomy/outbox_external.jsonl，
  可注入失败率做重试判据——**真写文件、真计数**，不是空实现；
- 提供 Registry：按 state（question_requested / approval_requested / goal_done
  / alert）把事件路由到订阅端口；这就是③ emit 事件的消费者，把"主动发消息"
  从"emit 了没人接"变成"emit→路由→投递→留痕"完整链路。
- 真实通道（smtp / feishu / github / webhook）留 `build_port(kind, cfg)` 的
  配置位：没有凭据时返回 None 并记 undecided，不假装接入、不外发。

设计红线：外部投递失败不能卡住主循环；每次投递留 receipt（成功/失败/通道/
事件），可审计。
"""
from __future__ import annotations

import json
import os
import random
import threading
import time
from pathlib import Path

VALID_KINDS = ("mail", "im", "ci", "alert")
VALID_EVENTS = ("question_requested", "approval_requested", "approval_result",
                "goal_done", "goal_failed", "alert", "heartbeat")


class LocalMockPort:
    """本地 mock 通道：落盘 + 可注入失败率（做重试/留痕判据）。"""

    def __init__(self, root=".", name="mock", fail_rate: float = 0.0,
                 port_kind: str = ""):
        self.root = Path(root).resolve()
        self.name = str(name)
        self.port_kind = str(port_kind or name)
        self.fail_rate = max(0.0, min(1.0, float(fail_rate)))
        self.path = (self.root / "dgtf_memory" / "autonomy"
                     / "outbox_external.jsonl")
        self._lock = threading.Lock()
        self.sent = 0
        self.failed = 0

    def send(self, kind: str, event: str, payload: dict) -> dict:
        rec = {"ts": time.time(), "channel": self.name,
               "kind": str(kind or self.port_kind),
               "event": str(event), "payload": dict(payload or {}),
               "ok": True, "error": ""}
        if self.fail_rate and random.random() < self.fail_rate:
            rec["ok"] = False
            rec["error"] = "injected_failure"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if rec["ok"]:
                self.sent += 1
            else:
                self.failed += 1
        return rec


class Registry:
    """事件→端口路由。emit 事件接进来，产出投递 receipt 列表。"""

    def __init__(self, root="."):
        self.root = Path(root).resolve()
        self._subs = {k: [] for k in VALID_EVENTS}
        self._subs["*"] = []
        self._lock = threading.RLock()
        self.deliveries = []

    def subscribe(self, event: str, port) -> None:
        key = str(event or "*")
        with self._lock:
            self._subs.setdefault(key, []).append(port)

    def dispatch(self, event: str, payload: dict) -> list:
        event = str(event or "")
        ports = []
        with self._lock:
            ports = list(self._subs.get(event) or []) + list(self._subs.get("*") or [])
        receipts = []
        for p in ports:
            try:
                pkind = getattr(p, "port_kind", None) or getattr(p, "name", "port")
                r = p.send(pkind, event, payload)
                receipts.append(r)
            except Exception as exc:  # noqa: BLE001
                receipts.append({"ok": False, "error": type(exc).__name__,
                                 "channel": getattr(p, "name", "port")})
        with self._lock:
            self.deliveries.extend(receipts)
        return receipts


def build_port(kind: str, cfg: dict = None, root="."):
    """构建真实通道端口；无凭据返回 None（记 undecided，不伪装接入）。

    真通道实现依赖具体 SDK/凭据（SMTP 密码、飞书 token、GitHub token、
    告警 webhook）；仓库已有 outbox 的 github/feishu/webhook 投递代码——
    接线时把它们的 send 适配成 Port 接口即可。本轮按用户口径只交付端口
    抽象 + 本地 mock，不内置任何真实凭据。
    """
    kind = str(kind or "")
    if kind not in VALID_KINDS:
        return None
    c = dict(cfg or {})
    if c.get("mock") or not c:
        return LocalMockPort(root, name="mock-" + kind,
                             port_kind=kind,
                             fail_rate=float(c.get("fail_rate") or 0))
    # 有配置但未实现真实适配器：明确返回 None，由调用方记 undecided。
    return None


def event_to_event_name(report: dict) -> str:
    """把 loop 的 emit report 映射成标准事件名。"""
    s = str((report or {}).get("state") or "")
    if s in VALID_EVENTS:
        return s
    if s == "awaiting_approval":
        return "approval_requested"
    return s or "unknown"
