# -*- coding: utf-8 -*-
"""V2.4.30 判据：stdout/stderr 行缓冲（修复日志里输出乱序/被切）。

根因（V2.4.26 真跑 20261227_233516 的 run.log）：
- stdout 重定向到文件时是块缓冲（8KB），vp/print 的进度行要等缓冲满；
  logger 走 stderr 不缓冲，两者写进同一个 run.log ⇒ 日志里
  `🪞 [锚点·重述] {` 与后半截 JSON 被切到别的 HTTP 行之后，无法据日志
  判断哪段输出属于哪次调用。
- 本版：`_force_utf8_streams()` 的 reconfigure 增加
  line_buffering=True, write_through=True。

- A：`_force_utf8_streams` 真实行为（默认块缓冲 → 重配后换行即落盘；
     utf-8 / errors=replace；stderr 同步；无 reconfigure 的流不炸）
- B：接线与版本锚点
- C：3 个变异体判红（去掉行缓冲 / line_buffering=False / 去掉 errors=replace）
"""
from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.30.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2430_slb")


def _mk_wrapper():
    fd, path = tempfile.mkstemp(prefix="dgtf_slb_", suffix=".txt")
    raw = os.fdopen(fd, "wb")
    w = io.TextIOWrapper(raw, encoding="utf-8", errors="strict",
                         line_buffering=False, write_through=False)
    return w, path


def _close_wrapper(w):
    try:
        w.close()
    except Exception:
        pass


def _run_force(eng, out_w, err_w):
    orig_sys = eng.sys
    eng.sys = SimpleNamespace(stdout=out_w, stderr=err_w)
    try:
        eng._force_utf8_streams()
    finally:
        eng.sys = orig_sys


def group_a():
    w_out, p_out = _mk_wrapper()
    w_err, p_err = _mk_wrapper()
    try:
        w_out.write("pre\n")
        ck("A1 默认块缓冲：换行后仍未落盘（前提自证）",
           os.path.getsize(p_out) == 0, os.path.getsize(p_out))
        _run_force(ENG, w_out, w_err)
        ck("A2 stdout reconfigure：utf-8 / errors=replace / 行缓冲",
           w_out.encoding.lower() == "utf-8" and w_out.errors == "replace"
           and w_out.line_buffering is True,
           (w_out.encoding, w_out.errors, w_out.line_buffering))
        sz0 = os.path.getsize(p_out)
        w_out.write("行缓冲\n")
        ck("A3 重配后写入换行即落盘（无需 flush）",
           os.path.getsize(p_out) > sz0, (sz0, os.path.getsize(p_out)))
        ck("A4 stderr 同样被重配",
           w_err.encoding.lower() == "utf-8" and w_err.errors == "replace"
           and w_err.line_buffering is True,
           (w_err.encoding, w_err.errors, w_err.line_buffering))
        sz1 = os.path.getsize(p_err)
        w_err.write("错误流\n")
        ck("A5 stderr 换行即落盘", os.path.getsize(p_err) > sz1)
        try:
            w_out.write("\ud800\n")
            ok_surrogate = True
        except Exception as e:  # noqa: BLE001
            ok_surrogate = False
            _ = e
        ck("A6 errors=replace 生效：孤立代理字符不抛错", ok_surrogate)
    finally:
        _close_wrapper(w_out)
        _close_wrapper(w_err)
        data_out = Path(p_out).read_text(encoding="utf-8", errors="replace")
        data_err = Path(p_err).read_text(encoding="utf-8", errors="replace")
        for p in (p_out, p_err):
            try:
                os.remove(p)
            except OSError:
                pass
    ck("A7 落盘内容完整（含前置缓冲被刷出）",
       "pre\n行缓冲\n" in data_out and "错误流" in data_err, data_out[:60])

    orig_sys = ENG.sys
    try:
        ENG.sys = SimpleNamespace(stdout=None, stderr=None)
        ENG._force_utf8_streams()
        ok_none = True
    except Exception:  # noqa: BLE001
        ok_none = False
    finally:
        ENG.sys = orig_sys
    try:
        ENG.sys = SimpleNamespace(stdout=object(), stderr=object())
        ENG._force_utf8_streams()
        ok_obj = True
    except Exception:  # noqa: BLE001
        ok_obj = False
    finally:
        ENG.sys = orig_sys
    ck("A8 无 reconfigure 的流 / None 不抛错", ok_none and ok_obj,
       (ok_none, ok_obj))


def group_b():
    src = ENG_PATH.read_text(encoding="utf-8")
    ck("B1 reconfigure 带 line_buffering=True",
       src.count("line_buffering=True") == 1
       and 'reconfigure(encoding="utf-8", errors="replace",' in src)
    ck("B2 行缓冲在 _force_utf8_streams 内（stdout/stderr 循环里）",
       0 < src.find("def _force_utf8_streams") < src.find("line_buffering=True")
       < src.find("def ", src.find("def _force_utf8_streams") + 10))
    ck("B3 版本号两处 = 2.4.30",
       "Meta-DGTF-道生三阶模型 · V2.4.30" in src
       and '__version__ = "2.4.30"' in src)


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    rec = ('            stream.reconfigure(encoding="utf-8", errors="replace",\n'
           '                               line_buffering=True, write_through=True)\n')
    ck("C1a 变异体源码含重配行", src.count(rec) == 1)
    m1 = _load_engine("dgtf_v2430_m1", src.replace(
        rec, '            stream.reconfigure(encoding="utf-8", errors="replace")\n', 1))
    w1, p1 = _mk_wrapper()
    e1, pe1 = _mk_wrapper()
    try:
        _run_force(m1, w1, e1)
        sz = os.path.getsize(p1)
        w1.write("x\n")
        grew = os.path.getsize(p1) > sz
        ck("C1b 变异体：去掉行缓冲 ⇒ 换行后不落盘判红",
           grew is False and w1.line_buffering is False,
           (grew, w1.line_buffering))
    finally:
        for w_, p_ in ((w1, p1), (e1, pe1)):
            _close_wrapper(w_)
            try:
                os.remove(p_)
            except OSError:
                pass

    lb = "line_buffering=True, write_through=True"
    ck("C2a 变异体源码含 line_buffering=True", src.count(lb) == 1)
    m2 = _load_engine("dgtf_v2430_m2", src.replace(
        lb, "line_buffering=False, write_through=True", 1))
    w2, p2 = _mk_wrapper()
    e2, pe2 = _mk_wrapper()
    try:
        _run_force(m2, w2, e2)
        ck("C2b 变异体：line_buffering=False ⇒ A2 判红",
           w2.line_buffering is not True, w2.line_buffering)
    finally:
        for w_, p_ in ((w2, p2), (e2, pe2)):
            _close_wrapper(w_)
            try:
                os.remove(p_)
            except OSError:
                pass

    er = 'stream.reconfigure(encoding="utf-8", errors="replace",'
    ck("C3a 变异体源码含 errors=replace", src.count(er) == 1)
    m3 = _load_engine("dgtf_v2430_m3", src.replace(
        er, 'stream.reconfigure(encoding="utf-8",', 1))
    w3, p3 = _mk_wrapper()
    e3, pe3 = _mk_wrapper()
    try:
        _run_force(m3, w3, e3)
        ck("C3b 变异体：去掉 errors=replace ⇒ A2/A6 判红",
           w3.errors != "replace", w3.errors)
    finally:
        for w_, p_ in ((w3, p3), (e3, pe3)):
            _close_wrapper(w_)
            try:
                os.remove(p_)
            except OSError:
                pass


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
