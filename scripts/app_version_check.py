# -*- coding: utf-8 -*-
"""App 版本一致性检查：APP_VERSION / 静态缓存串 / README / 发布说明 / CHANGELOG / PENDING_RELEASE。"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent


def _read(rel):
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""


def main():
    server = _read("dgtf_app/server.py")
    m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', server)
    version = m.group(1) if m else ""
    index = _read("dgtf_app/static/index.html")
    tags = sorted(set(re.findall(r'\?v=([^"\'&]+)', index)))
    expected_tag_prefix = version + "-"
    checks = []
    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    ck("APP_VERSION 可读", bool(version), version)
    ck("静态查询串同版本", bool(tags) and all(t == version or t.startswith(expected_tag_prefix) for t in tags), tags)
    ck("根 README 当前版本", ("App " + version) in _read("README.md"), version)
    ck("App README 当前版本", ("V" + version) in _read("dgtf_app/README.md"), version)
    ck("PROJECT_LAYOUT 当前版本", ("App：" + version) in _read("PROJECT_LAYOUT.md"), version)
    ck("发布说明存在", (ROOT / "docs" / "releases" / ("app-V" + version + ".md")).is_file(), version)
    ck("CHANGELOG 含当前 App 版本", ("App " + version) in _read("CHANGELOG.md"), version)
    _naming = _read("dgtf_engine/dgtf_v2/NAMING.md")
    ck("NAMING 当前 App 版本", ("App | " + version) in _naming, version)
    ck("NAMING App 发布标签", ("app-V" + version) in _naming, version)
    # 发布状态单源化：app_release 只重写自动标记区，这里校验其与 APP_VERSION 同步
    pending = _read("docs/PENDING_RELEASE.md")
    auto = re.search(
        r"<!-- AUTO:RELEASE_STATUS:BEGIN -->(.*?)<!-- AUTO:RELEASE_STATUS:END -->",
        pending, re.S)
    released = ""
    if auto:
        rm = re.search(r"最后发布：App\s*([0-9]+\.[0-9]+\.[0-9]+)", auto.group(1))
        released = rm.group(1) if rm else ""
    ck("PENDING_RELEASE 自动区存在", bool(auto), "docs/PENDING_RELEASE.md")
    # 单源化：整个文件只允许一处“最后发布”，且必须落在自动标记区内。
    # 否则人工区残留的旧版本号会与自动区并存，单源校验形同虚设。
    released_lines = re.findall(r"最后发布：App\s*([0-9]+\.[0-9]+\.[0-9]+)", pending)
    ck("PENDING_RELEASE 发布状态仅一处", len(released_lines) == 1, released_lines)
    ck("PENDING_RELEASE 最后发布=当前版本",
       bool(released) and released == version,
       "released=%s current=%s" % (released or "?", version))
    # 发版阻断：README 的实测数字（App selftest / fast_gate / 一键验收 / 方差）
    # 必须与证据一致，否则版本号对齐也会把旧数字带进发布说明。
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import sync_readme_numbers as _srn  # noqa: PLC0415
        _num_text, _num_notes = _srn._patched(
            _read("README.md"), _srn._facts())
        ck("README 实测数字与证据一致", not _num_notes,
           _num_notes[:8] if _num_notes else "")
    except Exception as exc:  # noqa: BLE001
        ck("README 实测数字与证据一致", False,
           "%s: %s" % (type(exc).__name__, str(exc)[:200]))
    doc = {"ok": all(x["ok"] for x in checks), "version": version,
           "cache_tags": tags, "checks": checks}
    dst = ROOT / "docs" / "app_version_latest.json"
    dst.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
