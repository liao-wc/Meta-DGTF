# -*- coding: utf-8 -*-
"""本地自主化实机验收：健康、自检、3 次自驱动任务、App UI 点击、截图。"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
OUT_JSON = ROOT / "docs" / "acceptance_local_autonomy_latest.json"
OUT_MD = ROOT / "docs" / "reports" / "local_autonomy_acceptance_20261112.md"
SHOT = ROOT / "docs" / "live_local_autonomy_acceptance_20261112.png"


def _wait_mission(mid, timeout=90):
    from dgtf_engine.sa.mission import get as mission_get
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        last = mission_get(ROOT, mid) or {}
        if str(last.get("status") or "") in ("done", "failed"):
            return last
        time.sleep(1.0)
    return last


def main():
    import agent_console as ac
    checks = []
    status = ac.local_autonomy_status()
    checks.append({"name": "local_autonomy_status", "ok": bool(status.get("ok")),
                   "detail": status.get("checks")})
    selftest = ac.local_autonomy_selftest()
    checks.append({"name": "local_selftest", "ok": bool(selftest.get("ok")),
                   "detail": {"final": selftest.get("final"),
                              "wall_s": selftest.get("wall_s")}})
    missions = []
    for i in range(3):
        row = ac.local_autonomy_mission(
            "本地自主化实机验收第 %d 轮：检查 App/DSH 守护与 mission 队列。" % (i + 1))
        got = _wait_mission(str(row.get("id") or ""), timeout=90)
        missions.append({"id": row.get("id"), "status": got.get("status"),
                         "result": str(got.get("result") or "")[:300],
                         "error": got.get("error")})
    checks.append({"name": "three_self_driven_missions",
                   "ok": len(missions) == 3 and all(
                       m.get("status") == "done" for m in missions),
                   "detail": missions})
    # 实机 UI
    ui = {"ok": False, "button": "", "message": "", "screenshot": ""}
    try:
        import live_browser
        st = live_browser.status()
        if st.get("ok"):
            live_browser.exec_js(
                "location.href=location.protocol+'//'+location.host"
                "+'/?cache=local-autonomy-acceptance';")
            time.sleep(8)
            ui["button"] = str(live_browser.exec_js(
                "return (document.getElementById('agent-local-autonomy')||{}).textContent||'';"
            ).get("result") or "")
            live_browser.exec_js(
                "var b=document.getElementById('agent-local-autonomy');"
                "if(b) b.click(); return true;")
            time.sleep(4)
            ui["message"] = str(live_browser.exec_js(
                "return (document.getElementById('agent-msg')||{}).textContent||'';"
            ).get("result") or "")
            try:
                live_browser.screenshot(str(SHOT))
                ui["screenshot"] = str(SHOT)
            except Exception:
                pass
            ui["ok"] = ("就绪" in ui["button"] and "本地自主完成" in ui["message"])
    except Exception as exc:  # noqa: BLE001
        ui["error"] = "%s: %s" % (type(exc).__name__, exc)
    checks.append({"name": "app_ui_local_autonomy", "ok": bool(ui.get("ok")),
                   "detail": ui})
    # /api/health 字段
    health_ok = False
    try:
        import ssl
        import urllib.request
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
        ctx = ssl._create_unverified_context()
        d = json.loads(urllib.request.urlopen(
            "https://127.0.0.1:8765/api/health?t=" + tok,
            context=ctx, timeout=30).read().decode())
        health_ok = bool(((d.get("local_autonomy") or {}).get("ok")))
    except Exception:
        health_ok = False
    checks.append({"name": "api_health_local_autonomy", "ok": health_ok,
                   "detail": health_ok})
    ok = all(c.get("ok") for c in checks)
    out = {"ok": ok, "checked_at": time.time(),
           "app_version": "2.11.29",
           "checks": checks,
           "acceptance": {"dsh_required": False, "remote_api_enabled": False,
                          "backend": status.get("backend"),
                          "local_llm": status.get("local_llm")}}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# 本地自主化实机验收", "", "时间：2026-11-12 16:0x", ""]
    for c in checks:
        lines.append("- [%s] %s" % ("PASS" if c.get("ok") else "FAIL", c.get("name")))
    lines += ["", "结论：%s" % ("PASS" if ok else "FAIL"), "",
              "JSON：%s" % OUT_JSON, "截图：%s" % (ui.get("screenshot") or "")]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
