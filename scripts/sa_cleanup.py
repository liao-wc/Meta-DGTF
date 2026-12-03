# -*- coding: utf-8 -*-
"""Post-run cleanup: test-owned tabs/windows/files/drivers only."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "reports" / "sa_cleanup_20261129.json"
TEST_TMP = ["mcp_uia_accept_*.txt", "mcp_chain_script.txt",
            "hybrid_file_task.txt", "win_lifecycle.txt",
            "context_test.txt", "closed_loop_accept.txt"]

def main() -> int:
    out = {"ok": True, "closed_tabs": [], "closed_notepad": [],
           "removed_files": [], "killed_drivers": []}
    # 1) test-owned Edge tabs only (example.com / Example Domain)
    try:
        from dgtf_engine.sa import browser_mcp
        rows = (browser_mcp.tabs() or {}).get("result") or []
        for t in rows:
            url = str(t.get("url") or "")
            title = str(t.get("title") or "")
            if ("example.com" in url
                    or title.lower().startswith("example domain")):
                tid = t.get("tab_id") or t.get("id")
                if tid:
                    r = browser_mcp.close_tab(int(tid))
                    out["closed_tabs"].append(
                        {"tab_id": tid, "ok": bool(r.get("ok"))})
    except Exception as exc:  # noqa: BLE001
        out["tabs_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    # 2) test-owned Notepad windows
    try:
        for pr in psutil.process_iter(["pid", "name"]):
            if str(pr.info.get("name") or "").lower() != "notepad.exe":
                continue
            try:
                title = str(pr.window_title() or "")
            except Exception:  # noqa: BLE001
                title = ""
            if "mcp_uia_accept" in title or "mcp_chain_script" in title:
                pr.terminate()
                out["closed_notepad"].append(pr.pid)
    except Exception as exc:  # noqa: BLE001
        out["notepad_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    # 3) test temp files
    for pat in TEST_TMP:
        for p in (ROOT / "tmp").glob(pat):
            try:
                p.unlink()
                out["removed_files"].append(p.name)
            except Exception:  # noqa: BLE001
                pass
    # 4) stale automation drivers >30min
    now = time.time()
    for pr in psutil.process_iter(["pid", "name", "create_time"]):
        try:
            if str(pr.info.get("name") or "").lower() in (
                    "msedgedriver.exe", "chromedriver.exe"):
                if now - float(pr.info.get("create_time") or now) > 1800:
                    pr.terminate()
                    out["killed_drivers"].append(pr.info["pid"])
        except Exception:  # noqa: BLE001
            pass
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: out[k] for k in (
        "closed_tabs", "closed_notepad", "removed_files",
        "killed_drivers")}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
