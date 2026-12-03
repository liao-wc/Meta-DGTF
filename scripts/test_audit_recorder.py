# -*- coding: utf-8 -*-
"""判据：审计录像（默认关 + 真产出 mp4/manifest + run_id 关联 + 变异体）。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import audit_recorder as ar  # noqa: E402

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    check(ar.enabled() is False, "default_disabled")
    check(ar.start("selftest").get("error") == "disabled", "start_blocked_when_off")

    exe = ar.ffmpeg_path()
    if not exe:
        print("SKIP: ffmpeg unavailable")
        return 0

    old_cfg = ar.CONFIG
    old_audits = ar.AUDITS
    with tempfile.TemporaryDirectory() as td:
        tmp_root = Path(td)
        cfg = tmp_root / "cfg.json"
        cfg.write_text(json.dumps({"enabled": True, "fps": 2}), encoding="utf-8")
        audits = tmp_root / "audits"
        audits.mkdir()
        ar.CONFIG = cfg
        ar.AUDITS = audits
        try:
            info = ar.start("selftest-run-001")
            check(bool(info.get("ok")), "start_ok")
            check(info["run_id"] == "selftest-run-001", "run_id_link")
            frames = Path(info["frames_dir"])
            # 用 ffmpeg 自造两帧（不依赖 mss，零屏幕权限）
            for i in (1, 2):
                subprocess.run(
                    [exe, "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=0.1",
                     "-frames:v", "1", str(frames / ("f%06d_test.png" % i))],
                    capture_output=True, timeout=60)
            shots = list(frames.glob("*.png"))
            check(len(shots) == 2, "frames_generated")
            r = ar.finalize("selftest-run-001")
            check(bool(r.get("ok")), "finalize_ok:" + str(r.get("error")))
            if r.get("ok"):
                mp = Path(r["manifest"])
                man = json.loads(mp.read_text(encoding="utf-8"))
                check(man.get("run_id") == "selftest-run-001", "manifest_run_id")
                check(int(man.get("frames") or 0) == 2, "manifest_frames")
                check(bool(man.get("redaction_notice")), "redaction_notice")
                check(man.get("auto_publish") is False, "no_auto_publish")
                check(Path(man["video"]).stat().st_size > 0, "video_nonempty")

            # 自带变异体：无帧必须判红
            empty = ar.finalize("selftest-empty")
            check(empty.get("ok") is False, "mutant_no_frames")
            check(empty.get("error") == "no_frames", "mutant_error")
        finally:
            ar.CONFIG = old_cfg
            ar.AUDITS = old_audits

    server = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    check("/api/self/audit_recorder" in server, "status_api")

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: audit_recorder 默认关/真产出/脱敏声明/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
