# -*- coding: utf-8 -*-
"""关键文件完整性检查：防截断/防语法损坏/防关键功能回退。

两种用法：
  python scripts/file_integrity_check.py                # 检查并刷新 docs/file_integrity_latest.json
  python scripts/file_integrity_check.py --check-fresh   # 只核对记录是否仍描述当前文件

--check-fresh 解决的是「记录过期」问题：json 里写着 ok=true，但文件之后又被改过，
读者会误以为「当前文件已经检查通过」。这里用 sha256 对齐，不一致即判红。

[2026-11-12] 同时修掉一个静默失效：原实现用 Path(相对路径) 判断文件是否存在，
一旦 cwd 不是仓库根，所有文件都判为「不存在」→ 标记检查全部跳过 → 判据恒绿。
现在统一挂 ROOT。
"""
from __future__ import annotations
import hashlib, json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from safe_file_ops import verify  # noqa: E402

# 可被自测覆盖到临时副本，避免 fresh_selftest 改生产证据时与守护并发写冲突。
DOC = Path(os.getenv("DGTF_FILE_INTEGRITY_DOC")
           or (ROOT / "docs" / "file_integrity_latest.json"))

MARKERS = {
    "dgtf_app/server.py": [
        ("App 全方位检查", "App 全方位检查"),
        ("本轮真跑轮换", "真跑轮换"),
        ("guard_receipt.py", "完成回执"),
        ("/api/status/sidebar", "侧边栏接口"),
        ("_dsh_clean_title", "DSH 标题"),
        # ★ 20261129：DSH 韧性改造的锚点。不加这几条，下面这些能力删了也没人发现
        # （检查恒绿 = 没判据）。
        ("_dsh_health_snapshot", "DSH 健康快照"),
        ("_dsh_res_bump", "DSH 熔断计数"),
        ("_dsh_kick_autostart", "DSH 自动拉起"),
        ("_dsh_profile_cached", "DSH profile 体检"),
    ],
    "dgtf_app/static/app.js": [
        ("renderEnvInfo", "北斗状态"),
        ("agentRenderDsh", "DSH 会话"),
        ("newDshCurrentConversation", "DSH 新对话"),
        ("saDshFallbackNotice", "SA 降级卡片"),
        ("refreshDshHealth", "DSH 健康轮询"),
        ("saDshSubmit", "SA DSH 提交"),
    ],
    "dgtf_app/static/style.css": [(".env-beidou", "北斗星链")],
    "dgtf_app/static/index.html": [("app.js", "应用脚本"),
                                   ("dsh-health-banner", "DSH 健康横幅")],
    "dgtf_app/engine_runner.py": [("def ", "引擎运行器")],
    "dgtf_app/v2_online.py": [("def choose", "在线策略")],
}
MIN_SIZE = {"dgtf_app/server.py": 350000, "dgtf_app/static/app.js": 250000,
            "dgtf_app/static/style.css": 60000, "dgtf_app/static/index.html": 20000,
            "dgtf_app/engine_runner.py": 30000, "dgtf_app/v2_online.py": 3000}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_fresh() -> int:
    """记录是否仍描述当前文件。0=新鲜，1=过期，2=记录缺失/损坏。"""
    if not DOC.is_file():
        print("file_integrity: 记录不存在 %s —— 先跑一次不带参数的检查" % DOC)
        return 2
    try:
        doc = json.loads(DOC.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print("file_integrity: 记录无法解析：%s" % exc)
        return 2
    rows = doc.get("files") or []
    if not rows:
        print("file_integrity: 记录里没有任何文件（判据范围为空，判红）")
        return 1
    stale = []
    for rec in rows:
        rel = str(rec.get("file") or "")
        p = ROOT / rel
        if not p.is_file():
            stale.append((rel, "文件已不存在"))
            continue
        if not rec.get("sha256"):
            stale.append((rel, "旧格式记录：无 sha256，无法证明新鲜"))
            continue
        if _sha(p) != rec["sha256"]:
            stale.append((rel, "内容已变：记录 %s B -> 现在 %d B"
                          % (rec.get("size"), p.stat().st_size)))
    if stale:
        print("file_integrity: 记录已过期（%d 处）——重跑 python scripts/file_integrity_check.py"
              % len(stale))
        for rel, why in stale:
            print("   - %s : %s" % (rel, why))
        return 1
    print("file_integrity: 记录新鲜（%d 个文件 sha256 全部对齐，生成于 %s）"
          % (len(rows), doc.get("generated_at_iso") or "?"))
    return 0


def main():
    if "--check-fresh" in sys.argv:
        return check_fresh()
    out = []
    bad = 0
    for x in verify():
        p = ROOT / x["file"]
        rec = dict(x)
        if p.is_file():
            rec["size"] = p.stat().st_size
            rec["sha256"] = _sha(p)
            if rec["size"] < MIN_SIZE.get(x["file"], 1):
                rec.update(ok=False, error="file too small (%d)" % rec["size"])
            else:
                text = p.read_text(encoding="utf-8", errors="replace")
                for needle, label in MARKERS.get(x["file"], []):
                    if needle not in text:
                        rec.update(ok=False, error="missing marker: " + label)
                        break
        else:
            rec.update(ok=False, error="file missing")
        if not rec["ok"]:
            bad += 1
        out.append(rec)
    # ★ 幂等：实质内容（ok / files / bad）无变化时沿用旧时间戳。
    #   否则每次提交都刷新 generated_at，工作区永远脏一个纯时间戳 diff。
    old_doc = {}
    try:
        old_doc = json.loads(DOC.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        old_doc = {}
    if (isinstance(old_doc, dict)
            and old_doc.get("files") == out
            and old_doc.get("ok") == (bad == 0)
            and old_doc.get("bad") == bad
            and old_doc.get("generated_at")):
        now = float(old_doc["generated_at"])
        unchanged = True
    else:
        now = time.time()
        unchanged = False
    doc = {"ok": bad == 0, "files": out, "bad": bad,
           "generated_at": now,
           "generated_at_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now))}
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    if unchanged:
        print("file_integrity: 实质无变化，沿用旧时间戳（不制造纯时间戳 diff）")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
