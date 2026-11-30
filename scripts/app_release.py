# -*- coding: utf-8 -*-
"""App 版本同步：更新 APP_VERSION、静态缓存串和当前版本文档。

用法：
  python scripts/app_release.py --version 2.16.5
  python scripts/app_release.py --version 2.16.5 --dry-run   # 只预览，不写盘/不备份

PENDING_RELEASE 只重写 AUTO 标记区，标记区外的人工批注原样保留。
"""
from __future__ import annotations
import argparse, datetime, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from safe_file_ops import atomic_write, snapshot, CRITICAL  # noqa: E402

PENDING_REL = "docs/PENDING_RELEASE.md"
CHANGELOG_REL = "CHANGELOG.md"
PENDING_BEGIN = "<!-- AUTO:RELEASE_STATUS:BEGIN -->"
PENDING_END = "<!-- AUTO:RELEASE_STATUS:END -->"


def refresh_file_integrity() -> bool:
    """发版会改 app.js/index.html；同步刷新完整性记录，避免 fast_gate 误红。

    直接导入脚本模块调用，避免新增 subprocess 调用；自动修复的安全门禁会把
    新增的 subprocess. 视为风险项（allow_sensitive 只豁免敏感路径，不清除该 finding）。
    """
    script = ROOT / "scripts" / "file_integrity_check.py"
    if not script.is_file():
        return False
    try:
        import file_integrity_check  # noqa: F401  (scripts 已在 sys.path)
        return file_integrity_check.main() == 0
    except Exception as exc:  # noqa: BLE001
        print("file_integrity refresh error:", type(exc).__name__, str(exc)[:200])
        return False


def _status_block(version: str, date_str: str) -> str:
    return "%s\n最后发布：App %s（%s）\n%s" % (
        PENDING_BEGIN, version, date_str, PENDING_END)


def render_pending_release(text: str, version: str, date_str: str) -> str:
    """返回重写 AUTO 标记区后的文本；标记区外（标题/清单/人工批注）保持不变。"""
    block = _status_block(version, date_str)
    pat = re.compile(re.escape(PENDING_BEGIN) + r".*?" + re.escape(PENDING_END), re.S)
    if pat.search(text):
        return pat.sub(lambda _m: block, text, count=1)
    old_line = re.compile(r"^最后发布：.*$", re.M)
    if old_line.search(text):
        return old_line.sub(lambda _m: block, text, count=1)
    head = re.match(r"(#[^\n]*\n)", text)
    if head:
        return text[:head.end()] + "\n" + block + "\n" + text[head.end():]
    return block + "\n\n" + text


def update_pending_release(version: str, date_str: str) -> str:
    """只重写自动标记区，保留标题、待发布清单与人工批注。"""
    p = ROOT / PENDING_REL
    if p.is_file():
        text = p.read_text(encoding="utf-8", errors="replace")
    else:
        text = "# 待发布变更\n\n## 待发布\n\n暂无。\n"
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(p, render_pending_release(text, version, date_str))
    return PENDING_REL


def render_changelog_entry(text: str, version: str, date_str: str,
                           title: str = "版本同步") -> str:
    """幂等补 CHANGELOG 本版条目：同版本已存在则原样返回，不重复插入。

    最新 App 条目排在第一个「【App 」条目之前（引擎条目常驻首行）；
    文件没有 App 条目时插在首行之后，保留头部引擎声明。
    默认「版本同步」条目同日同标题合并为一条（保留最新版本），避免自动
    发版一天刷出几十条同名记录；自定义主题条目不做合并，保持审计粒度。
    """
    if re.search(r"【App\s*%s(?=[｜|（(】])" % re.escape(str(version)), text):
        return text
    _title = re.sub(r"[\r\n]+", " ", str(title or "")).strip() or "版本同步"
    entry = "【App %s｜%s｜%s】\n" % (version, date_str, _title)
    lines = text.splitlines(keepends=True)
    if _title == "版本同步":
        pat = re.compile(r"^【App [^\n｜|]*｜%s｜%s】\s*$" % (
            re.escape(str(date_str)), re.escape(_title)))
        hits = [i for i, line in enumerate(lines) if pat.match(line)]
        if hits:
            lines[hits[0]] = entry
            for i in reversed(hits[1:]):
                del lines[i]
            return "".join(lines)
    for i, line in enumerate(lines):
        if line.startswith("【App "):
            return "".join(lines[:i]) + entry + "".join(lines[i:])
    if lines:
        return lines[0] + entry + "".join(lines[1:])
    return entry


def acquire_release_lock():
    """发版单例锁：防止两个进程同时写 CHANGELOG/README 造成重复或交错覆盖。"""
    lock = ROOT / "dgtf_memory" / ".app_release.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    fh = None
    try:
        fh = lock.open("a+")
        if os.name == "nt":
            import msvcrt  # noqa: PLC0415
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl  # noqa: PLC0415
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fh
    except Exception:
        if fh is not None:
            fh.close()
        return None


def run_release_checks() -> tuple[bool, list]:
    """写盘后同步 README 数字并跑版本/数字检查；任一失败即阻断发布。"""
    results = []

    def _call(name, fn):
        try:
            results.append((name, int(fn())))
        except SystemExit as exc:
            results.append((name, int(exc.code or 1)))
        except Exception as exc:  # noqa: BLE001
            print("%s error: %s: %s" % (name, type(exc).__name__,
                                       str(exc)[:200]))
            results.append((name, 1))

    try:
        import sync_readme_numbers  # noqa: PLC0415
        import app_version_check  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        print("check import error: %s: %s" % (type(exc).__name__, str(exc)[:200]))
        return False, [("import", 1)]
    # 先同步 README 实测数字，再让版本检查验证；最后复核幂等（check 不写盘）。
    _call("readme_sync_write", lambda: sync_readme_numbers.main(["--write"]))
    _call("app_version_check", app_version_check.main)
    _call("readme_numbers_check", lambda: sync_readme_numbers.main(["--check"]))
    return all(rc == 0 for _, rc in results), results


def _doc_patterns(old: str, new: str) -> dict:
    return {
        "README.md": [("App " + old, "App " + new)],
        "dgtf_app/README.md": [("V" + old, "V" + new)],
        "PROJECT_LAYOUT.md": [("App：" + old, "App：" + new)],
        "dgtf_engine/dgtf_v2/NAMING.md": [
            ("__regex__", r"App\s*\|\s*\d+\.\d+\.\d+", "App | " + new),
            ("__regex__", r"app-V\d+\.\d+\.\d+", "app-V" + new),
            ("__regex__", r"docs/releases/app-V\d+\.\d+\.\d+\.md",
             "docs/releases/app-V" + new + ".md")],
        "docs/index.html": [("__regex__", r"V\d+\.\d+\.\d+ \(App\)", "V" + new + " (App)")],
        # ★ 2026-11-30：fast_gate 的 snapshot_numbers 会校验「当前面向文档」必须包含
        #   当前 App 版本（能力矩阵/动态配置总览/项目状态快照）。旧发版只改 README，
        #   于是每次发版都把 fast_gate 弄红，还得靠人手工补 3 个文档。这里纳入发版计划。
        "docs/能力与证据矩阵_20261030.md": [("App " + old, "App " + new)],
        "docs/动态配置总览_20261031.md": [("App " + old, "App " + new)],
    }


def _apply_pats(text: str, pats) -> str:
    for item in pats:
        if len(item) == 3 and item[0] == "__regex__":
            text = re.sub(item[1], item[2], text)
        else:
            text = text.replace(item[0], item[1])
    return text


def plan_release(old: str, new: str, tag: str, date_str: str,
                 title: str = "版本同步") -> list:
    """计算全部待写内容但不落盘；真实执行与 --dry-run 共用同一份计划。"""
    if not old:
        raise ValueError("当前 APP_VERSION 为空，拒绝按空版本做文本替换")
    plans = []
    server = (ROOT / "dgtf_app/server.py").read_text(encoding="utf-8")
    server_new = re.sub(r'APP_VERSION\s*=\s*"[^"]+"', 'APP_VERSION = "%s"' % new,
                        server, count=1)
    plans.append({"rel": "dgtf_app/server.py", "text": server_new,
                  "changed": server_new != server})
    index = (ROOT / "dgtf_app/static/index.html").read_text(encoding="utf-8")
    index_new = re.sub(r'\?v=[^"\'&]+', "?v=" + tag, index)
    plans.append({"rel": "dgtf_app/static/index.html", "text": index_new,
                  "changed": index_new != index})
    for rel, pats in _doc_patterns(old, new).items():
        p = ROOT / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        text_new = _apply_pats(text, pats)
        plans.append({"rel": rel, "text": text_new,
                      "changed": text_new != text})
    # 当前状态快照文件名带日期（项目状态快照_YYYYMMDD.md），用最新一份；
    # 与 audit_snapshot_numbers._snapshot() 取「字典序最大」保持同源。
    _snaps = sorted((ROOT / "docs").glob("项目状态快照_*.md"))
    if _snaps:
        _snap_rel = _snaps[-1].relative_to(ROOT).as_posix()
        _snap_txt = _snaps[-1].read_text(encoding="utf-8", errors="replace")
        _snap_new = _snap_txt.replace("App | **" + old + "**",
                                     "App | **" + new + "**")
        plans.append({"rel": _snap_rel, "text": _snap_new,
                      "changed": _snap_new != _snap_txt})
    pending_p = ROOT / PENDING_REL
    text = (pending_p.read_text(encoding="utf-8", errors="replace")
            if pending_p.is_file()
            else "# 待发布变更\n\n## 待发布\n\n暂无。\n")
    text_new = render_pending_release(text, new, date_str)
    plans.append({"rel": PENDING_REL, "text": text_new,
                  "changed": text_new != text})
    # CHANGELOG 幂等补条目：失败重跑/并行发版不会写出重复版本段。
    changelog_p = ROOT / CHANGELOG_REL
    ch_text = (changelog_p.read_text(encoding="utf-8", errors="replace")
               if changelog_p.is_file() else "")
    ch_new = render_changelog_entry(ch_text, new, date_str, title)
    plans.append({"rel": CHANGELOG_REL, "text": ch_new,
                  "changed": ch_new != ch_text})
    return plans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--cache-tag", default="")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--title", default="版本同步",
                    help="CHANGELOG 本版条目的主题（仅首次补条目时使用）")
    ap.add_argument("--dry-run", action="store_true",
                    help="只预览将写入的文件与自动区内容，不落盘、不备份")
    ap.add_argument("--skip-checks", action="store_true",
                    help="写盘后跳过 README 同步/版本检查（仅演练；发布禁用）")
    a = ap.parse_args()
    new = str(a.version).strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", new):
        ap.error("--version 需为 X.Y.Z")
    tag = str(a.cache_tag or (new + "-release")).strip()
    try:
        datetime.date.fromisoformat(str(a.date).strip())
    except ValueError:
        ap.error("--date 需为 YYYY-MM-DD")
    date_str = str(a.date).strip()

    def _current_version() -> str:
        server = (ROOT / "dgtf_app/server.py").read_text(encoding="utf-8")
        m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', server)
        return m.group(1) if m else ""

    old = _current_version()
    if not old:
        raise SystemExit("无法从 dgtf_app/server.py 读取当前 APP_VERSION，已中止")
    if a.dry_run:
        plans = plan_release(old, new, tag, date_str, a.title)
        print("DRY-RUN %s -> %s cache %s date %s title %s"
              % (old, new, tag, date_str, a.title))
        for plan in plans:
            print("DRY-RUN %s %s" % ("would-update" if plan["changed"] else "unchanged",
                                     plan["rel"]))
        pending = next(p for p in plans if p["rel"] == PENDING_REL)
        pat = re.compile(re.escape(PENDING_BEGIN) + r".*?" + re.escape(PENDING_END), re.S)
        outside = pat.sub("", pending["text"], count=1) if pat.search(pending["text"]) \
            else pending["text"]
        block = pat.search(pending["text"])
        print("DRY-RUN pending-block: " +
              (block.group(0).replace("\n", " | ") if block else "(missing)"))
        print("DRY-RUN pending-outside-lines: %d（标记区外待发布清单/人工批注保留）"
              % len(outside.splitlines()))
        ch = next(p for p in plans if p["rel"] == CHANGELOG_REL)
        print("DRY-RUN changelog: %s（幂等，已存在同版本条目不重复插入）"
              % ("would-add" if ch["changed"] else "already-present"))
        print("DRY-RUN 写盘后将同步 README 数字并跑 app_version_check；"
              "任一失败即阻断发布")
        print("DRY-RUN 未写入任何文件、未创建备份")
        return 0
    # 发版单例：锁内重读版本与计划，避免两个进程交错写同一批文件。
    lock = acquire_release_lock()
    if lock is None:
        raise SystemExit("另一个 app_release 正在写盘（dgtf_memory/.app_release.lock），"
                         "已中止；请等其结束后重跑")
    try:
        old = _current_version()
        if not old:
            raise SystemExit("无法从 dgtf_app/server.py 读取当前 APP_VERSION，已中止")
        # 写盘前预检发布说明：缺它时 app_version_check 必失败；提前拒绝可避免
        # 「版本已 bump 但发布说明缺失」的半发布状态。
        if not a.skip_checks:
            note = ROOT / "docs" / "releases" / ("app-V%s.md" % new)
            if not note.is_file():
                raise SystemExit(
                    "发布说明缺失：%s；请先创建再发版（未写盘、未备份）"
                    % note.relative_to(ROOT).as_posix())
        plans = plan_release(old, new, tag, date_str, a.title)
        # 备份所有将被写的文件（含 README/NAMING/CHANGELOG/发布状态），保证整次发版可回滚
        snap_paths = sorted({plan["rel"] for plan in plans} | set(CRITICAL))
        snap = snapshot(snap_paths, "before_app_release_" + new.replace(".", "_"))
        for plan in plans:
            atomic_write(ROOT / plan["rel"], plan["text"])
        fi_ok = refresh_file_integrity()
        checks_ok, results = (True, [])
        if not a.skip_checks:
            checks_ok, results = run_release_checks()
        print("bumped", old, "->", new, "cache", tag, "backup", snap,
              "pending", PENDING_REL, "changelog", CHANGELOG_REL,
              "file_integrity", "ok" if fi_ok else "fail")
        for name, rc in results:
            print("CHECK %-22s %s" % (name, "PASS" if rc == 0 else "FAIL"))
        if not fi_ok or not checks_ok:
            print("RELEASE BLOCKED: 写盘后检查未通过；未提交/未打标签，"
                  "请修复后重跑（备份：%s）" % snap)
            return 1
        if a.skip_checks:
            print("RELEASE WROTE (checks skipped): 仅供演练，发布前必须去掉 "
                  "--skip-checks 重跑")
            return 0
        print("RELEASE READY: 版本/README 数字检查全部通过，可提交并打标签")
        return 0
    finally:
        try:
            lock.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.exit(main())
