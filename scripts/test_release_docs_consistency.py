# -*- coding: utf-8 -*-
"""发布文档一致性：App 版本在版本记录/发布说明/CHANGELOG/NAMING/缓存标签间一致。

不再硬编码 2.4.1（那是历史版本）：当前版本取自 dgtf_app/server.py 的 APP_VERSION。
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
checks = []

# 自动区重写函数的回归样本：只验证纯函数，不读写真文件。
# 关键风险是“重写整个 PENDING_RELEASE 覆盖人工批注”，因此逐字校验区外内容。
try:
    sys.path.insert(0, str(ROOT / "scripts"))
    from app_release import render_pending_release  # noqa: E402
except Exception:  # noqa: BLE001
    render_pending_release = None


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

    # 发布状态单源化：PENDING_RELEASE 的“最后发布”只允许出现在 AUTO 标记区，
    # 且必须等于 APP_VERSION。不依赖 app_version_latest.json 是否刚重跑过。
    pending = (ROOT / "docs/PENDING_RELEASE.md").read_text(
        encoding="utf-8", errors="replace")
    auto = re.search(
        r"<!-- AUTO:RELEASE_STATUS:BEGIN -->(.*?)<!-- AUTO:RELEASE_STATUS:END -->",
        pending, re.S)
    released = ""
    if auto:
        rm = re.search(r"最后发布：App\s*([0-9]+\.[0-9]+\.[0-9]+)", auto.group(1))
        released = rm.group(1) if rm else ""
    all_released = re.findall(
        r"最后发布：App\s*([0-9]+\.[0-9]+\.[0-9]+)", pending)
    ck("pending_release_auto_block", bool(auto), "docs/PENDING_RELEASE.md")
    ck("pending_release_single_source", len(all_released) == 1, all_released)
    ck("pending_release_last_release", released == ver,
       "released=%s current=%s" % (released or "?", ver))

    # 自动区重写回归：必须只改标记区、保留人工批注、幂等；旧格式可迁移。
    if render_pending_release is None:
        ck("pending_release_render_import", False, "scripts/app_release.py 无法导入")
    else:
        sample = (
            "# T\n\n"
            "<!-- AUTO:RELEASE_STATUS:BEGIN -->\n"
            "最后发布：App 1.0.0（2026-01-01）\n"
            "<!-- AUTO:RELEASE_STATUS:END -->\n\n"
            "## 人工批注\n- keep\n")
        out = render_pending_release(sample, "9.9.9", "2026-11-23")
        outside = re.sub(
            r"<!-- AUTO:RELEASE_STATUS:BEGIN -->.*?<!-- AUTO:RELEASE_STATUS:END -->",
            "", out, flags=re.S)
        ck("pending_release_render_manual_preserved",
           "9.9.9" in out and "1.0.0" not in out
           and "## 人工批注" in outside and "- keep" in outside, out)
        ck("pending_release_render_single_source",
           out.count("最后发布：") == 1, out)
        ck("pending_release_render_idempotent",
           render_pending_release(out, "9.9.9", "2026-11-23") == out, out)
        legacy = "# T\n\n最后发布：App 1.0.0（2026-01-01）\n\n- keep\n"
        migrated = render_pending_release(legacy, "9.9.9", "2026-11-23")
        ck("pending_release_legacy_migrates",
           migrated.count("最后发布：") == 1
           and "<!-- AUTO:RELEASE_STATUS:BEGIN -->" in migrated
           and "- keep" in migrated, migrated)

    passed = sum(1 for _, ok, _ in checks if ok)
    failed = len(checks) - passed
    print("TOTAL %d PASS %d FAIL %d release docs consistency: "
          "release note/CHANGELOG/NAMING/cache tag/PENDING_RELEASE/render"
          % (len(checks), passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
