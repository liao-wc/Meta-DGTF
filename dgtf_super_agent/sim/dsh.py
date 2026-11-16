"""假 DSH：把 DeepSeek Harness 压成一个有限状态机，供仿真注入故障。

状态：starting → up → down（可再 up）。行为对齐 `dgtf_super_agent/src/dsh_client.py`
的对外函数（available / submit / cancel / status），SA 侧不需要改动。
"""
from __future__ import annotations


class FakeDSH:
    def __init__(self, state="down", fail_submit=None, latency_turns=0):
        self.state = str(state or "down")
        self.fail_submit = fail_submit          # None / "unreachable" / "timeout" / "malformed"
        self.latency_turns = int(latency_turns or 0)
        self.submits = []
        self.cancels = 0
        self.sessions = {}
        self._seq = 0

    # ── dsh_client 对外接口 ──────────────────────────────────────────
    def available(self, timeout=3):
        return self.state == "up"

    def submit(self, task, timeout=240, poll=0.7):
        self.submits.append({"task": str(task)[:120], "state": self.state})
        if self.fail_submit == "malformed" or self.state == "starting":
            return {"ok": True, "session": "sim-malformed",
                    "status": "done", "answer": "<<" }
        if self.state != "up" or self.fail_submit in ("unreachable", "timeout"):
            raise RuntimeError("DSH %s (simulated)" % (
                "timeout" if self.fail_submit == "timeout" else "unreachable"))
        self._seq += 1
        sid = "sim-session-%02d" % self._seq
        self.sessions[sid] = {"task": str(task)[:200], "turns": self.latency_turns}
        return {"ok": True, "session": sid, "status": "queued"}

    def cancel(self):
        self.cancels += 1
        return {"ok": True}

    def status(self):
        return {"ok": self.state == "up", "state": self.state,
                "sessions": len(self.sessions)}

    def session_info(self):
        return {"ok": self.state == "up", "count": len(self.sessions)}

    # ── 场景控制 ────────────────────────────────────────────────────
    def bring_up(self):
        self.state = "up"

    def take_down(self):
        self.state = "down"
