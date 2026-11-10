# -*- coding: utf-8 -*-
"""Full-chain E2E: App -> Agent -> V2 engine -> state machine -> review."""
import json, ssl, sys, urllib.request, http.cookiejar
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
ctx = ssl._create_unverified_context()
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                 urllib.request.HTTPSHandler(context=ctx))
def req(path, data=None, timeout=120):
    b = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if b is not None else {}
    r = op.open(urllib.request.Request(BASE + path + "?t=" + TOK, data=b, headers=h,
                                       method="POST" if b is not None else "GET"), timeout=timeout)
    return json.loads(r.read().decode("utf-8", "replace"))

checks = []
def add(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})

try:
    h = req("/api/health")
    add("app_health", h.get("app", {}).get("version") == "2.4.70" or bool(h.get("app", {}).get("version")),
        h.get("app", {}).get("version"))
    t = req("/api/agent/team/health")
    add("agent_team", bool(t.get("version")), t.get("version"))
    fc = req("/api/agent/fullchain")
    c = fc.get("components") or {}
    add("fullchain_ok", fc.get("ok") is True, fc.get("chain"))
    add("v2_engine_review", bool((c.get("v2_engine") or {}).get("final_review")), c.get("v2_engine"))
    add("state_machine_review", bool((c.get("v2_engine") or {}).get("state_machine_review")), "")
    add("agent_component", bool((c.get("agent") or {}).get("ok")), (c.get("agent") or {}).get("version"))
    add("review_stats", (c.get("review") or {}).get("ok") is True, c.get("review"))
    caps = req("/api/agent/capabilities")
    add("mainchain_capability", "mainchain_final_review" in (caps.get("features") or []), len(caps.get("features") or []))
except Exception as exc:  # noqa: BLE001
    add("http_chain", False, "%s: %s" % (type(exc).__name__, exc))

try:
    sys.path.insert(0, str(ROOT / "dgtf_engine"))
    from dgtf_v2.final_review import review_and_repair
    from dgtf_v2.layer_state_machine import LayerScheduler
    calls = {"n": 0}
    def review(ans):
        calls["n"] += 1
        return "复核未通过：答案不完整。" if calls["n"] == 1 else "复核通过：任务已完成。"
    def repair(ans, rv):
        return ans + "\n补充关键步骤。"
    out = review_and_repair("全链路测试", "原答案", review, repair)
    add("final_review_loop", out.get("ok") and out.get("review_repairs") == 1, out)
    sm = LayerScheduler("全链路测试")
    sm.note_review(out)
    add("state_machine_note", bool(sm.snapshot().get("review", {}).get("ok")), "")
except Exception as exc:  # noqa: BLE001
    add("v2_import", False, "%s: %s" % (type(exc).__name__, exc))

ok = all(x["ok"] for x in checks)
out = {"schema": "meta_dgtf.v2_fullchain_e2e.v1", "ok": ok,
       "checks": checks}
(ROOT / "docs" / "super_agent_v2_fullchain_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok, "checks": [{"name": x["name"], "ok": x["ok"]} for x in checks]},
                 ensure_ascii=False))
raise SystemExit(0 if ok else 1)
