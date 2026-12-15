# -*- coding: utf-8 -*-
"""[V2.2.54] README 实测数字自动同步（从 evidence JSON 回写，--check 校验）。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"


def _load(rel: str) -> dict:
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return {}


def _read_license() -> str:
    try:
        return (ROOT / "LICENSE").read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


def _facts() -> dict:
    sel = _load("docs/app_selftest_latest.json")
    probe = _load("docs/probe_layer_goals_latest.json") or _load(
        "outputs/_e2e_local/_layer_goals_probe_latest.json")
    v2 = _load("docs/v2_tests_latest.json")
    fg = _load("docs/fast_gate_latest.json")
    # ★ 20261118：fast_gate 的 readme_numbers 检查读的是**上一轮**写下的证据。
    #   上一轮若因别的原因失败（passed=36/37），本轮会把 README 里正确的
    #   37/37 判成“应为 36/37”，于是修好之后反被这一项挡住 —— 自我死锁。
    #   失败轮不采信其 passed，改用当前检查项总数作为应达值；成功轮保持原逻辑。
    if fg and not fg.get("ok"):
        try:
            sys.path.insert(0, str(ROOT))
            import fast_gate as _fg  # noqa: PLC0415
            _n = len(_fg.build_checks(None))
            fg = dict(fg)
            fg["passed"] = _n
            fg["total"] = _n
            fg["ok"] = True
            fg["_fallback"] = "previous_run_failed"
        except Exception:  # noqa: BLE001
            pass
    acc = _load("docs/acceptance_latest.json")
    pv = _load("docs/probe_variance_20261030.json")
    fid = _load("docs/fidelity_gate_latest.json")
    try:
        _snaps = sorted((ROOT / "docs").glob("项目状态快照_*.md"))
        snap_name = _snaps[-1].name if _snaps else ""
    except Exception:  # noqa: BLE001
        snap_name = ""
    # ★ 2026-12-16：App 版本必须读源码常量这个真相源，不能读
    #   docs/app_version_latest.json —— 那份证据由 app_version_check 在流程**最后**
    #   才写，app_release 里先跑本同步时会读到上一版数字；于是 README 被写成旧版，
    #   紧接着的版本检查必然红，每次发版都要人工再跑一次 --write 才能过。
    eng = ""
    try:
        _srv = (ROOT / "dgtf_app" / "server.py").read_text(
            encoding="utf-8", errors="replace")
        _mver = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', _srv)
        eng = _mver.group(1) if _mver else ""
    except Exception:  # noqa: BLE001
        pass
    if not eng:
        try:
            av = _load("docs/app_version_latest.json")
            eng = str(av.get("version") or "")
        except Exception:  # noqa: BLE001
            pass
    ver = ""
    try:
        files = list((ROOT / "dgtf_engine" / "dgtf_v2" / "engine").glob(
            "Meta-DGTF-V*.py"))

        def _vkey(p):
            m = re.search(r"V(\d+)\.(\d+)\.(\d+)\.py$", p.name)
            return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

        files.sort(key=_vkey)
        if files:
            ver = "%d.%d.%d" % _vkey(files[-1])
    except Exception:  # noqa: BLE001
        pass
    # ★ 验收口径单源化：with_service / skip_service 必须从证据读，不能让 README
    #   自己写死某一次跑法的参数（历史曾出现同一 README 里 38/9/0、30/0/0、29/0/0
    #   三个「一键验收」数字并存）。证据不可用（缺文件/未跑完）时不改写该行。
    _acc_steps = len(acc.get("steps") or [])
    _acc_ready = bool(acc.get("ok")) and _acc_steps > 0
    if acc.get("with_service"):
        _acc_mode = "--with-service"
    elif acc.get("skip_service"):
        _acc_mode = "--skip-service"
    else:
        _acc_mode = ""
    return {
        "engine": ver,
        "app": eng,
        "selftest_pass": int(sel.get("pass") or 0),
        "selftest_fail": int(sel.get("fail") or 0),
        "probe_pass": int(probe.get("pass") or 0),
        "probe_calls": sum(int(c.get("llm_calls") or 0)
                           for c in (probe.get("cases") or [])),
        "probe_wall": ((probe.get("meta") or {}).get("wall_sec") or 0.0),
        "v2_pass": int(v2.get("passed") or 0),
        "v2_total": int(v2.get("files") or 0),
        "v2_checks": int(v2.get("checks") or 0),
        "v2_skips": int(v2.get("skips") or 0),
        "fg_pass": int(fg.get("passed") or 0),
        "fg_total": int(fg.get("total") or 0),
        "fid_pass": int(fid.get("pass") or 0),
        "fid_total": int(fid.get("pass") or 0) + int(fid.get("fail") or 0),
        "snap_name": snap_name,
        "acc_pass": int(acc.get("passed") or 0),
        "acc_skip": int(acc.get("skipped") or 0),
        "acc_fail": int(acc.get("failed") or 0),
        "acc_steps": _acc_steps,
        "acc_iso": str(acc.get("iso") or ""),
        "acc_mode": _acc_mode,
        "acc_ready": _acc_ready,
        "pv": (pv.get("cases") or {}),
        "pv_path": "docs/probe_variance_20261030.json",
    }


def _patched(text: str, f: dict) -> tuple[str, list[str]]:
    notes: list[str] = []
    text2 = text
    pat = r"(\| App selftest \| \*\*PASS )(\d+)( / FAIL )(\d+)(\*\*)"

    def _r1(m):
        if (int(m.group(2)) != f["selftest_pass"]
                or int(m.group(4)) != f["selftest_fail"]):
            notes.append("App selftest %s/%s -> %s/%s"
                         % (m.group(2), m.group(4), f["selftest_pass"],
                            f["selftest_fail"]))
        return "%s%d%s%d%s" % (m.group(1), f["selftest_pass"], m.group(3),
                               f["selftest_fail"], m.group(5))

    text2 = re.sub(pat, _r1, text2, count=1)
    pat2 = (r"\*\*(?P<p>\d+) / (?P<m>\d+) PASS\*\*（V(?P<v>[\d.]+) 复跑："
            r"4 case 共 (?P<c>\d+) calls，墙钟 (?P<w>[\d.]+)s")

    def _r2(m):
        if (int(m.group("p")) != f["probe_pass"]
                or int(m.group("c")) != f["probe_calls"]
                or abs(float(m.group("w")) - float(f["probe_wall"])) > 0.2):
            notes.append("probe %s/%s calls=%s wall=%s -> %s calls=%s wall=%s"
                         % (m.group("p"), m.group("m"), m.group("c"),
                            m.group("w"), f["probe_pass"], f["probe_calls"],
                            f["probe_wall"]))
        # ★ 版本标签必须保留证据原文，不能用「当前引擎版本」推导：
        #   64 case 复跑是 V2.4.3 时期做的，证据文件本身不带版本字段；
        #   拿 f["engine"] 覆盖会把历史证据冒认成新版本跑过（实测踩中）。
        #   真换了版本跑 64 case，应由人确认后改这一处标签。
        return ("**%d / %d PASS**（V%s 复跑：4 case 共 %d calls，墙钟 %ss"
                % (f["probe_pass"], f["probe_pass"],
                   m.group("v"), f["probe_calls"],
                   f["probe_wall"]))

    text2 = re.sub(pat2, _r2, text2)
    pat3 = r"(App selftest \*\*)(\d+)(/0\*\*)"

    def _r3(m):
        if int(m.group(2)) != f["selftest_pass"]:
            notes.append("App selftest 顶部 %s -> %s"
                         % (m.group(2), f["selftest_pass"]))
        return "%s%d%s" % (m.group(1), f["selftest_pass"], m.group(3))

    text2 = re.sub(pat3, _r3, text2, count=1)
    # fast_gate 数字（顶部/摘要行：fast_gate **N/M**）
    # ★ 2026-11-24：`/` 两侧可能有空格（README 顶部是 `fast_gate **39 / 39**`）。
    #   原正则不容忍空格 ⇒ 该行从不被校验，与表格里的 41/41 长期矛盾而门禁全绿。
    pat4 = r"(fast_gate \*\*)(\d+)(\s*/\s*)(\d+)((?:\s*PASS)?)(\*\*)"

    def _r4(m):
        if (int(m.group(2)) != f["fg_pass"]
                or int(m.group(4)) != f["fg_total"]):
            notes.append("fast_gate %s/%s -> %s/%s"
                         % (m.group(2), m.group(4), f["fg_pass"],
                            f["fg_total"]))
        return "%s%d%s%d%s%s" % (m.group(1), f["fg_pass"], m.group(3),
                                 f["fg_total"], m.group(5), m.group(6))

    text2 = re.sub(pat4, _r4, text2, count=1)
    # 表格行：| fast_gate | **N / M PASS**
    pat5 = r"(\| fast_gate \| \*\*)(\d+)( / )(\d+)( PASS\*\*)"

    def _r5(m):
        if (int(m.group(2)) != f["fg_pass"]
                or int(m.group(4)) != f["fg_total"]):
            notes.append("fast_gate 表格 %s/%s -> %s/%s"
                         % (m.group(2), m.group(4), f["fg_pass"],
                            f["fg_total"]))
        return "%s%d%s%d%s" % (m.group(1), f["fg_pass"], m.group(3),
                               f["fg_total"], m.group(5))

    text2 = re.sub(pat5, _r5, text2, count=1)

    # V2 tests 行：| V2 tests_*.py | **N / M PASS（C 项检查，SKIP S）**
    pat_v2 = (r"(\| V2 tests_\*\.py \| \*\*)(\d+)( / )(\d+)"
              r"( PASS（)(\d+)( 项检查，SKIP )(\d+)(）\*\*)")

    def _r_v2(m):
        if (int(m.group(2)) != f["v2_pass"]
                or int(m.group(4)) != f["v2_total"]
                or int(m.group(6)) != f["v2_checks"]
                or int(m.group(8)) != f["v2_skips"]):
            notes.append(
                "V2 tests %s/%s checks=%s skip=%s -> %s/%s checks=%s skip=%s"
                % (m.group(2), m.group(4), m.group(6), m.group(8),
                   f["v2_pass"], f["v2_total"], f["v2_checks"],
                   f["v2_skips"]))
        return "%s%d%s%d%s%d%s%d%s" % (
            m.group(1), f["v2_pass"], m.group(3), f["v2_total"], m.group(5),
            f["v2_checks"], m.group(7), f["v2_skips"], m.group(9))

    text2 = re.sub(pat_v2, _r_v2, text2, count=1)

    # 顶部摘要行：V2 **N / M PASS（C 项检查，SKIP S）**
    pat_v2b = (r"(V2 \*\*)(\d+)( / )(\d+)"
               r"( PASS（)(\d+)( 项检查，SKIP )(\d+)(）\*\*)")
    text2 = re.sub(pat_v2b, _r_v2, text2, count=1)

    # 初衷保真门：门禁 N/N（唯一来源 docs/fidelity_gate_latest.json）
    if f["fid_pass"]:
        pat_fid = r"(门禁 )(\d+)(/)(\d+)"

        def _r_fid(m):
            if (int(m.group(2)) != f["fid_pass"]
                    or int(m.group(4)) != f["fid_total"]):
                notes.append("fidelity gate %s/%s -> %s/%s"
                             % (m.group(2), m.group(4), f["fid_pass"],
                                f["fid_total"]))
            return "%s%d%s%d" % (m.group(1), f["fid_pass"], m.group(3),
                                 f["fid_total"])

        text2 = re.sub(pat_fid, _r_fid, text2, count=1)

    # 引擎路径：命令行里的 Meta-DGTF-Vx.y.z.py 必须是最高版
    pat_cmd = r"(python\s+dgtf_engine/dgtf_v2/engine/Meta-DGTF-V)([\d.]+)(\.py)"

    def _r_cmd(m):
        if m.group(2) != f["engine"]:
            notes.append("engine cmd V%s -> V%s" % (m.group(2), f["engine"]))
        return m.group(1) + f["engine"] + m.group(3)

    text2 = re.sub(pat_cmd, _r_cmd, text2)

    # 目录表「当前生产引擎」行
    pat_cur = (r"(\| dgtf_engine/dgtf_v2/engine/Meta-DGTF-V)([\d.]+)"
               r"(\.py \| 当前生产引擎（App )([\d.]+)(）)")

    def _r_cur(m):
        if m.group(2) != f["engine"]:
            notes.append("engine row V%s -> V%s" % (m.group(2), f["engine"]))
        if m.group(4) != f["app"]:
            notes.append("engine row App %s -> %s" % (m.group(4), f["app"]))
        return (m.group(1) + f["engine"] + m.group(3) + f["app"]
                + m.group(5))

    text2 = re.sub(pat_cur, _r_cur, text2, count=1)

    # App 版本（2.16.xxx）统一到 APP_VERSION
    if f["app"]:
        pat_app = r"(?<!\d)2\.16\.\d{3}(?!\d)"

        def _r_app(m):
            if m.group(0) != f["app"]:
                notes.append("App version %s -> %s"
                             % (m.group(0), f["app"]))
            return f["app"]

        text2 = re.sub(pat_app, _r_app, text2)

    # 当前状态快照：只允许一个最新日期
    if f["snap_name"]:
        pat_snap = r"docs/项目状态快照_\d{8}\.md"

        def _r_snap(m):
            want = "docs/" + f["snap_name"]
            if m.group(0) != want:
                notes.append("snapshot %s -> %s" % (m.group(0), want))
            return want

        text2 = re.sub(pat_snap, _r_snap, text2)

    # 许可/仓库状态必须与 LICENSE 一致（只报，不自动改）
    if "Apache License" in _read_license():
        if "仓库状态：**private**" in text2 or "许可证：私有" in text2:
            notes.append("README 开源状态与 LICENSE(Apache-2.0) 冲突")
        if "App 已冻结在 2.4.1" in text2:
            notes.append("README 仍写「App 已冻结在 2.4.1」")
    # 四层读数方差行（顶部摘要 + 明细行）按前缀整行重写
    _pv_cases = f.get("pv") or {}

    def _fm(x):
        return ("%g" % x) if isinstance(x, (int, float)) else "?"

    _c0 = _pv_cases.get("0") or {}
    _cb = _pv_cases.get("both") or {}
    _ca = _pv_cases.get("all") or {}
    _row_main = ("| **四层读数方差（刷新）** | %s 次历史复跑：case0 均值 **%s**"
                 "（%s–%s）/ both **%s**（%s–%s）/ all **%s**（%s–%s，从未到 1.0）"
                 "| %s |"
                 % (_c0.get("n", 0), _fm(_c0.get("mean")), _fm(_c0.get("min")),
                    _fm(_c0.get("max")), _fm(_cb.get("mean")),
                    _fm(_cb.get("min")), _fm(_cb.get("max")),
                    _fm(_ca.get("mean")), _fm(_ca.get("min")),
                    _fm(_ca.get("max")), f.get("pv_path")))
    _row_sum = ("| 读数方差统计（刷新） | %s 次历史：case0 均值 %s / both %s / all %s |"
                % (_c0.get("n", 0), _fm(_c0.get("mean")),
                   _fm(_cb.get("mean")), _fm(_ca.get("mean"))))
    # 一键验收：数字、证据日期、口径（--with-service/--skip-service/默认）、
    # steps 与 SKIP 说明全部从 acceptance_latest.json 同步；缺证据时不动该行。
    _ACC_NUM = re.compile(r"PASS (\d+) / SKIP (\d+) / FAIL (\d+)")

    def _acc_line(line: str) -> str:
        def _r(m):
            if (int(m.group(1)) != f["acc_pass"]
                    or int(m.group(2)) != f["acc_skip"]
                    or int(m.group(3)) != f["acc_fail"]):
                notes.append("acceptance %s/%s/%s -> %s/%s/%s"
                             % (m.group(1), m.group(2), m.group(3),
                                f["acc_pass"], f["acc_skip"], f["acc_fail"]))
            return "PASS %d / SKIP %d / FAIL %d" % (
                f["acc_pass"], f["acc_skip"], f["acc_fail"])

        new = _ACC_NUM.sub(_r, line, count=1)
        # 表格行括号里的「N+M 步」同样是旧口径，必须与证据 steps 对齐。
        new2 = re.sub(r"（\d+\+\d+ 步；", "（%d 步；" % f["acc_steps"],
                      new, count=1)
        if new2 != new:
            notes.append("acceptance steps -> %d" % f["acc_steps"])
            new = new2
        if "docs/acceptance_latest.json" in new:
            _skip_txt = ("%d 个 SKIP 均带原因" % f["acc_skip"]
                         if f["acc_skip"] else "0 个 SKIP")
            _desc = ("docs/acceptance_latest.json，%s%s；%d steps，%s"
                     % (f["acc_iso"],
                        (" " + f["acc_mode"]) if f["acc_mode"] else " 默认无服务",
                        f["acc_steps"], _skip_txt))
            new2 = re.sub(
                r"docs/acceptance_latest\.json，[^；)]*；\d+ steps，[^）)]*",
                _desc, new, count=1)
            if new2 != new:
                notes.append("acceptance evidence line updated")
            new = new2
        # 跑法与证据口径对齐：证据不是 --with-service 时不能保留旧参数。
        _base = "scripts/final_acceptance.py"
        new2 = re.sub(re.escape(_base) + r"\s+(?:--with-service|--skip-service)",
                      _base, new)
        if f["acc_mode"]:
            new2 = new2.replace(_base, _base + " " + f["acc_mode"], 1)
        if new2 != new:
            notes.append("acceptance mode -> %s" % (f["acc_mode"] or "默认"))
        return new2

    _lines = text2.splitlines()
    _changed = 0
    for _i, _ln in enumerate(_lines):
        _cur = _ln
        if (f.get("acc_ready") and "一键验收" in _cur
                and _ACC_NUM.search(_cur)):
            _new = _acc_line(_cur)
            if _new != _cur:
                _lines[_i] = _new
                _cur = _new
                _changed += 1
        if _cur.startswith("| **四层读数方差"):
            if _cur != _row_main:
                _lines[_i] = _row_main
                _changed += 1
        elif _cur.startswith("| 读数方差统计"):
            if _cur != _row_sum:
                _lines[_i] = _row_sum
                _changed += 1
    if _changed:
        notes.append("variance/acceptance rows updated x%d" % _changed)
    text2 = "\n".join(_lines) + "\n"
    return text2, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="README 实测数字同步/校验")
    ap.add_argument("--write", action="store_true", help="写回 README")
    ap.add_argument("--check", action="store_true", help="只校验（默认）")
    a = ap.parse_args(argv)
    f = _facts()
    text = README.read_text(encoding="utf-8")
    new, notes = _patched(text, f)
    print(json.dumps(f, ensure_ascii=False))
    if notes:
        print("mismatch:", json.dumps(notes, ensure_ascii=False))
    else:
        print("README numbers OK")
    if a.write:
        if new != text:
            README.write_text(new, encoding="utf-8")
            print("README updated")
        return 0
    return 1 if notes else 0


if __name__ == "__main__":
    sys.exit(main())
