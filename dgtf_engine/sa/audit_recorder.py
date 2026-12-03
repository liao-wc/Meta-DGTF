# -*- coding: utf-8 -*-
"""审计证据录像（默认关闭，显式开关才产出）。

mss 抓帧 + ffmpeg 合成 mp4，产物落 artifacts/audits/<run_id>/，
manifest.json 记录 run_id 与脱敏声明；不自动上传、不自动注入答案。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "dgtf_memory" / "audit_recorder_config.json"
AUDITS = ROOT / "artifacts" / "audits"
FFMPEG = ROOT.parent / "DGTF_runtime_deps" / "bin" / "ffmpeg.exe"
REDACTION = ("password", "token", "secret", "api_key", "密钥", "密码")


def config() -> dict:
    cfg = {"enabled": False, "fps": 2, "max_frames": 60,
           "redaction_notice": "录制内容仅本机审计使用；含敏感画面时请手动删除"}
    try:
        if CONFIG.is_file():
            cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")) or {})
    except Exception:
        pass
    return cfg


def enabled() -> bool:
    return bool(config().get("enabled"))


def ffmpeg_path() -> str:
    override = os.environ.get("DGTF_FFMPEG")
    if override and Path(override).is_file():
        return str(override)
    found = shutil.which("ffmpeg")
    if found:
        return found
    return str(FFMPEG) if FFMPEG.is_file() else ""


def start(run_id: str) -> dict:
    if not enabled():
        return {"ok": False, "error": "disabled", "run_id": str(run_id or "")}
    rid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(run_id or "anon"))[:120]
    target = AUDITS / rid
    (target / "frames").mkdir(parents=True, exist_ok=True)
    return {"ok": True, "run_id": rid, "dir": str(target),
            "frames_dir": str(target / "frames")}


def frame(run_id: str, tag: str = "") -> dict:
    """单帧截图；mss/PIL 不可用时如实返回，不假成功。"""
    info = start(run_id)
    if not info.get("ok"):
        return info
    try:
        import mss
    except Exception as exc:
        return {"ok": False, "error": "mss_unavailable:" + type(exc).__name__}
    p = Path(info["frames_dir"]) / (
        ("f%06d_" % int(time.time() * 1000) % 1000000) + re.sub(
            r"[^A-Za-z0-9_-]", "_", tag)[:32] + ".png")
    try:
        with mss.mss() as sct:
            sct.shot(output=str(p))
    except Exception as exc:
        return {"ok": False, "error": "screenshot_failed:" + type(exc).__name__}
    return {"ok": p.is_file(), "path": str(p), "bytes": p.stat().st_size if p.is_file() else 0}


def finalize(run_id: str, frames_dir: str | None = None) -> dict:
    """把帧序列合成 mp4，并写 manifest。无帧时明确失败，不产出空证据。"""
    info = start(run_id)
    if not info.get("ok"):
        return info
    frames = Path(frames_dir or info["frames_dir"])
    shots = sorted(frames.glob("*.png"))
    if not shots:
        return {"ok": False, "error": "no_frames", "run_id": info["run_id"]}
    exe = ffmpeg_path()
    if not exe:
        return {"ok": False, "error": "ffmpeg_unavailable"}
    fps = int(config().get("fps") or 2)
    fps = max(1, min(30, fps))
    out = AUDITS / info["run_id"] / "trace.mp4"
    # 本机 ffmpeg 构建不支持 -pattern_type glob ⇒ 用 concat demuxer（实测可用）
    lst = AUDITS / info["run_id"] / "frames.txt"
    lst.write_text("".join("file '" + p.as_posix() + "'\n" for p in shots),
                   encoding="utf-8")
    cmd = [exe, "-y", "-f", "concat", "-safe", "0",
           "-r", str(fps), "-i", str(lst),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                             encoding="utf-8", errors="replace")
        ok = proc.returncode == 0 and out.is_file() and out.stat().st_size > 0
    except Exception as exc:
        return {"ok": False, "error": "ffmpeg_failed:" + type(exc).__name__}
    if not ok:
        return {"ok": False, "error": "ffmpeg_no_output", "run_id": info["run_id"]}
    manifest = {
        "schema": "dgtf.audit_recorder.v1",
        "run_id": info["run_id"], "at": time.time(),
        "frames": len(shots), "fps": fps,
        "video": str(out), "bytes": out.stat().st_size,
        "redaction_notice": str(config().get("redaction_notice") or ""),
        "blacklist": list(REDACTION),
        "auto_publish": False,
    }
    mp = AUDITS / info["run_id"] / "manifest.json"
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    return {"ok": True, "run_id": info["run_id"], "manifest": str(mp),
            "video": str(out), "frames": len(shots)}


def status() -> dict:
    cfg = config()
    return {"ok": True, "enabled": enabled(), "fps": cfg.get("fps"),
            "ffmpeg": ffmpeg_path(), "audits_dir": str(AUDITS),
            "redaction_notice": cfg.get("redaction_notice")}
