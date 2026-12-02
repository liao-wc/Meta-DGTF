# -*- coding: utf-8 -*-
"""SA dialogue E2E eval (live App): pure chat, memory, local tools."""
import atexit, json, os, secrets, ssl, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()


def _resource_guard(mode):
    guard = ROOT / "scripts" / "local_model_resource_guard.py"
    if not guard.is_file():
        return
    cmd = [sys.executable, str(guard), mode]
    if mode == "isolate":
        cmd += ["--eval-pid", str(os.getpid())]
    try:
        subprocess.run(cmd, capture_output=True, timeout=20)
    except Exception:
        pass


def _isolate_eval():
    _resource_guard("isolate")
    atexit.register(lambda: _resource_guard("restore"))


def _get(path):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + urllib.parse.quote(TOKEN)
    with urllib.request.urlopen(url, context=CTX, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _post(path, body):
    req = urllib.request.Request(
        BASE + path + "?t=" + urllib.parse.quote(TOKEN),
        data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def ask(sid, text, wait_s=35):
    t0 = time.time()
    try:
        r = _post("/api/agent/local/chat/async", {"local_session_id": sid, "text": text})
    except Exception as exc:
        return {"ok": False, "final": "", "executor": "", "backend": "",
                "elapsed": round(time.time() - t0, 2), "error": type(exc).__name__ + ":" + str(exc)[:100]}
    if not r.get("ok"):
        return {"ok": False, "final": "", "executor": "", "backend": "",
                "elapsed": round(time.time() - t0, 2), "error": str(r.get("error"))[:120]}
    entry = {}
    _progress = []
    while time.time() - t0 < wait_s:
        time.sleep(0.3)
        try:
            st = _get("/api/agent/local/chat/status?local_session_id=" + urllib.parse.quote(sid))
        except Exception:
            continue
        entry = st.get("entry") or {}
        _pr = entry.get("progress") or {}
        if isinstance(_pr, dict) and _pr.get("elapsed_s") is not None:
            _v = (str(_pr.get("phase") or ""), float(_pr.get("elapsed_s") or 0))
            if not _progress or _progress[-1] != _v:
                _progress.append(_v)
        if str(entry.get("status") or "") in ("done", "error", "timeout", "interrupted"):
            break
    return {"ok": str(entry.get("status") or "") == "done",
            "progress": _progress,
            "final": str(entry.get("final") or ""),
            "executor": str(entry.get("executor") or ""),
            "backend": str(entry.get("backend") or ""),
            "status": str(entry.get("status") or ""),
            "elapsed": round(time.time() - t0, 2)}


def ask_retry(sid, text, wait_s=60, retries=1):
    """Retry transient timeouts under high local-model load; never retry a completed answer."""
    r = ask(sid, text, wait_s=wait_s)
    tries = 0
    while (not r.get("ok")) and tries < retries:
        tries += 1
        time.sleep(2.0 + tries)
        r = ask(sid, text, wait_s=wait_s)
    return r

def main() -> int:
    _isolate_eval()
    sid = "local-eval-" + secrets.token_hex(4)
    _nonce = secrets.token_hex(3)
    rows = []

    def run(case, text, check, expect=""):
        r = ask_retry(sid, text)
        ok = bool(r.get("ok") and check(r.get("final") or ""))
        rows.append({"case": case, "pass": ok, "expect": expect, **r})
        print(("PASS " if ok else "FAIL ") + case + " %.2fs %s/%s" % (
            r.get("elapsed", 0), r.get("executor"), r.get("backend")), flush=True)
        if not ok:
            print("  final:", str(r.get("final"))[:180], flush=True)
        return r

    run("pure_chat", "用一句话说明你能帮我做什么。（验证码 %s）" % _nonce,
        lambda f: len(f) >= 5, "非空回答")
    ok1 = run("memory_store", "请记住：我的代号是蓝鲸七号。只回复收到。（验证码 %s）" % _nonce,
              lambda f: True)
    run("multi_turn_memory", "我的代号是什么？只回答代号。（验证码 %s）" % _nonce,
        lambda f: "蓝鲸七号" in f, "蓝鲸七号")
    run("local_file_title", "读取 README.md 第一行标题，只回答标题。",
        lambda f: "Meta-DGTF" in f, "Meta-DGTF-道生三阶模型")
    run("followup_line_count", "它的行数是多少？只回答数字。",
        lambda f: f.strip().isdigit(), "沿用上一文件行数")

    run("local_python_exec", '运行 python -c "print(2+3)" 并只回答数字。',
        lambda f: f.strip() == "5", "5")
    run("local_git", '运行 "git status --short" 并只给输出。', lambda f: bool(f.strip()),
        "git 输出")

    run("local_file_count", "统计项目根目录下 .py 文件数量，只回答数字。",
        lambda f: f.strip().isdigit(), "数字")
    run("local_find_file", "查找 README.md，只回答找到的路径。",
        lambda f: "readme.md" in f.lower(), "README 路径")
    run("local_latest_file", "最新 docs/reports 下的 md 文件是哪个？只回答文件名。",
        lambda f: bool(f.strip()) and f.strip().endswith(".md"), "latest md 文件名")

    run("file_summary", "读取 README.md 并总结一句话。",
        lambda f: len(f.strip()) >= 10, "文件总结")

    run("code_search", '搜索 "_agent_local_chat_async_worker" 并说明它做什么。',
        lambda f: len(f.strip()) >= 8, "代码解释")

    run("multi_file_summary", "比较 README.md 和 PROJECT_LAYOUT.md，用两句话说明两者定位差异。",
        lambda f: len(f.strip()) >= 20, "跨文件总结")

    run("multi_step_parallel", "统计项目根目录下 .py 文件数量；读取 README.md 第一行标题。",
          lambda f: ('Meta-DGTF' in f and any(ch.isdigit() for ch in f)),
          "并行多工具结果")

    _edit_file = ROOT / "docs" / "reports" / "_sa_edit_eval.md"
    _edit_file.parent.mkdir(parents=True, exist_ok=True)
    _edit_file.write_text("alpha 原值\n", encoding="utf-8")
    _r = ask_retry(sid, '把 docs/reports/_sa_edit_eval.md 中的 "alpha" 改成 "beta"')
    _ok = bool(_r.get("ok") and "已修改" in _r.get("final", "")
               and "beta" in _edit_file.read_text(encoding="utf-8"))
    rows.append({"case": "file_edit", "pass": _ok, "expect": "alpha→beta",
                 **_r})
    print(("PASS " if _ok else "FAIL ") + "file_edit %.2fs %s/%s" % (
        _r.get("elapsed", 0), _r.get("executor"), _r.get("backend")), flush=True)
    try:
        _edit_file.unlink()
    except Exception:
        pass

    run("system_memory", "本机内存是多少？只回答内存信息。",
        lambda f: 'GB' in f, "内存")
    run("system_clock", "现在几点了？只回答时间。",
        lambda f: ':' in f, "时间")

    _rb_file = ROOT / "docs" / "reports" / "_sa_rollback_eval.md"
    _rb_file.parent.mkdir(parents=True, exist_ok=True)
    _rb_file.write_text("alpha 原值\n", encoding="utf-8")
    _r1 = ask_retry(sid, '把 docs/reports/_sa_rollback_eval.md 中的 "alpha" 改成 "beta"')
    _r2 = ask_retry(sid, '回滚 docs/reports/_sa_rollback_eval.md')
    _rb_ok = bool(_r1.get("ok") and "已修改" in _r1.get("final", "")
                  and _r2.get("ok") and "已回滚" in _r2.get("final", "")
                  and "alpha" in _rb_file.read_text(encoding="utf-8"))
    rows.append({"case": "file_rollback", "pass": _rb_ok, "expect": "beta→alpha",
                 **(_r2 or {})})
    print(("PASS " if _rb_ok else "FAIL ") + "file_rollback %.2fs %s/%s" % (
        _r2.get("elapsed", 0), _r2.get("executor"), _r2.get("backend")), flush=True)
    try:
        _rb_file.unlink()
    except Exception:
        pass

    _w_file = ROOT / "docs" / "reports" / "_sa_create_eval.md"
    try:
        if _w_file.exists(): _w_file.unlink()
    except Exception: pass
    _r1 = ask_retry(sid, '新建 docs/reports/_sa_create_eval.md，内容："hello create"')
    _r2 = ask_retry(sid, '追加到 docs/reports/_sa_create_eval.md 内容："hello append"')
    _wc = _w_file.read_text(encoding="utf-8") if _w_file.exists() else ""
    _w_ok = bool(_r1.get("ok") and _r2.get("ok")
                 and "已创建" in _r1.get("final", "")
                 and "已追加" in _r2.get("final", "")
                 and "hello create" in _wc and "hello append" in _wc)
    rows.append({"case": "file_create_append", "pass": _w_ok,
                 "expect": "create+append", **(_r2 or {})})
    print(("PASS " if _w_ok else "FAIL ") + "file_create_append %.2fs %s/%s" % (
        _r2.get("elapsed", 0), _r2.get("executor"), _r2.get("backend")), flush=True)
    try: _w_file.unlink()
    except Exception: pass

    _me_a = ROOT / "docs" / "reports" / "_sa_me_a.md"
    _me_b = ROOT / "docs" / "reports" / "_sa_me_b.md"
    _me_a.parent.mkdir(parents=True, exist_ok=True)
    _me_a.write_text("alpha A\n", encoding="utf-8")
    _me_b.write_text("alpha B\n", encoding="utf-8")
    _rme = ask_retry(sid, '把 docs/reports/_sa_me_a.md 和 docs/reports/_sa_me_b.md 中的 "alpha" 改成 "beta"')
    _me_ok = bool(_rme.get("ok")
                  and _me_a.read_text(encoding="utf-8").startswith("beta")
                  and _me_b.read_text(encoding="utf-8").startswith("beta"))
    rows.append({"case": "multi_file_edit", "pass": _me_ok, "expect": "both beta",
                 **(_rme or {})})
    print(("PASS " if _me_ok else "FAIL ") + "multi_file_edit %.2fs %s/%s" % (
        _rme.get("elapsed", 0), _rme.get("executor"), _rme.get("backend")), flush=True)
    for _f in (_me_a, _me_b):
        try: _f.unlink()
        except Exception: pass

    _ln_file = ROOT / "docs" / "reports" / "_sa_line_eval.md"
    _ln_file.parent.mkdir(parents=True, exist_ok=True)
    _ln_file.write_text("L1\nL2\nL3\n", encoding="utf-8")
    _rln = ask_retry(sid, '把 docs/reports/_sa_line_eval.md 第 2 行改成 "L2-new"')
    _ln_ok = bool(_rln.get("ok") and "L2-new" in _ln_file.read_text(encoding="utf-8"))
    rows.append({"case": "line_edit", "pass": _ln_ok, "expect": "line 2 replaced",
                 **(_rln or {})})
    print(("PASS " if _ln_ok else "FAIL ") + "line_edit %.2fs %s/%s" % (
        _rln.get("elapsed", 0), _rln.get("executor"), _rln.get("backend")), flush=True)
    try: _ln_file.unlink()
    except Exception: pass

    _gen_file = ROOT / "docs" / "reports" / "_sa_gen_eval.md"
    try:
        if _gen_file.exists(): _gen_file.unlink()
    except Exception: pass
    _rgen = ask_retry(sid, '写一段关于SA的三句话介绍，保存到 docs/reports/_sa_gen_eval.md')
    _gen_txt = _gen_file.read_text(encoding="utf-8") if _gen_file.exists() else ""
    _gen_ok = bool(_rgen.get("ok") and len(_gen_txt.strip()) >= 10)
    rows.append({"case": "generate_and_save", "pass": _gen_ok,
                 "expect": "remote content + local write", **(_rgen or {})})
    print(("PASS " if _gen_ok else "FAIL ") + "generate_and_save %.2fs %s/%s" % (
        _rgen.get("elapsed", 0), _rgen.get("executor"), _rgen.get("backend")), flush=True)
    try: _gen_file.unlink()
    except Exception: pass

    _pt_file = ROOT / "dgtf_memory" / "_sa_eval_test.py"
    _pt_file.parent.mkdir(parents=True, exist_ok=True)
    _pt_file.write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _rpt = ask_retry(sid, '运行 pytest dgtf_memory/_sa_eval_test.py -q 并报告结果。')
    _pt_ok = bool(_rpt.get("ok") and "passed" in (_rpt.get("final") or ""))
    rows.append({"case": "run_pytest", "pass": _pt_ok, "expect": "passed",
                 **(_rpt or {})})
    print(("PASS " if _pt_ok else "FAIL ") + "run_pytest %.2fs %s/%s" % (
        _rpt.get("elapsed", 0), _rpt.get("executor"), _rpt.get("backend")), flush=True)
    try: _pt_file.unlink()
    except Exception: pass

    _d_a = ROOT / "docs" / "reports" / "_sa_diff_a.md"
    _d_b = ROOT / "docs" / "reports" / "_sa_diff_b.md"
    _d_a.parent.mkdir(parents=True, exist_ok=True)
    _d_a.write_text("L1\nL2\n", encoding="utf-8")
    _d_b.write_text("L1\nL2-new\n", encoding="utf-8")
    _rdiff = ask_retry(sid, '比较 docs/reports/_sa_diff_a.md 和 docs/reports/_sa_diff_b.md 的差异。')
    _diff_ok = bool(_rdiff.get("ok") and "L2-new" in (_rdiff.get("final") or ""))
    rows.append({"case": "file_diff", "pass": _diff_ok, "expect": "L2-new diff",
                 **(_rdiff or {})})
    print(("PASS " if _diff_ok else "FAIL ") + "file_diff %.2fs %s/%s" % (
        _rdiff.get("elapsed", 0), _rdiff.get("executor"), _rdiff.get("backend")), flush=True)
    for _f in (_d_a, _d_b):
        try: _f.unlink()
        except Exception: pass

    _ops_a = ROOT / "docs" / "reports" / "_sa_ops_a.md"
    _ops_b = ROOT / "docs" / "reports" / "_sa_ops_b.md"
    _ops_c = ROOT / "docs" / "reports" / "_sa_ops_c.md"
    _ops_dir = ROOT / "docs" / "reports" / "_sa_ops_dir"
    for _f in (_ops_a, _ops_b, _ops_c):
        try: _f.unlink()
        except Exception: pass
    try: _ops_dir.rmdir()
    except Exception: pass
    _ops_a.write_text("ops content\n", encoding="utf-8")
    _r1 = ask_retry(sid, '复制 docs/reports/_sa_ops_a.md 到 docs/reports/_sa_ops_b.md')
    _r2 = ask_retry(sid, '重命名 docs/reports/_sa_ops_b.md 为 docs/reports/_sa_ops_c.md')
    _r3 = ask_retry(sid, '新建目录 docs/reports/_sa_ops_dir')
    _ops_ok = bool(_r1.get("ok") and _r2.get("ok") and _r3.get("ok")
                   and _ops_c.exists() and _ops_dir.is_dir()
                   and "ops content" in _ops_c.read_text(encoding="utf-8"))
    rows.append({"case": "file_ops", "pass": _ops_ok, "expect": "copy+rename+mkdir",
                 **(_r3 or {})})
    print(("PASS " if _ops_ok else "FAIL ") + "file_ops %.2fs %s/%s" % (
        _r3.get("elapsed", 0), _r3.get("executor"), _r3.get("backend")), flush=True)
    for _f in (_ops_a, _ops_b, _ops_c):
        try: _f.unlink()
        except Exception: pass
    try: _ops_dir.rmdir()
    except Exception: pass

    _ar_file = ROOT / "docs" / "reports" / "_sa_autorollback.py"
    _ar_file.parent.mkdir(parents=True, exist_ok=True)
    _ar_file.write_text("x = 1\n", encoding="utf-8")
    _rar = ask_retry(sid, '把 docs/reports/_sa_autorollback.py 中的 "x = 1" 改成 "x = ("')
    _ar_text = _ar_file.read_text(encoding="utf-8") if _ar_file.exists() else ""
    _ar_ok = bool(_ar_text == "x = 1\n" and (
        "syntax_invalid" in str(_rar.get("final") or "")
        or "回滚" in str(_rar.get("final") or "")
        or _rar.get("status") == "error"))
    rows.append({"case": "auto_rollback", "pass": _ar_ok, "expect": "invalid edit restored",
                 **(_rar or {})})
    print(("PASS " if _ar_ok else "FAIL ") + "auto_rollback %.2fs %s/%s" % (
        _rar.get("elapsed", 0), _rar.get("executor"), _rar.get("backend")), flush=True)
    try: _ar_file.unlink()
    except Exception: pass

    _j_file = ROOT / "docs" / "reports" / "_sa_json_eval.json"
    _j_file.parent.mkdir(parents=True, exist_ok=True)
    _j_file.write_text('{"a": {"b": 1}}', encoding="utf-8")
    _jr = ask_retry(sid, '读取 docs/reports/_sa_json_eval.json 的 a.b')
    _jw = ask_retry(sid, '把 docs/reports/_sa_json_eval.json 的 a.b 设为 42')
    import json as _json_eval
    _jdata = _json_eval.loads(_j_file.read_text(encoding="utf-8")) if _j_file.exists() else {}
    _j_ok = bool(_jr.get("ok") and _jw.get("ok") and _jdata.get("a", {}).get("b") == 42)
    rows.append({"case": "json_read_write", "pass": _j_ok, "expect": "read 1 + write 42",
                 **(_jw or {})})
    print(("PASS " if _j_ok else "FAIL ") + "json_read_write %.2fs %s/%s" % (
        _jw.get("elapsed", 0), _jw.get("executor"), _jw.get("backend")), flush=True)
    try: _j_file.unlink()
    except Exception: pass
    _fm_d = ROOT / "docs" / "reports" / "_sa_fsmeta_eval"
    _fm_d.mkdir(parents=True, exist_ok=True)
    _fm_f = _fm_d / "a.txt"
    _fm_f.write_text("hello meta\n", encoding="utf-8")
    _fm1 = ask_retry(sid, 'docs/reports/_sa_fsmeta_eval/a.txt 多大')
    _fm2 = ask_retry(sid, 'docs/reports/_sa_fsmeta_eval/a.txt 修改时间')
    _fm_ok = bool(_fm1.get("ok") and _fm2.get("ok"))
    rows.append({"case": "fs_meta", "pass": _fm_ok, "expect": "size+mtime",
                 **(_fm2 or {})})
    print(("PASS " if _fm_ok else "FAIL ") + "fs_meta %.2fs %s/%s" % (
        _fm2.get("elapsed", 0), _fm2.get("executor"), _fm2.get("backend")), flush=True)
    for _f in (_fm_f,):
        try: _f.unlink()
        except Exception: pass
    try: _fm_d.rmdir()
    except Exception: pass

    _rg_file = ROOT / "dgtf_memory" / "_sa_range_eval.md"
    _rg_file.parent.mkdir(parents=True, exist_ok=True)
    _rg_file.write_text("L1\nL2\nL3\nL4\nL5\n", encoding="utf-8")
    _rrg = ask_retry(sid, '读取 dgtf_memory/_sa_range_eval.md 第 2 到 4 行。')
    _rg_ok = bool(_rrg.get("ok") and "L2" in (_rrg.get("final") or "")
                  and "L4" in (_rrg.get("final") or ""))
    rows.append({"case": "read_range", "pass": _rg_ok, "expect": "lines 2-4",
                 **(_rrg or {})})
    print(("PASS " if _rg_ok else "FAIL ") + "read_range %.2fs %s/%s" % (
        _rrg.get("elapsed", 0), _rrg.get("executor"), _rrg.get("backend")), flush=True)
    try: _rg_file.unlink()
    except Exception: pass
    _tl_file = ROOT / "dgtf_memory" / "_sa_tail_eval.log"
    _tl_file.write_text("\n".join("L%d" % i for i in range(1, 11)) + "\n",
                        encoding="utf-8")
    _rtl = ask_retry(sid, '查看 dgtf_memory/_sa_tail_eval.log 最后3行。')
    _tl_ok = bool(_rtl.get("ok") and "L10" in (_rtl.get("final") or ""))
    rows.append({"case": "tail_log", "pass": _tl_ok, "expect": "last 3 lines",
                 **(_rtl or {})})
    print(("PASS " if _tl_ok else "FAIL ") + "tail_log %.2fs %s/%s" % (
        _rtl.get("elapsed", 0), _rtl.get("executor"), _rtl.get("backend")), flush=True)
    try: _tl_file.unlink()
    except Exception: pass

    _tb_file = ROOT / "docs" / "reports" / "_sa_table_eval.csv"
    _tb_file.write_text("name,age\nAlice,30\nBob,25\nCara,41\n", encoding="utf-8")
    _rtb = ask_retry(sid, '统计 docs/reports/_sa_table_eval.csv 的行数和列名。')
    _tb_ok = bool(_rtb.get("ok") and "3" in (_rtb.get("final") or "")
                  and "name" in (_rtb.get("final") or ""))
    rows.append({"case": "csv_summary", "pass": _tb_ok, "expect": "3 rows and name col",
                 **(_rtb or {})})
    print(("PASS " if _tb_ok else "FAIL ") + "csv_summary %.2fs %s/%s" % (
        _rtb.get("elapsed", 0), _rtb.get("executor"), _rtb.get("backend")), flush=True)
    try: _tb_file.unlink()
    except Exception: pass

    _rnv = ask_retry(sid, '运行 "node --version"。')
    _nv_ok = bool(_rnv.get("ok") and "v" in (_rnv.get("final") or ""))
    rows.append({"case": "node_version", "pass": _nv_ok, "expect": "node version",
                 **(_rnv or {})})
    print(("PASS " if _nv_ok else "FAIL ") + "node_version %.2fs %s/%s" % (
        _rnv.get("elapsed", 0), _rnv.get("executor"), _rnv.get("backend")), flush=True)
    _rpv = ask_retry(sid, '运行 "pnpm --version"。')
    _pv_ok = bool(_rpv.get("ok") and any(c.isdigit() for c in (_rpv.get("final") or "")))
    rows.append({"case": "pnpm_version", "pass": _pv_ok, "expect": "pnpm version",
                 **(_rpv or {})})
    print(("PASS " if _pv_ok else "FAIL ") + "pnpm_version %.2fs %s/%s" % (
        _rpv.get("elapsed", 0), _rpv.get("executor"), _rpv.get("backend")), flush=True)

    import shutil as _shutil
    _fname = "_sa_eval_fe_" + _nonce[:6]
    _fr = ask_retry(sid, "创建前端项目 " + _fname)
    _fs_ok = bool(_fr.get("ok") and _fname in (_fr.get("final") or ""))
    rows.append({"case": "frontend_scaffold", "pass": _fs_ok,
                 "expect": "scaffold static project", **(_fr or {})})
    print(("PASS " if _fs_ok else "FAIL ") + "frontend_scaffold %.2fs %s/%s" % (
        _fr.get("elapsed", 0), _fr.get("executor"), _fr.get("backend")), flush=True)
    _fe = ask_retry(sid, "对 projects/" + _fname + " 做浏览器 E2E")
    _fe_ok = bool(_fe.get("ok") and "PASS" in (_fe.get("final") or ""))
    rows.append({"case": "frontend_e2e", "pass": _fe_ok,
                 "expect": "headless Edge E2E pass", **(_fe or {})})
    print(("PASS " if _fe_ok else "FAIL ") + "frontend_e2e %.2fs %s/%s" % (
        _fe.get("elapsed", 0), _fe.get("executor"), _fe.get("backend")), flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _fname, ignore_errors=True)
    except Exception:
        pass

    _pname = "_sa_eval_prod_" + _nonce[:6]
    _pr = ask_retry(sid, "创建产品 " + _pname + "，需求：做一个可运行的计数器页面；"
                    "验收标准：页面包含标题和计数按钮")
    _pr_ok = bool(_pr.get("ok") and "product" in (_pr.get("final") or "").lower()
                  or _pr.get("ok") and "产品" in (_pr.get("final") or ""))
    rows.append({"case": "product_create", "pass": _pr_ok,
                 "expect": "product docs/tasks", **(_pr or {})})
    print(("PASS " if _pr_ok else "FAIL ") + "product_create %.2fs %s/%s" % (
        _pr.get("elapsed", 0), _pr.get("executor"), _pr.get("backend")), flush=True)
    _pv = ask_retry(sid, "验收产品 " + _pname)
    _pv_ok = bool(_pv.get("ok") and "PASS" in (_pv.get("final") or ""))
    rows.append({"case": "product_verify", "pass": _pv_ok,
                 "expect": "auto acceptance pass + manual pending", **(_pv or {})})
    print(("PASS " if _pv_ok else "FAIL ") + "product_verify %.2fs %s/%s" % (
        _pv.get("elapsed", 0), _pv.get("executor"), _pv.get("backend")), flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _pname, ignore_errors=True)
    except Exception:
        pass

    _rg = ask_retry(sid, '运行 "go version"。')
    _gv_ok = bool(_rg.get("ok") and "go version" in (_rg.get("final") or "").lower())
    rows.append({"case": "go_version", "pass": _gv_ok, "expect": "go version",
                 **(_rg or {})})
    print(("PASS " if _gv_ok else "FAIL ") + "go_version %.2fs %s/%s" % (
        _rg.get("elapsed", 0), _rg.get("executor"), _rg.get("backend")), flush=True)
    _gj = ask_retry(sid, '运行 "java -version"。')
    _jv_ok = bool(_gj.get("ok") and ("openjdk" in (_gj.get("final") or "").lower()
                                      or "version" in (_gj.get("final") or "").lower()))
    rows.append({"case": "java_version", "pass": _jv_ok, "expect": "java version",
                 **(_gj or {})})
    print(("PASS " if _jv_ok else "FAIL ") + "java_version %.2fs %s/%s" % (
        _gj.get("elapsed", 0), _gj.get("executor"), _gj.get("backend")), flush=True)
    _gname = "_sa_eval_go_" + _nonce[:6]
    _gc = ask_retry(sid, "创建 Go 项目 " + _gname)
    _gt = ask_retry(sid, "在 projects/" + _gname + ' 目录运行 "go test ./..."')
    _gr = ask_retry(sid, "在 projects/" + _gname + ' 目录运行 "go run ."')
    _gp_ok = bool(_gc.get("ok") and _gt.get("ok") and _gr.get("ok")
                  and "hello" in (_gr.get("final") or "").lower())
    rows.append({"case": "go_project", "pass": _gp_ok,
                 "expect": "scaffold + test + run",
                 "elapsed": sum(x.get("elapsed", 0) for x in (_gc, _gt, _gr)),
                 "executor": "sa_tool", "backend": "local_multilang"})
    print(("PASS " if _gp_ok else "FAIL ") + "go_project %.2fs sa_tool/local_multilang" % (
        sum(x.get("elapsed", 0) for x in (_gc, _gt, _gr))), flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _gname, ignore_errors=True)
    except Exception:
        pass

    _fd = "_sa_eval_dep_" + _nonce[:6]
    _fc = ask_retry(sid, "创建前端项目 " + _fd)
    _fp = ask_retry(sid, "生成部署产物 projects/" + _fd)
    _fgate = ""
    try:
        import re as _re_dep
        _m = _re_dep.search(r"([0-9a-f]{16})", _fp.get("final") or "")
        _fgate = _m.group(1) if _m else ""
    except Exception:
        _fgate = ""
    _fdry = ask_retry(sid, "部署 dry-run projects/" + _fd)
    _fapp = ask_retry(sid, "批准部署 " + _fgate) if _fgate else {}
    _fex = ask_retry(sid, "执行部署 " + _fgate) if _fgate else {}
    _fpub = ask_retry(sid, "外部发布 projects/" + _fd)
    _dp_ok = bool(_fp.get("ok") and _fgate)
    _dd_ok = bool(_fdry.get("ok"))
    _de_ok = bool(_fex.get("ok"))
    _pub_ok = bool(_fpub.get("ok") is False)
    rows.append({"case": "deploy_plan", "pass": _dp_ok, "expect": "artifact+gate",
                 "elapsed": _fp.get("elapsed", 0), "executor": "sa_tool",
                 "backend": "local_deploy"})
    rows.append({"case": "deploy_dry_run", "pass": _dd_ok, "expect": "checks pass",
                 "elapsed": _fdry.get("elapsed", 0), "executor": "sa_tool",
                 "backend": "local_deploy"})
    rows.append({"case": "deploy_execute", "pass": _de_ok, "expect": "receipt",
                 "elapsed": _fex.get("elapsed", 0), "executor": "sa_tool",
                 "backend": "local_deploy"})
    rows.append({"case": "publish_gate", "pass": _pub_ok, "expect": "blocked",
                 "elapsed": _fpub.get("elapsed", 0), "executor": "sa_tool",
                 "backend": "local_deploy"})
    for _c, _ok in (("deploy_plan", _dp_ok), ("deploy_dry_run", _dd_ok),
                    ("deploy_execute", _de_ok), ("publish_gate", _pub_ok)):
        print(("PASS " if _ok else "FAIL ") + _c, flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _fd, ignore_errors=True)
    except Exception:
        pass

    _xn = "_sa_eval_net_" + _nonce[:6]
    _xc = ask_retry(sid, "创建 .NET 项目 " + _xn, wait_s=90)
    _xb = ask_retry(sid, "在 projects/" + _xn + ' 目录运行 "dotnet build"', wait_s=90)
    _xr = ask_retry(sid, "在 projects/" + _xn + ' 目录运行 "dotnet run"', wait_s=90)
    _net_ok = bool(_xb.get("ok") and _xr.get("ok")
                   and "hello" in (_xr.get("final") or "").lower())
    rows.append({"case": "dotnet_project", "pass": _net_ok,
                 "expect": "build+run", "elapsed": sum(x.get("elapsed", 0) for x in (_xc, _xb, _xr)),
                 "executor": "sa_tool", "backend": "local_multilang"})
    print(("PASS " if _net_ok else "FAIL ") + "dotnet_project", flush=True)
    _rn = "_sa_eval_rust_" + _nonce[:6]
    _rc = ask_retry(sid, "创建 Rust 项目 " + _rn, wait_s=90)
    _rb = ask_retry(sid, "在 projects/" + _rn + ' 目录运行 "cargo build"', wait_s=90)
    _rr = ask_retry(sid, "在 projects/" + _rn + ' 目录运行 "cargo run"', wait_s=90)
    _rust_ok = bool(_rb.get("ok") and _rr.get("ok")
                    and "hello" in (_rr.get("final") or "").lower())
    rows.append({"case": "rust_project", "pass": _rust_ok,
                 "expect": "build+run", "elapsed": sum(x.get("elapsed", 0) for x in (_rc, _rb, _rr)),
                 "executor": "sa_tool", "backend": "local_multilang"})
    print(("PASS " if _rust_ok else "FAIL ") + "rust_project", flush=True)
    _cn = "_sa_eval_c_" + _nonce[:6]
    _cc = ask_retry(sid, "创建 C 项目 " + _cn, wait_s=90)
    _cm = ask_retry(sid, "在 projects/" + _cn + ' 目录运行 "mingw32-make"', wait_s=90)
    _cr = ask_retry(sid, "在 projects/" + _cn + ' 目录运行 "mingw32-make run"', wait_s=90)
    _c_ok = bool(_cm.get("ok") and _cr.get("ok")
                 and "hello" in (_cr.get("final") or "").lower())
    rows.append({"case": "c_project", "pass": _c_ok,
                 "expect": "make+run", "elapsed": sum(x.get("elapsed", 0) for x in (_cc, _cm, _cr)),
                 "executor": "sa_tool", "backend": "local_multilang"})
    print(("PASS " if _c_ok else "FAIL ") + "c_project", flush=True)
    _vn = "_sa_eval_vite_" + _nonce[:6]
    _vc = ask_retry(sid, "创建 Vite 项目 " + _vn, wait_s=90)
    _vi = ask_retry(sid, "在 projects/" + _vn + ' 目录运行 "pnpm install"', wait_s=90)
    _vb = ask_retry(sid, "在 projects/" + _vn + ' 目录运行 "pnpm run build"', wait_s=90)
    _v_ok = bool(_vi.get("ok") and _vb.get("ok")
                 and "built" in (_vb.get("final") or "").lower())
    rows.append({"case": "vite_project", "pass": _v_ok,
                 "expect": "install+build", "elapsed": sum(x.get("elapsed", 0) for x in (_vc, _vi, _vb)),
                 "executor": "sa_tool", "backend": "local_frontend"})
    print(("PASS " if _v_ok else "FAIL ") + "vite_project", flush=True)
    _vh = ask_retry(sid, "对 projects/" + _vn + " 做 HMR 验收", wait_s=120)
    _hmr_ok = bool(_vh.get("ok") and "PASS" in (_vh.get("final") or ""))
    rows.append({"case": "vite_hmr", "pass": _hmr_ok, "expect": "v1->v2 HMR",
                 "elapsed": _vh.get("elapsed", 0), "executor": "sa_tool",
                 "backend": "local_frontend"})
    print(("PASS " if _hmr_ok else "FAIL ") + "vite_hmr", flush=True)
    for _n in (_xn, _rn, _cn, _vn):
        try:
            _shutil.rmtree(ROOT / "projects" / _n, ignore_errors=True)
        except Exception:
            pass

    _an = "_sa_eval_auto_" + _nonce[:6]
    _ab = ask_retry(sid, "自主立项：做一个个人记账网页，产品名：" + _an + "。需求：记录收支、按月份统计；验收标准：产品文档与任务清单存在。")
    _agate = ""
    _apname = ""
    try:
        import re as _re_auto
        _m = _re_auto.search(r"([0-9a-f]{16})", _ab.get("final") or "")
        _agate = _m.group(1) if _m else ""
        _m2 = _re_auto.search(r"projects[\\/]([\w-]+)", _ab.get("final") or "")
        _apname = _m2.group(1) if _m2 else ""
    except Exception:
        pass
    _ab_ok = bool(_ab.get("ok") and _agate and _apname)
    rows.append({"case": "autonomous_baseline", "pass": _ab_ok,
                 "expect": "docs + baseline gate", "elapsed": _ab.get("elapsed", 0),
                 "executor": "sa_tool", "backend": "local_product"})
    print(("PASS " if _ab_ok else "FAIL ") + "autonomous_baseline", flush=True)
    _ac = ask_retry(sid, "确认产品基线 " + _agate) if _agate else {}
    _ac_ok = bool(_ac.get("ok"))
    rows.append({"case": "baseline_confirm", "pass": _ac_ok,
                 "expect": "human gate confirm", "elapsed": _ac.get("elapsed", 0),
                 "executor": "sa_tool", "backend": "local_product"})
    print(("PASS " if _ac_ok else "FAIL ") + "baseline_confirm", flush=True)
    _aa = ask_retry(sid, "自主验收 projects/" + _apname) if _apname else {}
    _aa_ok = bool(_aa.get("ok") and "PASS" in (_aa.get("final") or ""))
    _fgate = ""
    try:
        import re as _re_auto2
        _m3 = _re_auto2.search(r"([0-9a-f]{16})", _aa.get("final") or "")
        _fgate = _m3.group(1) if _m3 else ""
    except Exception:
        pass
    rows.append({"case": "autonomous_accept", "pass": _aa_ok,
                 "expect": "auto acceptance pass", "elapsed": _aa.get("elapsed", 0),
                 "executor": "sa_tool", "backend": "local_product"})
    print(("PASS " if _aa_ok else "FAIL ") + "autonomous_accept", flush=True)
    _af = ask_retry(sid, "最终确认验收 " + _fgate) if _fgate else {}
    _af_ok = bool(_af.get("ok"))
    rows.append({"case": "final_signoff", "pass": _af_ok,
                 "expect": "human final signature", "elapsed": _af.get("elapsed", 0),
                 "executor": "sa_tool", "backend": "local_product"})
    print(("PASS " if _af_ok else "FAIL ") + "final_signoff", flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _apname, ignore_errors=True)
    except Exception:
        pass

    _dn = "_sa_eval_deliver_" + _nonce[:6]
    _db = ask_retry(sid, "自主立项：一个简单的待办清单网页，支持添加/完成/删除，产品名：" + _dn)
    _dgate = ""
    _dname = _dn
    try:
        import re as _re_d
        _m = _re_d.search(r"([0-9a-f]{16})", _db.get("final") or "")
        _dgate = _m.group(1) if _m else ""
        _m2 = _re_d.search(r"projects[\\/]([\w-]+)", _db.get("final") or "")
        if _m2:
            _dname = _m2.group(1)
    except Exception:
        pass
    if _dgate:
        ask(sid, "确认产品基线 " + _dgate)
    _dd = ask_retry(sid, "自主交付 projects/" + _dname, wait_s=120)
    _dd_ok = bool(_dd.get("ok") and "PASS" in (_dd.get("final") or "")
                  and "交付包" in (_dd.get("final") or ""))
    rows.append({"case": "autonomous_delivery", "pass": _dd_ok,
                 "expect": "9-stage delivery + package",
                 "elapsed": _dd.get("elapsed", 0),
                 "executor": "sa_tool", "backend": "local_delivery"})
    print(("PASS " if _dd_ok else "FAIL ") + "autonomous_delivery", flush=True)
    try:
        _shutil.rmtree(ROOT / "projects" / _dname, ignore_errors=True)
        for _pkg in (ROOT / "deliveries").glob(_dname + "_*"):
            _shutil.rmtree(_pkg, ignore_errors=True)
    except Exception:
        pass

    _rp = ask_retry(sid, '请介绍一下这个项目。')
    _p_ok = bool(_rp.get("ok") and "Meta-DGTF" in str(_rp.get("final") or ""))
    rows.append({"case": "project_overview", "pass": _p_ok,
                 "expect": "local project overview", **(_rp or {})})
    print(("PASS " if _p_ok else "FAIL ") + "project_overview %.2fs %s/%s" % (
        _rp.get("elapsed", 0), _rp.get("executor"), _rp.get("backend")), flush=True)

    _rco = ask_retry(sid, '列出 dgtf_super_agent/src/tool_audit.py 的函数和类结构。')
    _co_ok = bool(_rco.get("ok") and "def " in str(_rco.get("final") or ""))
    rows.append({"case": "code_outline", "pass": _co_ok,
                 "expect": "ast outline", **(_rco or {})})
    print(("PASS " if _co_ok else "FAIL ") + "code_outline %.2fs %s/%s" % (
        _rco.get("elapsed", 0), _rco.get("executor"), _rco.get("backend")), flush=True)
    _rpd = ask_retry(sid, '请介绍一下这个项目的架构。', wait_s=50)
    _pd_ok = bool(_rpd.get("ok") and len(str(_rpd.get("final") or "")) >= 20)
    rows.append({"case": "project_detail", "pass": _pd_ok,
                 "expect": "grounded project detail", **(_rpd or {})})
    print(("PASS " if _pd_ok else "FAIL ") + "project_detail %.2fs %s/%s" % (
        _rpd.get("elapsed", 0), _rpd.get("executor"), _rpd.get("backend")), flush=True)

    _lq = ('请详细解释递归的概念、终止条件、常见应用场景、与迭代的区别、'
           '适用边界、性能代价和工程实践注意事项。（验证码 %s）' % _nonce)
    _rlq = ask_retry(sid, _lq, wait_s=120)
    _lq_hb = any(p == "direct" and s >= 1 for (p, s) in (_rlq.get("progress") or []))
    _lq_ok = bool(_rlq.get("ok")
                  and len(str(_rlq.get("final") or "")) >= 60
                  and (_rlq.get("elapsed", 0) <= 6 or _lq_hb))
    rows.append({"case": "long_qa", "pass": _lq_ok,
                 "expect": "direct long answer", **(_rlq or {})})
    print(("PASS " if _lq_ok else "FAIL ") + "long_qa %.2fs %s/%s" % (
        _rlq.get("elapsed", 0), _rlq.get("executor"), _rlq.get("backend")), flush=True)
    _ren = ask_retry(sid, 'What is a Python decorator? Answer briefly. (id %s)' % _nonce,
               wait_s=60)
    _en_ok = bool(_ren.get("ok") and len(str(_ren.get("final") or "")) >= 20)
    rows.append({"case": "english_answer", "pass": _en_ok,
                 "expect": "english answered", **(_ren or {})})
    print(("PASS " if _en_ok else "FAIL ") + "english_answer %.2fs %s/%s" % (
        _ren.get("elapsed", 0), _ren.get("executor"), _ren.get("backend")), flush=True)
    _cq = '请用一句话说明重复问题缓存的作用。（验证码 %s）' % _nonce
    _c1 = ask_retry(sid, _cq, wait_s=40)
    _c2 = ask_retry(sid, _cq, wait_s=20)
    _c_ok = bool(_c1.get("ok") and _c2.get("ok")
                 and _c2.get("backend") == "cache"
                 and float(_c2.get("elapsed") or 99) < 3.0)
    rows.append({"case": "cache_hit", "pass": _c_ok, "expect": "second hit cache",
                 **( _c2 or {})})
    print(("PASS " if _c_ok else "FAIL ") + "cache_hit %.2fs %s/%s" % (
        _c2.get("elapsed", 0), _c2.get("executor"), _c2.get("backend")), flush=True)

    passed = sum(1 for x in rows if x.get("pass"))
    out = {"schema": "sa.dialogue_eval.v1", "ts": time.time(),
           "iso": time.strftime("%Y-%m-%dT%H:%M:%S"), "total": len(rows),
           "passed": passed, "failed": len(rows) - passed,
           "ok": passed == len(rows), "rows": rows}
    p = ROOT / "docs" / "reports" / "sa_dialogue_eval_latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("DIALOGUE EVAL: %d/%d PASS" % (passed, len(rows)), flush=True)
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())