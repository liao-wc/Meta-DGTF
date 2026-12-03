# -*- coding: utf-8 -*-
"""本地闹钟/提醒：解析中文时间，进程内定时，到点响铃+置顶弹窗。

不依赖 DSH / 外部服务；提醒记录写入 dgtf_memory/alarms.json，
服务重启时 restore() 会恢复未来未触发的闹钟。
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALARM_FILE = ROOT / "dgtf_memory" / "alarms.json"
FIRED_FILE = ROOT / "dgtf_memory" / "alarms_fired.jsonl"
_LOCK = threading.Lock()
_TIMERS = {}


def _load():
    try:
        return json.loads(ALARM_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(rows):
    try:
        ALARM_FILE.parent.mkdir(parents=True, exist_ok=True)
        ALARM_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    except Exception:
        pass


def parse_when(text: str, now: datetime | None = None):
    """解析「下午6点55」「18:55」「3分钟后」「半小时后」。失败返回 None。"""
    t = str(text or "")
    now = now or datetime.now()
    # 相对时间
    m = re.search(r"(\d+)\s*(?:分钟|分)\s*(?:后|之后|以后)", t)
    if m:
        return now + timedelta(minutes=int(m.group(1)))
    m = re.search(r"(\d+)\s*秒\s*(?:后|之后|以后)", t)
    if m:
        return now + timedelta(seconds=int(m.group(1)))
    if "半小时后" in t or "半个小时后" in t:
        return now + timedelta(minutes=30)
    if "一小时后" in t or "1小时后" in t:
        return now + timedelta(hours=1)
    # 绝对时间：下午/晚上 6点55 / 18:55 / 6:55
    m = re.search(r"(\d{1,2})\s*(?:[:：点时])\s*(\d{1,2})?\s*分?", t)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2) or 0)
    if mm > 59 or hh > 23:
        return None
    pm = ("下午" in t or "晚上" in t or "傍晚" in t)
    am = ("上午" in t or "早上" in t or "凌晨" in t)
    if pm and hh < 12:
        hh += 12
    if am and hh == 12:
        hh = 0
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now + timedelta(seconds=2):
        target += timedelta(days=1)
    return target


def _fire(rec):
    try:
        if rec.get("status") != "pending":
            return
        rec["status"] = "fired"
        rec["fired_at"] = time.time()
        with _LOCK:
            rows = _load()
            for r in rows:
                if r.get("id") == rec.get("id"):
                    r.update({"status": "fired", "fired_at": rec["fired_at"]})
            _save(rows)
        try:
            with FIRED_FILE.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
        except Exception:
            pass
        try:
            from dgtf_super_agent.src.dgtf_arch.action_governor import _audit  # type: ignore
            _audit({"event": "alarm_fired", "alarm_id": rec.get("id"),
                    "text": rec.get("text"), "target": rec.get("target_iso")})
        except Exception:
            pass
        try:
            import winsound
            winsound.MessageBeep(0x00000040)
            winsound.Beep(1200, 700)
        except Exception:
            pass
        try:
            import ctypes
            threading.Thread(target=lambda: ctypes.windll.user32.MessageBoxW(
                0, "⏰ 闹钟：\n" + str(rec.get("text") or ""),
                "Meta-DGTF 闹钟", 0x00001000 | 0x00000040), daemon=True).start()
        except Exception:
            pass
    finally:
        try:
            _TIMERS.pop(str(rec.get("id")), None)
        except Exception:
            pass


def _schedule(rec):
    try:
        target = datetime.fromisoformat(str(rec.get("target_iso")))
        delay = max(0.2, (target - datetime.now()).total_seconds())
        t = threading.Timer(delay, lambda: _fire(rec))
        t.daemon = True
        _TIMERS[str(rec.get("id"))] = t
        t.start()
    except Exception:
        pass


def restore():
    with _LOCK:
        rows = _load()
    n = 0
    for r in rows:
        if r.get("status") != "pending":
            continue
        try:
            target = datetime.fromisoformat(str(r.get("target_iso")))
        except Exception:
            continue
        if target <= datetime.now():
            r["status"] = "missed"
            continue
        _schedule(r)
        n += 1
    _save(rows)
    return n


def set_alarm(text: str, target: datetime) -> dict:
    rec = {"id": "alarm-" + uuid.uuid4().hex[:10], "text": str(text)[:300],
           "target_iso": target.isoformat(timespec="seconds"),
           "target_ts": target.timestamp(), "created": time.time(),
           "status": "pending"}
    with _LOCK:
        rows = _load()
        rows.append(rec)
        _save(rows)
    _schedule(rec)
    return rec


def list_alarms():
    return _load()


def status():
    rows = _load()
    return {"n": len(rows), "pending": len([r for r in rows
                                            if r.get("status") == "pending"]),
            "items": rows[-20:]}


__all__ = ["parse_when", "set_alarm", "restore", "list_alarms", "status"]
