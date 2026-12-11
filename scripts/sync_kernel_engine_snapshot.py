# -*- coding: utf-8 -*-
"""把主引擎最新版同步为 SA kernel 的 v2_port 快照（发版固定动作）。

背景：SA kernel 用 `v2_port/engine/Meta-DGTF-V<ver>.py` 快照执行，历史上
硬编码 V2.4.1，主引擎却一路迭代到 V2.4.6 —— SA 静默落后 5 个版本。
按用户 2026-12-12 决策「发版自动同步」：主引擎发版时跑本脚本，
把最新版复制成快照，同步更新所有指向快照的锚点，杜绝漂移。

做四件事（每步可重入、幂等）：
  1. 从 dgtf_engine/dgtf_v2/engine/ 取版本号最高的 Meta-DGTF-V*.py
     （**数字元组**比较，不用字符串序）
  2. 复制到 dgtf_engine/sa/v2_port/engine/，文件名带新版本
  3. 更新锚点（port_info.ENGINE_FILE / kernel.py 两处 / 判据 / engine.py docstring）
  4. 自检：快照可编译、版本串一致、kernel.status engine_stale=false

用法：
  python scripts/sync_kernel_engine_snapshot.py          # 同步到最新版
  python scripts/sync_kernel_engine_snapshot.py --check  # 只检查是否漂移（判据用）
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN_DIR = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SNAP_DIR = ROOT / "dgtf_engine" / "sa" / "v2_port" / "engine"
PORT_INFO = ROOT / "dgtf_engine" / "sa" / "v2_port" / "port_info.py"
KERNEL = ROOT / "dgtf_engine" / "sa" / "arch" / "kernel.py"
ARCH_ENGINE = ROOT / "dgtf_engine" / "sa" / "arch" / "engine.py"
PORT_TEST = ROOT / "scripts" / "test_dgtf_kernel_port.py"

PAT = re.compile(r"Meta-DGTF-V(\d+(?:\.\d+)+)\.py")


def ver_tuple(name: str) -> tuple:
    m = PAT.search(str(name or ""))
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def ver_text(v: tuple) -> str:
    return ".".join(str(x) for x in v) if v and v != (0,) else ""


def main_engine() -> Path:
    cands = [p for p in MAIN_DIR.glob("Meta-DGTF-V*.py") if PAT.search(p.name)]
    assert cands, "主引擎目录没有 Meta-DGTF-V*.py"
    return max(cands, key=lambda p: ver_tuple(p.name))


def newest_snapshot() -> Path:
    cands = [p for p in SNAP_DIR.glob("Meta-DGTF-V*.py") if PAT.search(p.name)]
    if not cands:
        return None
    return max(cands, key=lambda p: ver_tuple(p.name))


def replace_anchor(path: Path, pairs, require_all=False) -> int:
    """CRLF/LF 原样保持；每个锚点命中数记录，可要求必须命中。"""
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    assert raw.count(b"\r\n") == raw.count(b"\n") or not crlf
    s = raw.decode("utf-8").replace("\r\n", "\n")
    n_total = 0
    for old, new in pairs:
        n = s.count(old)
        if require_all and n == 0:
            print("  WARN %s 未命中锚点 %r" % (path.name, old[:64]))
        s = s.replace(old, new)
        n_total += n
    out = s.replace("\n", "\r\n").encode("utf-8") if crlf else s.encode("utf-8")
    if out != raw:
        path.write_bytes(out)
    return n_total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检查漂移，不改文件")
    args = ap.parse_args()

    src = main_engine()
    want = ver_tuple(src.name)
    cur = newest_snapshot()
    have = ver_tuple(cur.name) if cur else (0,)

    if args.check:
        if have >= want:
            print("kernel_snapshot: PASS 快照=%s 主引擎=%s" % (
                ver_text(have), ver_text(want)))
            return 0
        print("kernel_snapshot: FAIL 快照=%s 落后主引擎=%s；"
              "跑 python scripts/sync_kernel_engine_snapshot.py 同步" % (
                  ver_text(have), ver_text(want)))
        return 1

    # 1) 复制快照（老快照保留作历史，不删）
    dst = SNAP_DIR / src.name
    if not dst.is_file() or dst.read_bytes() != src.read_bytes():
        shutil.copyfile(src, dst)
        print("快照已更新：%s -> %s" % (src.name, dst.name))
    else:
        print("快照已是最新：%s" % dst.name)

    # 2) 更新所有指向快照的锚点
    old = ver_text(have) if have != (0,) else "2.4.1"
    new = ver_text(want)
    n = 0
    n += replace_anchor(PORT_INFO, [
        ("ENGINE_FILE = 'engine/Meta-DGTF-V%s.py'" % old,
         "ENGINE_FILE = 'engine/Meta-DGTF-V%s.py'" % new)])
    n += replace_anchor(KERNEL, [
        ('_port_root() / "engine" / "Meta-DGTF-V%s.py"' % old,
         '_port_root() / "engine" / "Meta-DGTF-V%s.py"' % new)])
    n += replace_anchor(ARCH_ENGINE, [
        ("dgtf_v2_port/engine/Meta-DGTF-V%s.py" % old,
         "dgtf_v2_port/engine/Meta-DGTF-V%s.py" % new)])
    n += replace_anchor(PORT_TEST, [
        ('PORT / "engine" / "Meta-DGTF-V%s.py"' % old,
         'PORT / "engine" / "Meta-DGTF-V%s.py"' % new),
        ('"V%s" in eng.read_text(' % old, '"V%s" in eng.read_text(' % new),
    ], require_all=False)
    print("锚点更新命中 %d 处" % n)

    # 3) 自检
    import py_compile
    py_compile.compile(str(dst), doraise=True)
    from dgtf_engine.sa.v2_port import port_info
    assert ver_tuple(port_info.ENGINE_FILE) == want, port_info.ENGINE_FILE
    from dgtf_engine.sa.arch import kernel
    st = kernel.status()
    assert st.get("engine_exists"), st
    assert not st.get("engine_stale"), st
    print("自检通过：engine=%s version=%s prod=%s stale=%s" % (
        st.get("engine"), st.get("engine_version"),
        st.get("production_engine_version"), st.get("engine_stale")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
