# -*- coding: utf-8 -*-
"""Local pre-publish quality gate for Douyin videos.

Measures real motion / first-3s activity and checks for an on-screen
AI-generated label. Static template cards should fail this gate.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_D = r"D:\DGTF_runtime_deps"
if _D not in sys.path:
    sys.path.insert(0, _D)

try:
    import cv2
    import numpy as np
except Exception:  # noqa: BLE001
    cv2 = None
    np = None


def available() -> bool:
    return cv2 is not None


def _load_frames(path: str, fps_sample: float = 2.0):
    cap = cv2.VideoCapture(str(path))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    step = max(1, int(round(fps / max(0.5, fps_sample))))
    frames = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % step == 0:
            g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            g = cv2.resize(g, (240, 426), interpolation=cv2.INTER_AREA)
            frames.append((idx / fps, g))
        idx += 1
    cap.release()
    return {"fps": fps, "total": total, "width": w, "height": h,
            "duration": total / fps if fps else 0.0, "frames": frames}


def _ocr_label(frame_gray) -> str:
    try:
        from dgtf_engine.sa import local_vision
        # write an enlarged frame for OCR
        img = cv2.resize(frame_gray, None, fx=2.0, fy=2.0,
                         interpolation=cv2.INTER_CUBIC)
        p = Path(tempfile.gettempdir()) / "dgtf_quality_ocr.png"
        cv2.imwrite(str(p), img)
        res = local_vision.ocr_boxes(str(p))
        return str(res.get("text") or "")
    except Exception:  # noqa: BLE001
        return ""


def inspect_video(path: str) -> dict:
    if cv2 is None:
        return {"ok": False, "error": "cv2_unavailable"}
    p = Path(path)
    if not p.is_file():
        return {"ok": False, "error": "file_not_found"}
    meta = _load_frames(str(p))
    frames = meta["frames"]
    if len(frames) < 2:
        return {"ok": False, "error": "too_few_frames"}
    diffs = []
    for (_, a), (_, b) in zip(frames, frames[1:]):
        diffs.append(float(np.mean(cv2.absdiff(a, b))))
    motion = float(np.mean(diffs)) if diffs else 0.0
    active = float(np.mean([1.0 if d >= 2.0 else 0.0 for d in diffs])) if diffs else 0.0
    cuts = int(sum(1 for d in diffs if d >= 30.0))
    first3 = [d for (t, _), d in zip(frames, diffs) if t <= 3.0]
    first3_motion = float(np.mean(first3)) if first3 else 0.0
    # sample 3 frames for AI label OCR
    label_text = ""
    for i in (max(0, len(frames)//4), max(0, len(frames)//2), max(0, 3*len(frames)//4)):
        label_text += _ocr_label(frames[i][1]) + "\n"
    label_pixels = 0.0
    try:
        for i in (max(0, len(frames)//4), max(0, len(frames)//2), max(0, 3*len(frames)//4)):
            top = frames[i][1][:40, 150:240]
            label_pixels = max(label_pixels, float(np.mean(top > 200)))
    except Exception:
        pass
    label = ("AI生成" in label_text.replace(" ", "")
             or "AI 生成" in label_text or "AI生成内容" in label_text
             or label_pixels >= 0.01)
    score = 0
    score += 20 if meta["duration"] >= 15 else 10
    score += 20 if motion >= 0.5 else 5
    score += 20 if first3_motion >= 0.5 else 5
    score += 20 if label else 0
    score += 20 if cuts >= 1 else 5
    return {"ok": True, "path": str(p), "duration": round(meta["duration"], 2),
            "fps": round(meta["fps"], 2), "size": [meta["width"], meta["height"]],
            "motion": round(motion, 3), "active_ratio": round(active, 3),
            "first3s_motion": round(first3_motion, 3), "cuts": cuts,
            "ai_label": bool(label), "label_pixels": round(label_pixels, 4),
            "label_text": label_text.strip()[:200],
            "score": score}


def gate(path: str) -> dict:
    r = inspect_video(path)
    if not r.get("ok"):
        return r
    reasons = []
    if r["duration"] < 15:
        reasons.append("duration_lt_15s")
    if r["motion"] < 0.5:
        reasons.append("too_static")
    if r["first3s_motion"] < 0.5:
        reasons.append("no_first3s_motion")
    if not r["ai_label"]:
        reasons.append("missing_on_screen_ai_label")
    r["pass"] = not reasons
    r["reasons"] = reasons
    return r


__all__ = ["available", "inspect_video", "gate"]
