# -*- coding: utf-8 -*-
"""跳转调用栈：中间跳层/跳 policy 后必须完成子目标，再返回父目标。

纯状态机，不调 LLM：
- 根帧：最初入口 policy，目标为它的 endpoint；
- jump_layer：压入层帧，执行完该层即返回父帧；
- jump_policy：压入 policy 帧，执行到该 policy endpoint 才返回父帧；
- 子帧执行期间可继续压栈，形成递归；
- 根帧 endpoint 到达才算整体完成。
"""
from __future__ import annotations

from .traversal_goal import POLICIES, start_order
from .traversal_plan import PASSES

ENDPOINT = {k: str(v.get("end") or "") for k, v in POLICIES.items()}


class JumpStack:
    def __init__(self, entry_policy: str, route, entry_variant: str = "descend",
                 max_depth: int = 8):
        self.max_depth = max(1, int(max_depth))
        self.trace = []
        self.executed = []
        self._seq = 0
        self.root = self._make_policy_frame(
            str(entry_policy or "ascend"), str(entry_variant or "descend"),
            route, parent=None)
        self.stack = [self.root]

    def _seq_id(self) -> int:
        self._seq += 1
        return self._seq

    def _route_for(self, policy: str, entry_variant: str) -> list:
        route = []
        for p in (PASSES.get(policy) or []):
            e = str(p.get("layer") or "")
            if e and e not in route:
                route.append(e)
        so = start_order(policy, route or ["0", "1", "both", "all"],
                         entry_variant)
        return list(so.get("order") or [])

    def _make_policy_frame(self, policy, entry_variant, route, parent):
        return {"id": self._seq_id(), "kind": "policy", "policy": policy,
                "entry_variant": entry_variant, "endpoint": ENDPOINT.get(policy, ""),
                "order": self._route_for(policy, entry_variant) if route is None else
                list(start_order(policy, route, entry_variant).get("order") or []),
                "index": 0, "parent": parent, "done": False,
                "executed": []}

    def current(self) -> dict:
        return self.stack[-1] if self.stack else {}

    def depth(self) -> int:
        return len(self.stack)

    def next_layer(self) -> str:
        f = self.current()
        if not f:
            return ""
        if f["kind"] == "layer":
            return f["layer"]
        order = f.get("order") or []
        i = int(f.get("index") or 0)
        seen = set(f.get("executed") or [])
        while i < len(order):
            e = order[i]
            i += 1
            if e not in seen:
                f["index"] = i
                return e
        f["index"] = i
        return ""

    def jump_layer(self, layer: str, why: str = "") -> dict:
        if self.depth() >= self.max_depth:
            return {"ok": False, "why": "max_depth"}
        fr = {"id": self._seq_id(), "kind": "layer", "layer": str(layer),
              "parent": self.current(), "done": False}
        self.stack.append(fr)
        self.trace.append({"action": "jump_layer", "to": str(layer),
                           "depth": self.depth(), "why": why})
        return {"ok": True, "frame": fr}

    def jump_policy(self, policy: str, entry_variant: str = "descend",
                    why: str = "") -> dict:
        if self.depth() >= self.max_depth:
            return {"ok": False, "why": "max_depth"}
        fr = self._make_policy_frame(str(policy), str(entry_variant),
                                     None, self.current())
        self.stack.append(fr)
        self.trace.append({"action": "jump_policy", "to": str(policy),
                           "entry_variant": str(entry_variant),
                           "depth": self.depth(), "why": why})
        return {"ok": True, "frame": fr}

    def on_executed(self, layer: str) -> dict:
        if layer not in self.executed:
            self.executed.append(layer)
        _f = self.current()
        if _f is not None and layer not in (_f.get("executed") or []):
            _f.setdefault("executed", []).append(layer)
        self.trace.append({"action": "executed", "layer": layer,
                           "depth": self.depth()})
        # 层帧执行完即返回父帧
        if self.current().get("kind") == "layer":
            self.stack.pop()
            self.trace.append({"action": "return_layer", "depth": self.depth()})
        # policy 帧到达自己的终点才返回父帧
        while self.stack:
            f = self.current()
            if f.get("kind") != "policy":
                break
            if f.get("endpoint") and f["endpoint"] in (f.get("executed") or []):
                if len(self.stack) == 1:
                    f["done"] = True
                    self.trace.append({"action": "root_done",
                                       "policy": f.get("policy")})
                    break
                self.stack.pop()
                self.trace.append({"action": "return_policy",
                                   "policy": f.get("policy"),
                                   "depth": self.depth()})
            else:
                break
        return {"depth": self.depth(), "done": bool(self.stack and
                                                     self.stack[0].get("done"))}

    def load_stack(self, data: dict) -> None:
        """从快照恢复帧栈；frames 保持 root→current 顺序，父帧按顺序重建。"""
        frames = []
        for f in (data or {}).get("frames") or []:
            if not isinstance(f, dict):
                continue
            fr = {"id": f.get("id"), "kind": f.get("kind"),
                  "layer": f.get("layer"), "policy": f.get("policy"),
                  "endpoint": f.get("endpoint"),
                  "entry_variant": f.get("entry_variant") or "descend",
                  "order": list(f.get("order") or []),
                  "index": int(f.get("index") or 0),
                  "executed": list(f.get("executed") or []),
                  "done": bool(f.get("done")),
                  "parent": frames[-1] if frames else None}
            frames.append(fr)
        if frames:
            self.stack = frames
            self.root = frames[0]

    def root_done(self) -> bool:
        return bool(self.stack and self.stack[0].get("done"))
