# -*- coding: utf-8 -*-
"""发布文档一致性：App 版本在版本记录/发布说明/CHANGELOG/NAMING/缓存标签间一致。

不再硬编码 2.4.1（那是历史版本）：当前版本取自 dgtf_app/server.py 的 APP_VERSION。
"""
import json, re
from pathlib import Path

ROOT = Path(".").resolve()
checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if detail and not cond else ""))


def main() -> int:
    srv = (ROOT / "dgtf_app/server.py").read_text(encoding="utf-8")
    m = re.search(r'APP_VERSION\s*=\s*"([0-9.]+)"', srv)
    ver = m.group(1) if m else ""
    ck("app_version_read", bool(ver), ver)

    v = json.loads((ROOT / "docs/app_version_latest.json").read_text(encoding="utf-8"))
    ck("app_version_check_ok", v.get("ok") is True, v.get("ok"))
    ck("app_version_consistent", str(v.get("version")) == ver, v.get("version"))
    tags = v.get("cache_tags") or []
    ck("cache_tags_prefixed", bool(tags) and all(str(x).startswith(ver + "-") for x in tags), tags)

    ck("release_note_exists", (ROOT / "docs/releases" / ("app-V%s.md" % ver)).is_file(),
       "app-V%s.md" % ver)
    ch = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    ck("changelog_mentions", ("App " + ver) in ch, ver)
    naming = (ROOT / "dgtf_engine/dgtf_v2/NAMING.md").read_text(encoding="utf-8")
    ck("naming_app_version", ("App | " + ver) in naming or ("App | **" + ver) in naming, ver)
    ck("naming_app_tag", ("app-V" + ver) in naming, ver)

    passed = sum(1 for _, ok, _ in checks if ok)
    failed = len(checks) - passed
    print("TOTAL %d PASS %d FAIL %d release docs consistency: release note/CHANGELOG/NAMING/cache tag"
          % (len(checks), passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
