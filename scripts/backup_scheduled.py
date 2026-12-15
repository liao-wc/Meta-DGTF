# -*- coding: utf-8 -*-
"""每日加密备份 + 校验维护任务（动作 ops:backup_password 的落地实现）。

- 口令来源：环境变量 DGTF_BACKUP_PASSWORD / backup_password，或仓库根 .env 的
  `backup_password=`（口令只驻留内存，不写日志/证据）。
- 动作：dgtf_v2.backup.create_backup(password=...) → verify_backup 校验逐文件
  sha256 与解密 → 只保留最新 --keep 份加密备份。
- 证据：docs/backup_scheduled_latest.json（无口令）；日志：logs/backup_scheduled.log
  （供 guard ops_watch 守望新鲜度）。
- 用法：python scripts/backup_scheduled.py [--keep 14]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
LOG = ROOT / "logs" / "backup_scheduled.log"
OUT = ROOT / "docs" / "backup_scheduled_latest.json"
BACKUP_DIR = ROOT / "artifacts" / "backups"


def _load_password() -> tuple[str, str]:
    for key in ("DGTF_BACKUP_PASSWORD", "backup_password"):
        v = os.environ.get(key)
        if v and v.strip():
            return v.strip(), "env:" + key
    envf = ROOT / ".env"
    if envf.is_file():
        try:
            for line in envf.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                if k.strip() in ("backup_password", "DGTF_BACKUP_PASSWORD"):
                    v = v.strip().strip('"').strip("'")
                    if v:
                        return v, "file:.env"
        except Exception:
            pass
    return "", "none"


def _append_log(line: str) -> None:
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line.rstrip("\n") + "\n")
    except Exception:
        pass


def _prune(out_dir: Path, keep: int) -> dict:
    files = sorted(out_dir.glob("dgtf_backup_*"),
                   key=lambda p: p.name) if out_dir.is_dir() else []
    files = [p for p in files if p.is_file()]
    drop = files[:-keep] if keep > 0 and len(files) > keep else []
    deleted, failed = [], []
    for p in drop:
        try:
            p.unlink()
            deleted.append(p.name)
        except Exception as exc:  # noqa: BLE001
            failed.append({"name": p.name, "error": str(exc)[:120]})
    return {"kept": len(files) - len(deleted), "deleted": deleted,
            "failed": failed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=14)
    a = ap.parse_args(argv)
    ts = time.strftime("%Y-%m-%dT%H:%M:%S")
    out = {"schema": "dgtf.backup_scheduled.v1", "ts": ts, "ok": False}
    try:
        pw, src = _load_password()
        out["password_source"] = src
        if len(pw) < 6:
            raise RuntimeError("backup password missing or too short (need >=6)")
        from dgtf_v2.backup import create_backup, verify_backup
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        r = create_backup(root=ROOT, out_dir=BACKUP_DIR, password=pw)
        p = Path(r["path"])
        v = verify_backup(p, pw)
        ok = bool(r.get("ok") and r.get("encrypted") and v.get("ok"))
        pruned = _prune(BACKUP_DIR, int(a.keep or 0))
        out.update({
            "ok": ok,
            "name": p.name,
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "files": r.get("files"),
            "encrypted": bool(r.get("encrypted")),
            "verify": v,
            "prune": pruned,
        })
        _append_log("%s %s ok=%s name=%s bytes=%s files=%s verify=%s pruned=%d"
                    % (ts, time.strftime("%Y-%m-%dT%H:%M:%S"), ok, p.name,
                       out["bytes"], out.get("files"),
                       "ok" if v.get("ok") else "FAIL", len(pruned.get("deleted") or [])))
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        _append_log("%s %s ok=False error=%s"
                    % (ts, time.strftime("%Y-%m-%dT%H:%M:%S"), out["error"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({k: out.get(k) for k in
                      ("ok", "name", "bytes", "files", "encrypted", "error")
                      if k in out}, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
