# -*- coding: utf-8 -*-
"""Click App stats export and verify the CSV download."""
import json, shutil, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
DL = ROOT / "_audit_tmp" / "stats_csv_e2e"
if DL.is_dir():
    shutil.rmtree(DL, ignore_errors=True)
DL.mkdir(parents=True, exist_ok=True)
out = {"ok": False, "steps": []}
d = None
try:
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    opts.add_experimental_option("prefs", {
        "download.default_directory": str(DL),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
    })
    d = webdriver.Edge(options=opts)
    def step(name, ok, detail=""):
        out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:500]})
        if not ok:
            raise AssertionError(name + ": " + str(detail))
    d.get("https://127.0.0.1:8765/?t=" + TOK + "&e2e=1")
    WebDriverWait(d, 25).until(lambda x: x.find_elements(By.ID, "pill-dgtf-agent"))
    d.execute_script("openSheet('view-agent')")
    WebDriverWait(d, 15).until(lambda x: x.find_elements(By.ID, "view-agent"))
    d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
    WebDriverWait(d, 10).until(lambda x: x.find_elements(By.ID, "dgtf-agent-stats-export"))
    d.execute_script("document.querySelector('#dgtf-agent-stats-export').click()")
    deadline = time.time() + 25
    got = None
    while time.time() < deadline:
        files = [f for f in DL.glob("*.csv") if f.is_file()]
        if files:
            got = files[-1]
            break
        time.sleep(0.5)
    step("csv_downloaded", got is not None, "files=%s" % [f.name for f in DL.glob('*')])
    text = got.read_text(encoding="utf-8", errors="replace")
    header = text.splitlines()[0] if text else ""
    step("csv_header", "day,session_id,status,tokens,calls,cache_hits,cost_cny,task" in header, header)
    out["file"] = str(got)
    out["bytes"] = got.stat().st_size
    out["ok"] = True
except Exception as exc:  # noqa: BLE001
    out["error"] = "%s: %s" % (type(exc).__name__, exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
(ROOT / "docs" / "agent_stats_csv_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:3000])
raise SystemExit(0 if out["ok"] else 1)
