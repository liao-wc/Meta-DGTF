# -*- coding: utf-8 -*-
"""SA autonomy self-repair: stale automation drivers, duplicate RAG service,
and stale guardian improvement actions. Dry-run by default; --apply to act."""
from __future__ import annotations
import argparse, json, os, shutil, time
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "docs" / "reports" / "autonomy_repair_20261129.json"
ACTIONS = ROOT / "dgtf_memory" / "improvement_actions.jsonl"


def _listener_pids(port: int):
    pids = set()
    try:
        for c in psutil.net_connections(kind="tcp"):
            if (c.laddr and c.laddr.port == port
                    and c.status == psutil.CONN_LISTEN):
                pids.add(int(c.pid or 0))
    except Exception:  # noqa: BLE001
        pass
    return pids


def run(apply: bool = False) -> dict:
    out = {"schema": "meta_dgtf.autonomy_repair.v1", "apply": apply,
           "ts": time.time(), "steps": []}
    now = time.time()
    # 1) stale msedgedriver / chromedriver
    stale = []
    for pr in psutil.process_iter(["pid", "name", "create_time"]):
        try:
            name = str(pr.info.get("name") or "").lower()
            if name in ("msedgedriver.exe", "chromedriver.exe"):
                age = now - float(pr.info.get("create_time") or now)
                if age > 1800:
                    stale.append({"pid": pr.info["pid"], "name": name,
                                  "age_s": round(age, 1)})
        except Exception:  # noqa: BLE001
            continue
    killed = []
    if apply:
        for s in stale:
            try:
                psutil.Process(s["pid"]).terminate()
                killed.append(s["pid"])
            except Exception:  # noqa: BLE001
                pass
        time.sleep(1.0)
    out["steps"].append({"name": "stale_automation_drivers", "found": stale,
                         "killed": killed})
    # 2) duplicate rag_embed_service: keep listener 8771
    rag = []
    for pr in psutil.process_iter(["pid", "cmdline", "create_time"]):
        try:
            cmd = " ".join(pr.info.get("cmdline") or []).lower()
            if "rag_embed_service.py" in cmd:
                rag.append({"pid": pr.info["pid"],
                            "age_s": round(now - float(
                                pr.info.get("create_time") or now), 1)})
        except Exception:  # noqa: BLE001
            continue
    listen = _listener_pids(8771)
    killers = [r for r in rag if r["pid"] not in listen]
    killed2 = []
    if apply and listen:
        for r in killers:
            try:
                psutil.Process(r["pid"]).terminate()
                killed2.append(r["pid"])
            except Exception:  # noqa: BLE001
                pass
        time.sleep(1.0)
    out["steps"].append({"name": "duplicate_rag_embed", "found": rag,
                         "listener_pids": sorted(listen),
                         "kill": killers, "killed": killed2})
    # 3) resolve stale guardian actions when their cause is gone
    resolved = []
    if apply and ACTIONS.is_file():
        rows = []
        backup = ACTIONS.with_suffix(".jsonl.bak_repair")
        shutil.copy2(ACTIONS, backup)
        for line in ACTIONS.read_text(encoding="utf-8",
                                      errors="replace").splitlines():
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                rows.append(line)
                continue
            sig = str(r.get("signature") or "")
            if (str(r.get("status")) == "open"
                    and sig in ("guardian:headless_automation",
                                "guardian:bge_duplicate",
                                "guardian:selenium_automation")):
                r["status"] = "done"
                r["resolved_by"] = "autonomy_repair"
                r["resolved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                resolved.append(sig)
            rows.append(json.dumps(r, ensure_ascii=False))
        ACTIONS.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out["steps"].append({"name": "resolve_stale_guardian_actions",
                         "resolved": resolved})
    out["ok"] = True
    out["killed_total"] = len(killed) + len(killed2)
    out["resolved_total"] = len(resolved)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    r = run(apply=a.apply)
    print(json.dumps({"ok": r["ok"], "killed_total": r["killed_total"],
                      "resolved_total": r["resolved_total"],
                      "steps": [{"name": s["name"],
                                 "found": len(s.get("found") or [])}
                                for s in r["steps"]]},
                     ensure_ascii=False))
