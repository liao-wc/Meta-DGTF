"""Small retry policy for model/tool transient failures."""
from __future__ import annotations

import time

RETRYABLE_MARKERS = (
    "MALFORMED_RESPONSE", "tool input is invalid JSON", "invalid JSON",
    "timeout", "timed out", "temporarily unavailable", "rate limit",
    "429", "502", "503", "504", "connection reset", "stream error",
    "empty answer",
)


def is_retryable(text) -> bool:
    low = str(text or "").lower()
    return any(m.lower() in low for m in RETRYABLE_MARKERS)


def retry_call(fn, attempts=2, delay=0.6, on_retry=None):
    last = None
    for i in range(max(1, int(attempts or 1))):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 >= max(1, int(attempts or 1)) or not is_retryable(
                    "%s: %s" % (type(exc).__name__, exc)):
                raise
            if on_retry:
                try:
                    on_retry(i + 1, exc)
                except Exception:
                    pass
            time.sleep(max(0.0, float(delay or 0)))
    if last:
        raise last
    raise RuntimeError("retry_failed")
