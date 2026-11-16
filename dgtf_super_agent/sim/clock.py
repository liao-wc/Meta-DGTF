"""虚拟时钟：仿真里唯一的"时间"来源。

约定：
- `now()` 返回 float 秒，起点固定（默认 1_700_000_000.0），与真实时间无关；
- `sleep(s)` 不真睡，只把内部时间往前推 s；
- `advance(s)` 供场景脚本手动跳跃（测超时/退避/租约）；
- 所有推进都记进 `jumps`，便于断言"确实跳过了"。
"""
from __future__ import annotations

import time as _real_time


class VirtualClock:
    def __init__(self, start: float = 1_700_000_000.0):
        self._t = float(start)
        self._start = float(start)
        self.jumps = []

    def now(self) -> float:
        return self._t

    def sleep(self, seconds) -> None:
        try:
            s = float(seconds)
        except (TypeError, ValueError):
            s = 0.0
        if s > 0:
            self._t += s
            self.jumps.append(("sleep", round(s, 6)))

    def advance(self, seconds) -> None:
        s = float(seconds or 0)
        self._t += s
        self.jumps.append(("advance", round(s, 6)))

    def elapsed(self) -> float:
        return self._t - self._start

    def reset(self) -> None:
        self._t = self._start
        self.jumps = []


class ClockShim:
    """替换 SA 模块里的 `time` 对象：time()/sleep() 走虚拟钟，其余透传。"""

    def __init__(self, clock: VirtualClock):
        self._clock = clock

    def time(self):
        return self._clock.now()

    def monotonic(self):
        return self._clock.now()

    def sleep(self, seconds):
        self._clock.sleep(seconds)

    def __getattr__(self, name):
        return getattr(_real_time, name)
