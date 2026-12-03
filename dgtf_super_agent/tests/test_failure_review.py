# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path

os.environ.setdefault("DGTF_WEB_RESEARCH", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import chat_orchestrator as co  # noqa: E402


def test_failure_review_task(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory" / "learning").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning" / "lessons.jsonl").write_text(
        '{"product":"p1","ok":false,"failed_stages":["quality"],"rounds":2}\n',
        encoding="utf-8")
    r = co.try_local_task("失败复盘")
    assert r and r.get("ok")
    assert r.get("failed") == 1
    assert (tmp_path / r["evidence"]).is_file()

def test_delivery_tech_brief(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "tb-demo"
    (proj / "docs").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning" / "research_notes.jsonl").write_text(
        '{"question":"react vite","repos":["vitejs/vite"]}\n', encoding="utf-8")
    r = co._delivery_tech_brief(proj, {"spec": "react vite python"}, {"items": [
        {"repo": "vitejs/vite", "stars": 1, "license": "MIT",
         "url": "https://github.com/vitejs/vite"}]})
    assert r["ok"]
    txt = (proj / "docs" / "TECH_BRIEF.md").read_text(encoding="utf-8")
    assert "Vite 官方文档" in txt and "react vite" in txt

def test_failure_repair_task(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "fr-demo"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "BASELINE_APPROVED.json").write_text("{}", encoding="utf-8")
    (proj / "docs" / "TASKS.json").write_text(
        json.dumps({"tasks": []}), encoding="utf-8")
    (tmp_path / "dgtf_memory" / "learning").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning" / "lessons.jsonl").write_text(
        json.dumps({"product": "fr-demo", "ok": False,
                    "failed_stages": ["quality"]}) + "\n", encoding="utf-8")
    r = co.try_local_task("失败修复 projects/fr-demo")
    assert r and r.get("ok"), r
    assert r.get("gate_id")
    td = json.loads((proj / "docs" / "TASKS.json").read_text(encoding="utf-8"))
    assert td.get("baseline_status") == "iteration_approved"

def test_delivery_research_decisions(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "rd-demo"
    (proj / "docs").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning" / "research_notes.jsonl").write_text(
        '{"question":"react","repos":["vitejs/vite"]}\n', encoding="utf-8")
    r = co._delivery_research_decisions(
        proj, {"spec": "react 全栈"}, {"items": [
            {"repo": "makeplane/plane", "license": "AGPL-3.0",
             "url": "https://github.com/makeplane/plane"}]}, True)
    assert r["ok"] and r["license_risks"] == 1
    assert (proj / "docs" / "RESEARCH_DECISIONS.json").is_file()
    assert "AGPL" in (proj / "docs" / "RESEARCH_DECISIONS.md").read_text(encoding="utf-8")

def test_delivery_stack_check_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    assert co._delivery_stack_check({"spec": "React + Vite + TS"})["ok"]
    bad = co._delivery_stack_check({"spec": "使用 Vue 3 开发"})
    assert not bad["ok"] and "Vue" in bad["unsupported"]
    proj = tmp_path / "projects" / "vue-demo"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "BASELINE_APPROVED.json").write_text("{}", encoding="utf-8")
    (proj / "docs" / "TASKS.json").write_text('{"tasks": []}', encoding="utf-8")
    (proj / "docs" / "PRODUCT_SPEC.md").write_text("使用 Vue 3 开发", encoding="utf-8")
    r = co.try_local_task("自主交付 projects/vue-demo")
    assert r and r.get("error") == "unsupported_stack"

def test_augment_tasks_from_decisions():
    base = [{"id": "T1", "title": "核心", "target": "src/App.tsx"}]
    aug = co._augment_tasks_from_decisions(base, True, {"ok": True})
    ids = [t["id"] for t in aug]
    assert "R1" in ids and "R2" in ids
    web = co._augment_tasks_from_decisions(base, False, {"ok": True})
    assert "R1" not in [t["id"] for t in web]
    assert any(t["id"] == "R2" for t in web)

def test_dependency_gate(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "dep-demo"
    (proj / "docs").mkdir(parents=True)
    (proj / "package.json").write_text('{"dependencies": {}}', encoding="utf-8")
    monkeypatch.setattr(co, "_npm_meta", lambda n: {
        "ok": True, "package": n, "latest": "6.0.0", "license": "MIT",
        "repository": "https://github.com/x/y", "deprecated": False})
    r = co.try_local_task("依赖提案 projects/dep-demo：react-router-dom")
    assert r and r.get("ok"), r
    gate = r["gate_id"]
    c = co.try_local_task("确认依赖 " + gate)
    assert c and c.get("ok"), c
    pj = json.loads((proj / "package.json").read_text(encoding="utf-8"))
    assert pj["dependencies"]["react-router-dom"] == "^6.0.0"

def test_iteration_gate_sa_takeover(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "it-auto"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "BASELINE_APPROVED.json").write_text("{}", encoding="utf-8")
    (proj / "docs" / "TASKS.json").write_text(
        json.dumps({"tasks": []}), encoding="utf-8")
    r = co.try_local_task("产品迭代 projects/it-auto：增加重置按钮")
    assert r and r.get("ok"), r
    assert r.get("auto_approved") is True
    td = json.loads((proj / "docs" / "TASKS.json").read_text(encoding="utf-8"))
    assert td.get("baseline_status") == "iteration_approved"
    assert (proj / "docs" / "ITERATION_APPROVED.json").is_file()
    g = json.loads((tmp_path / "dgtf_memory" / "product_gates" /
                    (r["gate_id"] + ".json")).read_text(encoding="utf-8"))
    assert g.get("approved_by") == "sa_autonomous_iteration"

def test_delivery_web_brief(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setenv("DGTF_WEB_RESEARCH", "1")
    from dgtf_super_agent.src import web_research as wr
    monkeypatch.setattr(wr, "web_search",
                        lambda q, limit=6: {"ok": True, "engine": "deepseek_search",
                                            "results": [{"title": "Docs",
                                                         "url": "https://docs.python.org/3/library/asyncio.html"}]})
    monkeypatch.setattr(wr, "fetch_page",
                        lambda u, max_chars=5000: {"ok": True, "url": u,
                                                   "title": "Docs",
                                                   "text": "official best practices",
                                                   "engine": "deepseek_fetch"})
    proj = tmp_path / "projects" / "webr-demo"
    (proj / "docs").mkdir(parents=True)
    r = co._delivery_web_brief(proj, {"spec": "python api"}, "")
    assert r["ok"] and r["pages"] == 1
    assert (proj / "docs" / "WEB_RESEARCH.md").is_file()

def test_dependency_auto_install(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "auto-dep"
    (proj / "docs").mkdir(parents=True)
    (proj / "package.json").write_text('{"dependencies": {}}', encoding="utf-8")
    monkeypatch.setattr(co, "_npm_meta", lambda n: {
        "ok": True, "package": n, "latest": "2.0.0", "license": "MIT",
        "repository": "https://github.com/x/y", "deprecated": False})
    called = {"n": 0}
    def fake_install(p, timeout=180):
        called["n"] += 1
        return {"ok": True, "code": 0, "output": "installed"}
    monkeypatch.setattr(co, "_pnpm_install", fake_install)
    r = co.try_local_task("依赖自动安装 projects/auto-dep：is-number")
    assert r and r.get("ok"), r
    assert r.get("detail") == "dependency_auto_installed"
    assert called["n"] == 1
    pj = json.loads((proj / "package.json").read_text(encoding="utf-8"))
    assert pj["dependencies"]["is-number"] == "^2.0.0"

def test_delivery_dependency_suggestions(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setenv("DGTF_WEB_RESEARCH", "1")
    monkeypatch.setenv("DGTF_DEP_SUGGEST", "1")
    monkeypatch.setattr(co, "_npm_search", lambda q, size=5: {
        "ok": True, "objects": [
            {"name": "react-router-dom", "version": "7.0.0",
             "license": "MIT", "description": "router"},
            {"name": "risky", "version": "1.0.0",
             "license": "GPL-3.0", "description": "x"}]})
    proj = tmp_path / "projects" / "deps-demo"
    (proj / "docs").mkdir(parents=True)
    r = co._delivery_dependency_suggestions(
        proj, {"spec": "react router ui"}, {"items": []})
    assert r["ok"] and r["packages"] == 2
    import json
    d = json.loads((proj / "docs" / "DEPENDENCY_PROPOSALS.json").read_text(encoding="utf-8"))
    assert d["proposals"][0]["auto_install_eligible"] is True
    assert d["proposals"][1]["risk"] == "review"

def test_autonomy_policy_auto_baseline_and_signoff(tmp_path, monkeypatch):
    import json, shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "autonomy_policy.json").write_text(
        json.dumps({"mode": "autonomous", "allow_auto_baseline": True,
                    "allow_auto_final_signoff": True,
                    "auto_tiers": ["low", "medium"]}), encoding="utf-8")
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    shutil.rmtree(tmp_path / "projects" / "auto-demo", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：auto-demo")
    assert a and a.get("ok")
    assert a.get("auto_approved") is True
    proj = tmp_path / "projects" / "auto-demo"
    assert (proj / "docs" / "BASELINE_APPROVED.json").is_file()
    td = json.loads((proj / "docs" / "TASKS.json").read_text(encoding="utf-8"))
    assert td.get("baseline_status") == "baseline_auto_approved"
    gate = "abcdef0123456789"
    gdir = tmp_path / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / (gate + ".json")).write_text(json.dumps({
        "schema": "dgtf.product.final_gate.v1", "gate_id": gate,
        "kind": "final_acceptance", "product": "auto-demo",
        "status": "pending_human_signoff", "auto_ok": True,
        "artifact": "projects/auto-demo", "irreversible": True}),
        encoding="utf-8")
    s = co._product_final_signoff_task("最终确认验收 " + gate, auto=True)
    assert s and s.get("ok") and s.get("signed_by") == "sa_autonomy_policy"
    assert (proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json").is_file()

def test_autonomy_dashboard_and_revoke(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory" / "autonomy").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "autonomy_policy.json").write_text(
        json.dumps({"mode": "autonomous", "allow_auto_baseline": True,
                    "allow_auto_final_signoff": True}), encoding="utf-8")
    (tmp_path / "dgtf_memory" / "autonomy" / "auto_decisions.jsonl").write_text(
        json.dumps({"event": "auto_final_signoff"}) + "\n", encoding="utf-8")
    proj = tmp_path / "projects" / "rev-demo"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json").write_text(
        json.dumps({"gate_id": "abcdef0123456789"}), encoding="utf-8")
    gdir = tmp_path / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    gate = "abcdef0123456789"
    (gdir / (gate + ".json")).write_text(json.dumps({
        "schema": "dgtf.product.final_gate.v1", "gate_id": gate,
        "product": "rev-demo", "status": "signed",
        "signed_by": "sa_autonomy_policy", "artifact": "projects/rev-demo"}),
        encoding="utf-8")
    d = co.try_local_task("自主运行面板")
    assert d and d.get("ok")
    assert d["dashboard"]["decision_events"].get("auto_final_signoff") == 1
    r = co.try_local_task("撤销自动签署 " + gate)
    assert r and r.get("ok")
    g = json.loads((gdir / (gate + ".json")).read_text(encoding="utf-8"))
    assert g["status"] == "revoked"
    assert not (proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json").exists()
    assert (proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.revoked.json").is_file()

def test_risk_tiers_and_cooling(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "autonomy_policy.json").write_text(
        json.dumps({"mode": "autonomous", "allow_auto_baseline": True,
                    "allow_auto_final_signoff": True,
                    "auto_tiers": ["low", "medium"], "cooling_hours": 24}),
        encoding="utf-8")
    proj = tmp_path / "projects" / "cool-demo"
    (proj / "docs").mkdir(parents=True)
    r = co._autonomy_risk(proj, "登录 认证 简单网页")
    assert r["level"] == "medium"
    assert co._autonomy_tier_allowed(r)
    assert co._autonomy_risk(proj, "支付 转账")["level"] == "high"
    gate = "1234567890abcdef"
    gdir = tmp_path / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / (gate + ".json")).write_text(json.dumps({
        "schema": "dgtf.product.final_gate.v1", "gate_id": gate,
        "kind": "final_acceptance", "product": "cool-demo",
        "status": "pending_human_signoff", "auto_ok": True,
        "artifact": "projects/cool-demo", "irreversible": True}),
        encoding="utf-8")
    s = co._product_final_signoff_task("最终确认验收 " + gate, auto=True)
    assert s and s.get("ok") and s.get("status") == "signed_cooling"
    f = co._autonomy_finalize_cooling_task("冷静期固化 " + gate)
    assert f and not f.get("ok") and f.get("error") == "cooling_not_expired"
    rev = co._autonomy_revoke_task("撤销自动签署 " + gate)
    assert rev and rev.get("ok")


def test_high_risk_sandbox_double_review(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    s = co.try_local_task("高风险沙箱：执行云部署并删除旧数据")
    assert s and s.get("ok")
    gate = s["gate_id"]
    r1 = co.try_local_task("高风险复核 " + gate + " --reviewer alice")
    assert r1 and r1.get("review_stage") == 1
    nonce = r1.get("nonce")
    r2 = co.try_local_task("高风险复核 " + gate + " --reviewer bob --nonce " + nonce)
    assert r2 and r2.get("status") == "double_approved"
    g = json.loads((tmp_path / "dgtf_memory" / "high_risk_sandbox" /
                    (gate + ".json")).read_text(encoding="utf-8"))
    assert g["status"] == "double_approved"
    assert len(g["reviews"]) == 2

def test_risk_security_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "sec-demo"
    (proj / "src").mkdir(parents=True)
    (proj / "docs").mkdir(parents=True)
    (proj / "src" / "App.tsx").write_text(
        "const k = 'sk-abcdefghijklmnop'\nconst x = eval('1+1')\n",
        encoding="utf-8")
    r = co._risk_security_gate(proj, {"level": "medium", "reasons": []})
    assert r["ok"] is False
    names = {c["name"]: c["ok"] for c in r["checks"]}
    assert names["no_hardcoded_secrets"] is False
    assert names["no_dangerous_dom"] is False

def test_cooling_scan_finalizes_expired(tmp_path, monkeypatch):
    import json, time
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "due-demo"
    (proj / "docs").mkdir(parents=True)
    gate = "fedcba9876543210"
    gdir = tmp_path / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    past = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 60))
    (gdir / (gate + ".json")).write_text(json.dumps({
        "schema": "dgtf.product.final_gate.v1", "gate_id": gate,
        "product": "due-demo", "status": "signed_cooling",
        "signed_by": "sa_autonomy_policy", "cooling_until": past,
        "artifact": "projects/due-demo"}), encoding="utf-8")
    r = co.try_local_task("冷静期扫描")
    assert r and r.get("ok")
    assert gate in (r.get("finalized") or [])
    g = json.loads((gdir / (gate + ".json")).read_text(encoding="utf-8"))
    assert g["status"] == "signed"

def test_self_release_request_and_status(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_app").mkdir(parents=True)
    (tmp_path / "dgtf_app" / "server.py").write_text(
        'APP_VERSION = "2.16.403"\n', encoding="utf-8")
    r = co.try_local_task("自发布请求 2.16.404 修复面板")
    assert r and r.get("ok")
    req = json.loads((tmp_path / "dgtf_memory" / "autonomy" /
                     "self_release_request.json").read_text(encoding="utf-8"))
    assert req["version"] == "2.16.404"
    s = co.try_local_task("自发布状态")
    assert s and s.get("ok") and s["request"]["version"] == "2.16.404"

def test_self_release_rollback_request(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    snap = tmp_path / "dgtf_memory" / "autonomy" / "release_snapshots" / "20261202_230517"
    snap.mkdir(parents=True)
    (snap / "MANIFEST.json").write_text('{"files": []}', encoding="utf-8")
    r = co.try_local_task("回滚上一版本")
    assert r and r.get("ok")
    req = json.loads((tmp_path / "dgtf_memory" / "autonomy" /
                     "self_release_request.json").read_text(encoding="utf-8"))
    assert req["action"] == "rollback"
    assert req["snapshot"] == "20261202_230517"

def test_release_snapshots_task(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    snap = tmp_path / "dgtf_memory" / "autonomy" / "release_snapshots" / "20261202_230900"
    (snap / "dgtf_app").mkdir(parents=True)
    (snap / "MANIFEST.json").write_text('{"files": ["a"]}', encoding="utf-8")
    (snap / "dgtf_app" / "server.py").write_text(
        'APP_VERSION = "2.16.405"\n', encoding="utf-8")
    (tmp_path / "dgtf_app").mkdir()
    (tmp_path / "dgtf_app" / "server.py").write_text(
        'APP_VERSION = "2.16.406"\n', encoding="utf-8")
    r = co.try_local_task("发布快照")
    assert r and r.get("ok")
    assert r["current"] == "2.16.406"
    assert r["snapshots"][0]["snapshot"] == "20261202_230900"
    assert r["snapshots"][0]["version"] == "2.16.405"

def test_release_diff_and_history(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    auto = tmp_path / "dgtf_memory" / "autonomy"
    s1 = auto / "release_snapshots" / "20261202_230900"
    s2 = auto / "release_snapshots" / "20261202_231200"
    for d, txt in ((s1, "old"), (s2, "new")):
        (d / "dgtf_app").mkdir(parents=True)
        (d / "MANIFEST.json").write_text('{"files": []}', encoding="utf-8")
        (d / "dgtf_app" / "server.py").write_text("x = '" + txt + "'\n", encoding="utf-8")
    (tmp_path / "dgtf_app").mkdir()
    (tmp_path / "dgtf_app" / "server.py").write_text("x = 'new'\n", encoding="utf-8")
    r = co.try_local_task("快照差异 20261202_230900 20261202_231200")
    assert r and r.get("ok")
    assert r["diff"]["changes"][0]["change"] == "modified"
    rec = auto / "self_release_receipts"
    rec.mkdir(parents=True)
    (rec / "a.json").write_text(json.dumps({
        "request": {"action": "release", "version": "2.16.405"},
        "result": {"ok": True, "target": "2.16.405"}}), encoding="utf-8")
    h = co.try_local_task("发布历史")
    assert h and h.get("ok") and h["history"][0]["target"] == "2.16.405"

def test_release_policy_and_drill(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory").mkdir(parents=True)
    r = co.try_local_task("自发布策略 disabled")
    assert r and r.get("mode") == "disabled"
    r = co.try_local_task("自发布策略 auto")
    assert r and r.get("mode") == "auto"
    snap = tmp_path / "dgtf_memory" / "autonomy" / "release_snapshots" / "20261202_231200"
    (snap / "dgtf_app").mkdir(parents=True)
    (snap / "MANIFEST.json").write_text('{"files": ["dgtf_app/server.py"]}', encoding="utf-8")
    (snap / "dgtf_app" / "server.py").write_text('APP_VERSION = "2.16.407"\n', encoding="utf-8")
    d = co.try_local_task("回滚演练 20261202_231200")
    assert d and d.get("ok")
    assert d["drill"]["production_touched"] is False
    assert d["drill"]["compile_ok"] is True

def test_project_memory_and_proactive(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "mem-demo"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "PRODUCT_SPEC.md").write_text(
        "技术栈：React\n", encoding="utf-8")
    (proj / "docs" / "TASKS.json").write_text(json.dumps({
        "tasks": [{"id": "T1", "title": "x", "status": "pending"}]}),
        encoding="utf-8")
    r = co.try_local_task("项目记忆 mem-demo")
    assert r and r.get("ok") and r["projects"][0]["name"] == "mem-demo"
    p = co.try_local_task("主动巡检")
    assert p and p.get("ok")
    kinds = {x["kind"] for x in (p.get("proposals") or [])}
    assert "baseline_missing" in kinds

def test_portfolio_template_daily_and_proposal_exec(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    auto = tmp_path / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True)
    (auto / "proactive_proposals.json").write_text(json.dumps({
        "proposals": [
            {"priority": "P1", "kind": "ecosystem_degraded", "project": "-",
             "action": "生态修复", "reason": "x"},
            {"priority": "P2", "kind": "baseline_missing", "project": "p",
             "action": "确认基线 p", "reason": "y"}]}), encoding="utf-8")
    p = co.try_local_task("项目组合")
    assert p and p.get("ok") and "portfolio" in p
    t = co.try_local_task("模板复用")
    assert t and t.get("ok")
    b = co.try_local_task("SA 日报")
    assert b and b.get("ok") and (tmp_path / "docs" / "reports").is_dir()
    (auto / "proactive_proposals.json").write_text(json.dumps({
        "proposals": [
            {"priority": "P1", "kind": "ecosystem_degraded", "project": "-",
             "action": "生态修复", "reason": "x"},
            {"priority": "P2", "kind": "baseline_missing", "project": "p",
             "action": "确认基线 p", "reason": "y"}]}), encoding="utf-8")
    monkeypatch.setattr(co, "try_local_task",
                        lambda s: {"ok": True, "detail": s})
    e = co._proposal_execute_task("提案执行")
    assert e and e.get("ok")
    assert len(e.get("executed") or []) == 1
    assert len(e.get("skipped") or []) == 1

def test_portfolio_history_scaffold_policy(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    src = tmp_path / "projects" / "tpl-src"
    (src / "src").mkdir(parents=True)
    (src / "package.json").write_text('{"name":"tpl-src"}', encoding="utf-8")
    (src / "src" / "App.tsx").write_text("export default 1\n", encoding="utf-8")
    (tmp_path / "dgtf_memory").mkdir(parents=True)
    r = co._template_scaffold_task("模板新建 new-demo")
    assert r and r.get("ok"), r
    assert (tmp_path / "projects" / "new-demo" / "package.json").is_file()
    h = co._portfolio_history_task("组合趋势")
    assert h and h.get("ok") and len(h["history"]) >= 1
    on = co._proposal_policy_task("低风险自动执行 on")
    assert on and on.get("auto_execute_low_risk") is True
    off = co._proposal_policy_task("低风险自动执行 off")
    assert off and off.get("auto_execute_low_risk") is False

def test_project_check_and_template_components(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    proj = tmp_path / "projects" / "check-demo"
    (proj / "docs").mkdir(parents=True)
    for rel in ("README.md", "docs/PRODUCT_SPEC.md", "docs/ARCHITECTURE.md",
                "docs/ACCEPTANCE.json", "docs/TASKS.json"):
        (proj / rel).write_text("{}" if rel.endswith(".json") else "x",
                                encoding="utf-8")
    (proj / "docs" / "BASELINE_APPROVED.json").write_text("{}", encoding="utf-8")
    r = co._project_check_task("项目体检 check-demo")
    assert r and r.get("ok"), r
    src = tmp_path / "projects" / "tpl2"
    (src / "src").mkdir(parents=True)
    (src / "package.json").write_text('{"name":"tpl2"}', encoding="utf-8")
    (src / "src" / "App.tsx").write_text("export default 1\n", encoding="utf-8")
    s = co._template_scaffold_task("模板新建 comp-demo --with header,router")
    assert s and s.get("ok"), s
    assert (tmp_path / "projects" / "comp-demo" / "src" / "components" / "Header.tsx").is_file()
    assert (tmp_path / "projects" / "comp-demo" / "src" / "lib" / "router.ts").is_file()

def test_daily_time_and_proactive_score(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory").mkdir(parents=True)
    r = co._daily_brief_time_task("日报时间 09:30")
    assert r and r.get("at") == "09:30"
    d = json.loads((tmp_path / "dgtf_memory" /
                    "autonomy_policy.json").read_text(encoding="utf-8"))
    assert d["daily_brief_at"] == "09:30"
    proj = tmp_path / "projects" / "score-demo"
    (proj / "docs").mkdir(parents=True)
    from dgtf_super_agent.src import project_memory as pm
    pp = pm.proactive_scan(tmp_path)
    if pp.get("proposals"):
        scores = [x.get("score") for x in pp["proposals"]]
        assert scores == sorted(scores, reverse=True)

def test_today_three_and_combo_template(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    auto = tmp_path / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True)
    (auto / "proactive_proposals.json").write_text(json.dumps({
        "proposals": [
            {"priority": "P2", "score": 60, "project": "a", "reason": "a",
             "action": "x"},
            {"priority": "P1", "score": 120, "project": "b", "reason": "b",
             "action": "y"},
            {"priority": "P2", "score": 65, "project": "c", "reason": "c",
             "action": "z"},
            {"priority": "P1", "score": 100, "project": "d", "reason": "d",
             "action": "w"}]}), encoding="utf-8")
    r = co._today_three_task("今日三件事")
    assert r and r.get("ok") and len(r["items"]) == 3
    assert [x["project"] for x in r["items"]] == ["b", "d", "c"]
    src = tmp_path / "projects" / "combo-src"
    (src / "src").mkdir(parents=True)
    (src / "package.json").write_text('{"name":"combo-src"}', encoding="utf-8")
    (src / "src" / "App.tsx").write_text("export default 1\n", encoding="utf-8")
    s = co._template_scaffold_task("模板新建 combo-demo fullstack")
    assert s and s.get("ok"), s
    assert (tmp_path / "projects" / "combo-demo" / "api" / "server.py").is_file()
    assert (tmp_path / "projects" / "combo-demo" / "src" / "lib" / "api.test.ts").is_file()

def test_today_execute_push_repair_and_template_delivery(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    auto = tmp_path / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True)
    (auto / "proactive_proposals.json").write_text(json.dumps({
        "proposals": [
            {"priority": "P1", "score": 120, "project": "a",
             "action": "生态修复", "reason": "x"},
            {"priority": "P1", "score": 100, "project": "b",
             "action": "确认基线 b", "reason": "y"}]}), encoding="utf-8")
    monkeypatch.setattr(co, "try_local_task", lambda s: {"ok": True})
    r = co._today_three_execute_task("一键三件事")
    assert r and r.get("ok")
    assert len(r.get("executed") or []) == 1
    (tmp_path / "docs" / "reports").mkdir(parents=True)
    (tmp_path / "docs" / "reports" / "sa_daily_20261202.md").write_text(
        "# daily", encoding="utf-8")
    p = co._daily_brief_push_task("日报推送")
    assert p and p.get("ok")
    assert (tmp_path / "dgtf_memory" / "agent_console" /
            "outbox_delivery.jsonl").is_file()
    tr = co._trend_repair_task("趋势修复")
    assert tr and tr.get("ok")
    src = tmp_path / "projects" / "td-src"
    (src / "src").mkdir(parents=True)
    (src / "package.json").write_text('{"name":"td-src"}', encoding="utf-8")
    (src / "src" / "App.tsx").write_text("export default 1\n", encoding="utf-8")
    td = co._template_delivery_task("模板交付 td-demo")
    assert td and td.get("ok"), td
    assert (tmp_path / "projects" / "td-demo" / "docs" /
            "BASELINE_APPROVED.json").is_file()

def test_agent_loop_task(monkeypatch):
    from dgtf_engine.sa import agent_loop
    monkeypatch.setattr(agent_loop, "run", lambda q, max_steps=5, session_id="", verify=False: {
        "ok": True, "answer": "组合分 89.9", "steps": [{"tool": "portfolio"}],
        "step_count": 1})
    r = co._agent_loop_task("通用代理 当前组合健康分")
    assert r and r.get("ok")
    assert r.get("detail") == "tool_loop"
    assert "89.9" in r.get("answer", "")

def test_agent_long_task_checkpoint_and_resume(tmp_path, monkeypatch):
    import json
    from dgtf_engine.sa import agent_loop as al
    monkeypatch.setattr(al, "TASK_DIR", tmp_path / "tasks")
    monkeypatch.setattr(al, "_llm", lambda messages: json.dumps({
        "action": "final", "answer": "short answer"}))
    r = al.run("什么是 checkpoint", task_id="t1", session_id="s1")
    assert r and r.get("ok")
    st = al.task_status("t1")
    assert st.get("ok") and st["task"]["status"] == "done"
    # resume a running checkpoint
    (tmp_path / "tasks").mkdir(exist_ok=True)
    (tmp_path / "tasks" / "t2.json").write_text(json.dumps({
        "task_id": "t2", "question": "继续任务",
        "messages": [{"role": "user", "content": "继续任务"}],
        "obs": [], "step": 0, "status": "running",
        "session_id": "s2"}), encoding="utf-8")
    r2 = al.resume_task("t2")
    assert r2 and r2.get("ok")
    assert al.task_status("t2")["task"]["status"] == "done"

def test_agent_tool_error_recovery(monkeypatch):
    import json
    from dgtf_engine.sa import agent_loop as al
    calls = {"n": 0}
    def fake_llm(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return json.dumps({"action": "tool", "tool": "system_status",
                               "args": {}})
        return json.dumps({"action": "final",
                           "answer": "工具失败后已恢复"})
    monkeypatch.setattr(al, "_llm", fake_llm)
    monkeypatch.setattr(al, "_exec_tool",
                        lambda n, a: {"ok": False, "error": "boom"})
    r = al.run("测试错误恢复", max_steps=3)
    assert r and r.get("ok")
    assert r["steps"][0]["result"]["ok"] is False
    assert r["answer"] == "工具失败后已恢复"

def test_agent_unknown_tool_recovery(monkeypatch):
    import json
    from dgtf_engine.sa import agent_loop as al
    calls = {"n": 0}
    def fake_llm(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return json.dumps({"action": "tool", "tool": "not_a_tool",
                               "args": {}})
        return json.dumps({"action": "final", "answer": "已重新选择"})
    monkeypatch.setattr(al, "_llm", fake_llm)
    r = al.run("测试未知工具", max_steps=3)
    assert r and r.get("ok")
    assert r.get("answer") == "已重新选择"
    assert calls["n"] == 2

def test_agent_loop_deadline(monkeypatch):
    import time as _t
    from dgtf_engine.sa import agent_loop as al
    def slow_llm(messages):
        _t.sleep(0.2)
        return '{"action":"tool","tool":"portfolio","args":{}}'
    monkeypatch.setattr(al, "_llm", slow_llm)
    r = al.run("测试超时", max_steps=3, deadline_s=0.05)
    assert r and not r.get("ok")
    assert r.get("error") == "deadline_exceeded"

def test_agent_verify_answer_correction(monkeypatch, tmp_path):
    import json
    from dgtf_engine.sa import agent_loop as al
    monkeypatch.setattr(al, "AUDIT_DIR", tmp_path / "agent_loop")
    monkeypatch.setattr(al, "AUDIT", tmp_path / "agent_loop" / "audit.jsonl")
    calls = {"n": 0}
    def fake_llm(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return json.dumps({"action": "final", "answer": "bad"})
        return json.dumps({"ok": False, "answer": "good"})
    monkeypatch.setattr(al, "_llm", fake_llm)
    r = al.run("测试反思", max_steps=2, verify=True)
    assert r and r.get("ok")
    assert r.get("answer") == "good"
    assert calls["n"] == 2

def test_agent_safety_denies_unsafe_local_task():
    from dgtf_engine.sa import agent_loop as al
    r = al._exec_tool("local_safe_task", {"command": "自发布请求 2.16.999"})
    assert r.get("ok") is False
    assert r.get("error") == "unsafe_local_task_denied"


def test_agent_audit_redacts_secrets():
    from dgtf_engine.sa import agent_loop as al
    out = al._safe_args({"token": "abc123", "query": "hello"})
    assert out["token"] == "***"
    assert out["query"] == "hello"

def test_agent_write_test_sandbox(monkeypatch, tmp_path):
    from dgtf_engine.sa import agent_loop as al
    monkeypatch.setattr(al, "WORK_ROOT", tmp_path)
    w1 = al._exec_write_file({"path": "demo/calc.py",
                              "content": "def add(a, b):\n    return a + b\n"})
    w2 = al._exec_write_file({"path": "demo/test_calc.py",
                              "content": "from calc import add\n\ndef test_add():\n"
                                         "    assert add(1, 2) == 3\n"})
    r = al._exec_run_tests({"path": "demo"})
    assert w1.get("ok") and w2.get("ok") and r.get("ok")
    bad = al._exec_write_file({"path": "../escape.txt", "content": "x"})
    assert bad.get("ok") is False

def test_agent_replace_in_file(monkeypatch, tmp_path):
    from dgtf_engine.sa import agent_loop as al
    monkeypatch.setattr(al, "WORK_ROOT", tmp_path)
    w = al._exec_write_file({"path": "demo.py",
                             "content": "def f(x):\n    return x + 1\n"})
    r = al._exec_replace_in_file({"path": "demo.py", "old": "x + 1",
                                  "new": "x + 2"})
    assert w.get("ok") and r.get("ok")
    text = (tmp_path / "demo.py").read_text(encoding="utf-8")
    assert "x + 2" in text and "x + 1" not in text
    bad = al._exec_replace_in_file({"path": "demo.py", "old": "nope",
                                    "new": "x"})
    assert bad.get("ok") is False

def test_goal_verify_step():
    from dgtf_super_agent.src.agent_goals import verify_step
    assert verify_step("答案是7", "contains:7")
    assert not verify_step("答案是8", "contains:7")
    assert verify_step("abc123", "regex:^abc")
    assert verify_step("hello", "not_contains:zzz")
    assert verify_step("exact", "equals:exact")

def test_goal_verify_artifacts(monkeypatch, tmp_path):
    from dgtf_super_agent.src import agent_goals as ag
    from dgtf_engine.sa import agent_loop as al
    monkeypatch.setattr(al, "WORK_ROOT", tmp_path)
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a + b\n",
                                      encoding="utf-8")
    assert ag.verify_step("", "file_exists:calc.py")
    assert ag.verify_step("", "file_contains:calc.py::return a + b")
    assert not ag.verify_step("", "file_contains:calc.py::return a - b")
    (tmp_path / "test_calc.py").write_text(
        "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        encoding="utf-8")
    assert ag.verify_step("", "test_pass:test_calc.py")
