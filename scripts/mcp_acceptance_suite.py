# -*- coding: utf-8 -*-
"""MCP acceptance suite: external client + App endpoints + desktop chain."""
from __future__ import annotations
import json, ssl, subprocess, sys, urllib.request
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"

def endpoint(path):
    body = {"path": str(ROOT / path)}
    req = urllib.request.Request(
        BASE + "/api/agent/mcp/test?t=" + TOKEN,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=90) as r:
        return json.loads(r.read().decode())

def run_script(args):
    p = subprocess.run([sys.executable, "-u", *args], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180)
    return p

out = {}
p = run_script([str(ROOT / "scripts" / "mcp_external_client.py"),
                str(ROOT / "configs" / "mcp_desktop.json"),
                "desktop_windows", "{}"])
try:
    d = json.loads(p.stdout)
    out["external_client"] = {"ok": bool(d.get("ok")),
                              "tools": len(d.get("tools") or [])}
except Exception:  # noqa: BLE001
    out["external_client"] = {"ok": False, "stderr": (p.stderr or "")[:300]}

try:
    a = endpoint("configs/mcp_sa.json")
    out["app_sa"] = {"ok": bool(a.get("ok")), "count": a.get("count")}
except Exception as exc:  # noqa: BLE001
    out["app_sa"] = {"ok": False, "error": str(exc)[:200]}
try:
    b = endpoint("configs/mcp_desktop.json")
    out["app_desktop"] = {"ok": bool(b.get("ok")), "count": b.get("count")}
except Exception as exc:  # noqa: BLE001
    out["app_desktop"] = {"ok": False, "error": str(exc)[:200]}

p = run_script([str(ROOT / "scripts" / "desktop_chain_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "desktop_chain_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["desktop_chain"] = {"ok": bool(d.get("ok")),
                            "ocr_token": d.get("ocr_token")}
except Exception:  # noqa: BLE001
    out["desktop_chain"] = {"ok": False, "stderr": (p.stderr or "")[:300]}

out["desktop_uia"] = {"ok": False}
for _attempt in range(2):
    p = run_script([str(ROOT / "scripts" / "desktop_uia_acceptance.py")])
    try:
        d = json.loads((ROOT / "docs" / "reports" /
                        "desktop_uia_acceptance_20261129.json").read_text(
                            encoding="utf-8"))
        out["desktop_uia"] = {"ok": bool(d.get("ok")),
                              "tree_count": d.get("tree_count"),
                              "set_method": d.get("set_method")}
    except Exception:  # noqa: BLE001
        out["desktop_uia"] = {"ok": False,
                              "stderr": (p.stderr or "")[:300]}
    if out["desktop_uia"].get("ok"):
        break
    import time as _t
    _t.sleep(1.5)

p = run_script([str(ROOT / "scripts" / "desktop_office_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "desktop_office_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["desktop_office"] = {"ok": bool(d.get("ok")),
                             "excel_read": d.get("excel_read"),
                             "word_read": str(d.get("word_read") or "")[:40]}
except Exception:  # noqa: BLE001
    out["desktop_office"] = {"ok": False,
                             "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "desktop_record_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "desktop_record_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["desktop_record"] = {"ok": bool(d.get("ok")),
                             "clip_bytes": d.get("clip_bytes"),
                             "long_bytes": d.get("long_bytes")}
except Exception:  # noqa: BLE001
    out["desktop_record"] = {"ok": False,
                             "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "closed_loop_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "closed_loop_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["closed_loop"] = {"ok": bool(d.get("ok")),
                          "file_write_verified": d.get("file_write_verified"),
                          "cmd_verified": d.get("cmd_verified")}
except Exception:  # noqa: BLE001
    out["closed_loop"] = {"ok": False,
                          "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "mutual_supervision_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "mutual_supervision_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["mutual_supervision"] = {"ok": bool(d.get("ok")),
                                 "agent_report_ok": d.get("agent_report_ok"),
                                 "backend_record_ok": d.get("backend_record_ok")}
except Exception:  # noqa: BLE001
    out["mutual_supervision"] = {"ok": False,
                                 "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "desktop_context_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "desktop_context_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["desktop_context"] = {"ok": bool(d.get("ok")),
                              "foreground": (d.get("foreground") or {}).get("title"),
                              "windows_n": d.get("windows_n")}
except Exception:  # noqa: BLE001
    out["desktop_context"] = {"ok": False,
                              "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "evolution_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "evolution_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["evolution"] = {"ok": bool(d.get("ok")),
                        "generation": d.get("generation"),
                        "desktop_count": d.get("desktop_count")}
except Exception:  # noqa: BLE001
    out["evolution"] = {"ok": False,
                        "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "cloud_arm_verify.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "cloud_arm_verify_20261129.json").read_text(
                        encoding="utf-8"))
    out["cloud_arm"] = {"ok": bool(d.get("ok")),
                        "direct_model": (d.get("direct") or {}).get("model"),
                        "direct_tokens": ((d.get("direct") or {}).get(
                            "usage") or {}).get("total_tokens"),
                        "plan_arm": (d.get("planner") or {}).get("arm"),
                        "plan_tokens": ((d.get("planner") or {}).get(
                            "usage") or {}).get("total_tokens")}
except Exception:  # noqa: BLE001
    out["cloud_arm"] = {"ok": False,
                        "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "mcp_browser_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "mcp_browser_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["browser_internet"] = {"ok": bool(d.get("ok")),
                               "tools": d.get("tools"),
                               "title": (d.get("goto") or {}).get("title"),
                               "url": (d.get("goto") or {}).get("url")}
except Exception:  # noqa: BLE001
    out["browser_internet"] = {"ok": False,
                               "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" /
                      "desktop_parallel_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "desktop_parallel_acceptance_20261129.json").read_text(
                        encoding="utf-8"))
    out["desktop_parallel"] = {"ok": bool(d.get("ok")),
                               "count": d.get("count"),
                               "window_count": (d.get("cross_check") or {}).get(
                                   "window_count"),
                               "process_count": (d.get("cross_check") or {}).get(
                                   "process_count")}
except Exception:  # noqa: BLE001
    out["desktop_parallel"] = {"ok": False,
                               "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "hybrid_shared_task.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "hybrid_shared_task_20261129.json").read_text(
                        encoding="utf-8"))
    out["hybrid_shared_task"] = {
        "ok": bool(d.get("ok")), "task_id": d.get("task_id"),
        "det": (d.get("deterministic") or {}).get("verdict"),
        "cloud": (d.get("cloud") or {}).get("verdict"),
        "cloud_tokens": ((d.get("cloud") or {}).get("usage") or {}).get(
            "total_tokens")}
except Exception:  # noqa: BLE001
    out["hybrid_shared_task"] = {"ok": False,
                                 "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "hybrid_shared_task.py"),
                "--kind", "file"])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "hybrid_shared_file_20261129.json").read_text(
                        encoding="utf-8"))
    out["hybrid_file"] = {
        "ok": bool(d.get("ok")), "task_id": d.get("task_id"),
        "det": (d.get("deterministic") or {}).get("verdict"),
        "cloud": (d.get("cloud") or {}).get("verdict"),
        "reassigned": (d.get("deterministic") or {}).get("reassigned")}
except Exception:  # noqa: BLE001
    out["hybrid_file"] = {"ok": False,
                          "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "sa_cleanup.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "sa_cleanup_20261129.json").read_text(encoding="utf-8"))
    out["cleanup"] = {"ok": bool(d.get("ok", True)),
                      "removed_files": len(d.get("removed_files") or []),
                      "closed_tabs": len(d.get("closed_tabs") or []),
                      "closed_notepad": len(d.get("closed_notepad") or [])}
except Exception:  # noqa: BLE001
    out["cleanup"] = {"ok": False,
                      "stderr": (p.stderr or "")[:300]}

p = run_script([str(ROOT / "scripts" / "shared_mcp_acceptance.py")])
try:
    d = json.loads((ROOT / "docs" / "reports" /
                    "shared_mcp_acceptance_20261130.json").read_text(
                        encoding="utf-8"))
    out["shared_mcp"] = {"ok": bool(d.get("ok")),
                         "tools": list((d.get("tools") or {}).keys())}
except Exception:  # noqa: BLE001
    out["shared_mcp"] = {"ok": False,
                         "stderr": (p.stderr or "")[:300]}

out["ok"] = all(v.get("ok") for v in out.values() if isinstance(v, dict))
dst = ROOT / "docs" / "reports" / "mcp_acceptance_suite_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
