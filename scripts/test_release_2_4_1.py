# -*- coding: utf-8 -*-
"""发布包元数据自检：发布 JSON 的版本必须等于当前最高版引擎，且打包信息完整。

历史版本号已不在 server.py 里硬编码（App 用 find_engine 动态选最高版），
因此改为「发布元数据版本 == 引擎最高版本」的实质一致性检查。
"""
import json, re
from pathlib import Path

ROOT = Path(".").resolve()
checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if detail and not cond else ""))


def highest_engine_version():
    best = None
    for p in (ROOT / "dgtf_engine/dgtf_v2/engine").glob("Meta-DGTF-V*.py"):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)\.py$", p.name)
        if not m:
            continue
        key = tuple(int(x) for x in m.groups())
        if best is None or key > best[0]:
            best = (key, "V%d.%d.%d" % key, p)
    return best


def main() -> int:
    best = highest_engine_version()
    ck("engine_found", best is not None)
    if best is None:
        print("TOTAL 1 PASS 0 FAIL 1 release metadata: engine discovery")
        return 1
    _key, ver, engine_path = best
    ver_num = ver[1:]
    ck("engine_file_exists", engine_path.is_file(), engine_path.name)

    rel = ROOT / "docs" / ("release_%s.json" % ver_num)
    ck("release_json_exists", rel.is_file(), rel.name)
    if rel.is_file():
        r = json.loads(rel.read_text(encoding="utf-8"))
        ck("release_ok", bool(r.get("ok")), r.get("ok"))
        ck("release_signed", bool(r.get("signed")), r.get("signed"))
        ck("release_bytes", int(r.get("bytes") or 0) > 1_000_000, r.get("bytes"))
        ck("release_sha256", len(str(r.get("sha256") or "")) == 64)
        ck("release_version_matches_engine", str(r.get("version")) == ver_num, r.get("version"))

    ck("build_release_script", (ROOT / "scripts/build_release.py").is_file())
    srv = (ROOT / "dgtf_app/server.py").read_text(encoding="utf-8")
    ck("app_dynamic_engine_path", "dgtf_engine/dgtf_v2/engine" in srv)

    passed = sum(1 for _, ok, _ in checks if ok)
    failed = len(checks) - passed
    print("TOTAL %d PASS %d FAIL %d release metadata: version, package metadata, GitHub source"
          % (len(checks), passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
