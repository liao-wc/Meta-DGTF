# -*- coding: utf-8 -*-
"""批量给缺窗口抑制的 subprocess.Popen 补 creationflags（默认 dry-run）。

扫描逻辑复用 scripts/_popen_scan.py（与门禁判据同一份语义）。

判定：已出现 creationflags/startupinfo 的跳过；含 **kwargs/**kw 星号展开的跳过
（由调用方控制，强行补会重复关键字 → TypeError）。其余在右括号前插入。

用法：
  python scripts/patch_popen_nowin.py            # dry-run 列清单
  python scripts/patch_popen_nowin.py --apply    # 真改（写 .bak_nowin 备份）
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _popen_scan import SKIP_NAMES, find_popen_calls  # noqa: E402

DIRS = ("dgtf_app", "dgtf_engine", "scripts")


def collect():
    plan = []
    for d in DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in base.rglob("*.py"):
            if "/envs/" in str(p).replace("\\", "/") or p.name in SKIP_NAMES:
                continue
            calls = find_popen_calls(p)
            need = [c for c in calls if not c["has_flag"] and not c["has_star"]]
            if need:
                plan.append({"file": p, "need": need, "total": len(calls)})
    return plan


def apply_patch(p: Path, need):
    raw = p.read_bytes()
    has_crlf = b"\r\n" in raw
    norm = raw.decode("utf-8").replace("\r\n", "\n")
    lines = norm.split("\n")

    def off(pos):
        r, c = pos
        return sum(len(x) + 1 for x in lines[:r - 1]) + c

    inserts = []
    for c in need:
        eo = off(c["close_pos"])
        if c["open_pos"][0] == c["close_pos"][0]:
            frag = ', creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)'
        else:
            r = c["close_pos"][0]
            indent = " " * (len(lines[r - 1]) - len(lines[r - 1].lstrip()) + 4)
            frag = (',\n%screationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)'
                    % indent)
        inserts.append((eo, frag))

    for pos, frag in sorted(inserts, key=lambda x: -x[0]):
        norm = norm[:pos] + frag + norm[pos:]

    out = norm.replace("\n", "\r\n").encode("utf-8") if has_crlf else norm.encode("utf-8")
    p.with_suffix(p.suffix + ".bak_nowin").write_bytes(raw)
    p.write_bytes(out)
    return len(inserts)


def main():
    do_apply = "--apply" in sys.argv
    plan = collect()
    for item in plan:
        print("%-52s 需补 %d 处（Popen 共 %d）"
              % (str(item["file"].relative_to(ROOT)), len(item["need"]), item["total"]))
    total = sum(len(i["need"]) for i in plan)
    print("\n共 %d 文件 / %d 处" % (len(plan), total))
    if not do_apply:
        print("（dry-run，加 --apply 执行）")
        return 0
    changed = 0
    for item in plan:
        changed += apply_patch(item["file"], item["need"])
    print("已修改 %d 处" % changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
