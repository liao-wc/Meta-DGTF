# -*- coding: utf-8 -*-
"""红证据监控：门禁绿但底层审计红时立刻发现。

背景（2026-12-14 真实事故）：`docs/ui_audit_latest.json` 是 ok=False
（浏览器 console SEVERE：/api/dsh/current/status 500），但 `fast_gate` 是 PASS
—— 因为 fast_gate 是零服务门禁，根本不消费 ui_audit。这个矛盾只能靠人肉
核对证据新鲜度发现，本次才补成判据。

设计原则（避免自己变成新的恒绿）：
  · 只对「**新产生的红**」负责 —— 用基线记录已知红证据的指纹（文件名+ts）。
    证据 ts 没变 ⇒ 同一份旧红，豁免（打印出来，不判红）；
    ts 变了且仍 ok=False ⇒ **新红，判红**；ok=True ⇒ 转绿，自动从基线剔除。
  · 环境类失败（余额/服务未起/不可达/SKIP）不算代码红，打印但不判红。
  · 证据文件不存在 / 缺失 ⇒ SKIP，不判红。

用法：
  python scripts/check_stale_red_evidence.py           # 检查（门禁用这个）
  python scripts/check_stale_red_evidence.py --rebuild # 重建基线（承认现状）
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASELINE = DOCS / "stale_red_baseline.json"

# 要盯的证据（fast_gate 零服务场景下不会自己跑的那些）
WATCH = [
    ("ui_audit_latest.json", "UI 审计"),
    ("app_audit_latest.json", "App 审计"),
    ("app_selftest_latest.json", "App selftest"),
    ("v2_tests_latest.json", "V2 测试"),
    ("acceptance_latest.json", "一键验收"),
    # ★ 2026-12-14 补：quick_round_gate 含 SA 核心单测，20 天前那轮就 ok=False
    #   （test_sa_core 5 项失败），此前漏在监控范围外。
    ("quick_gate_latest.json", "快速回合门禁"),
]

# 环境类失败关键词：这些不是代码红
ENV_HINTS = ("余额", "insufficient", "余额不足", "不可达", "拒绝", "refused",
             "未启动", "服务未起", "skip", "n/a", "not running", "unavailable")


def _ts_of(d, path):
    """证据时间戳：优先 ts 字段，回退文件 mtime。"""
    v = d.get("ts")
    try:
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    except Exception:  # noqa: BLE001
        pass
    return path.stat().st_mtime


def _fail_items(name, d):
    """提取失败项 (名称, 说明) 列表。"""
    out = []

    def add(n, detail=""):
        out.append((str(n)[:80], str(detail)[:200]))

    if name.startswith("ui_audit"):
        for t in (d.get("tests") or []):
            if not t.get("ok"):
                add(t.get("name"), t.get("detail"))
    elif name.startswith("app_audit"):
        # ★ 软失败（hard=False，如「SA 延迟守卫」）设计上不阻塞主审计，不算红。
        #   新证据带 hard 字段；旧证据没有 ⇒ 用 warnings 列表反推（软失败在那里留名）。
        warns_blob = " ".join(str(w) for w in (d.get("warnings") or []))
        for c in (d.get("checks") or []):
            if c.get("ok"):
                continue
            hard = c.get("hard")
            if hard is None:
                cname = str(c.get("name") or "")
                hard = not (cname and cname in warns_blob)
            if not hard:
                continue
            add(c.get("name"), c.get("detail"))
        for s in (d.get("fails") or []):
            if not any(str(s)[:40] in (x[0] or "") for x in out):
                add(str(s)[:60], "")
    elif name.startswith("app_selftest"):
        if d.get("fail"):
            add("selftest fail=%s" % d.get("fail"), d.get("status"))
    elif name.startswith("v2_tests"):
        if d.get("failed"):
            add("v2 failed=%s" % d.get("failed"), "")
    elif name.startswith("acceptance"):
        if d.get("failed"):
            add("acceptance failed=%s" % d.get("failed"), "")
    elif name.startswith("quick_gate"):
        for r in (d.get("rows") or []):
            if not r.get("ok"):
                add(r.get("name"), r.get("tail"))
    return out


def _is_env(item):
    blob = (item[0] + " " + item[1]).lower()
    return any(h in blob for h in ENV_HINTS)


def _fingerprint(d, ts, fails):
    return {"ts": round(float(ts), 3), "ok": bool(d.get("ok")),
            "fails": [f[0] for f in fails][:12]}


def load_baseline():
    try:
        return json.loads(BASELINE.read_text(encoding="utf-8")).get("known") or {}
    except Exception:  # noqa: BLE001
        return {}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    rebuild = "--rebuild" in argv
    known = load_baseline()

    rows, new_red, env_only, skipped, passed = [], [], [], [], []
    next_known = {}

    for fname, label in WATCH:
        p = DOCS / fname
        if not p.is_file():
            skipped.append("%s（证据缺失）" % label)
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            skipped.append("%s（解析失败：%s）" % (label, str(exc)[:50]))
            continue
        ts = _ts_of(d, p)
        fails = _fail_items(fname, d)
        fp = _fingerprint(d, ts, fails)
        age_h = (time.time() - ts) / 3600

        if d.get("ok"):
            passed.append("%s（%dh 前）" % (label, age_h))
            continue

        # ok=False
        hard = [f for f in fails if not _is_env(f)]
        if not hard:
            env_only.append("%s（%dh 前，环境类）" % (label, age_h))
            continue

        old = known.get(fname) or {}
        same_red = bool(old) and abs(float(old.get("ts") or 0) - fp["ts"]) < 0.5
        if same_red and not rebuild:
            # 同一份旧红：豁免但必须打印
            rows.append(("KNOWN", label, age_h, hard[:3]))
            next_known[fname] = fp
        else:
            new_red.append((label, age_h, hard[:5]))
            rows.append(("NEW", label, age_h, hard[:3]))
            next_known[fname] = fp

    mode = "rebuild" if rebuild else "check"
    print(json.dumps({
        "schema": "dgtf.stale_red_evidence.v1", "mode": mode,
        "watch": len(WATCH), "passed": len(passed),
        "env_only": len(env_only), "known": sum(1 for r in rows if r[0] == "KNOWN"),
        "new_red": len(new_red), "skipped": len(skipped),
        "new_red_detail": [{"label": l, "age_h": round(a, 1),
                            "fails": [{"name": n, "detail": d[:160]}
                                      for n, d in f]} for l, a, f in new_red],
    }, ensure_ascii=False, indent=1))

    for kind, label, age, fails in rows:
        tag = "已知红（豁免）" if kind == "KNOWN" else "新红"
        print("  [%s] %s（%.1fh 前）" % (tag, label, age))
        for n, d in fails:
            print("      - %s%s" % (n, (" | " + d[:110]) if d else ""))
    for s in passed:
        print("  [绿] " + s)
    for s in env_only:
        print("  [环境类，不计红] " + s)
    for s in skipped:
        print("  [SKIP] " + s)

    if rebuild:
        BASELINE.write_text(json.dumps(
            {"schema": "dgtf.stale_red_baseline.v1",
             "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "note": "已知红证据指纹；新 ts 仍红即判红。用 --rebuild 更新。",
             "known": next_known}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("基线已重建：%d 条已知红" % len(next_known))
        return 0

    if new_red:
        print("判定：FAIL —— 有 %d 份**新产生**的红证据（ts 已刷新且仍 ok=False）"
              % len(new_red))
        return 1
    print("判定：PASS —— 无新红证据")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
