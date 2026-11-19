# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.autonomous import WorkspaceTools, run_dry


class TestAutonomous(unittest.TestCase):
    def test_workspace_tools(self):
        root = Path(tempfile.mkdtemp())
        (root / "README.md").write_text("hello", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("read_file", {"path": "README.md"})
        self.assertTrue(out["ok"])
        self.assertIn("hello", out["output"])
        out = tools.call("write_file", {"path": "x.txt", "content": "ok"})
        self.assertTrue(out["ok"])
        self.assertEqual((root / "x.txt").read_text(encoding="utf-8"), "ok")
        self.assertFalse(tools.call("read_file", {"path": "../outside.txt"})["ok"])
        search = tools.call("search_text", {"pattern": "hello"})
        self.assertTrue(search["ok"])
        self.assertTrue(any("README.md" in x["path"] for x in search["output"]))
        edit = tools.call("edit_file", {"path": "x.txt", "old_text": "ok", "new_text": "done"})
        self.assertTrue(edit["ok"])
        self.assertEqual((root / "x.txt").read_text(encoding="utf-8"), "done")
        self.assertTrue(any(x.get("op") == "write" for x in tools.changed))
        self.assertTrue(any(x.get("op") == "edit" for x in tools.changed))
        self.assertIn("+done", tools.changed[-1].get("diff", ""))
        found = tools.call("find_files", {"pattern": "*.txt", "limit": 10})
        self.assertTrue(found["ok"])
        self.assertIn("x.txt", found["output"])
        web = WorkspaceTools(root, "read-only",
                             search_fn=lambda q: ([{"title": "t", "url": "u", "claim": "c"}], "ok"))
        plan = tools.call("update_plan", {"steps": [{"step": "a", "status": "pending"}]})
        self.assertTrue(plan["ok"])
        self.assertEqual(plan["plan"][0]["step"], "a")
        search = web.call("web_search", {"query": "x"})
        self.assertTrue(search["ok"])
        self.assertEqual(search["output"][0]["url"], "u")
        ro = WorkspaceTools(root, "read-only")
        self.assertFalse(ro.call("write_file", {"path": "y.txt", "content": "x"})["ok"])
        self.assertFalse(ro.call("edit_file", {"path": "x.txt", "old_text": "done", "new_text": "no"})["ok"])

    def test_approval_mode_tools(self):
        root = Path(tempfile.mkdtemp())
        seen = []

        def ask(tool, args):
            seen.append(tool)
            return tool != "write_file"  # write denied, others allowed

        tools = WorkspaceTools(root, "approval", approval_fn=ask)
        self.assertFalse(tools.call("write_file", {"path": "a.txt", "content": "x"})["ok"])
        tools2 = WorkspaceTools(root, "approval", approval_fn=lambda t, a: True)
        self.assertTrue(tools2.call("write_file", {"path": "a.txt", "content": "x"})["ok"])
        self.assertIn("write_file", seen)

    def test_document_readers(self):
        import zipfile
        root = Path(tempfile.mkdtemp())
        docx = root / "a.docx"
        with zipfile.ZipFile(docx, "w") as z:
            z.writestr("word/document.xml",
                       "<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'>"
                       "<w:body><w:p><w:r><w:t>Hello DOCX</w:t></w:r></w:p></w:body></w:document>")
        xlsx = root / "a.xlsx"
        with zipfile.ZipFile(xlsx, "w") as z:
            z.writestr("xl/sharedStrings.xml",
                       "<sst xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'>"
                       "<si><t>Name</t></si><si><t>Alice</t></si></sst>")
            z.writestr("xl/worksheets/sheet1.xml",
                       "<worksheet xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'>"
                       "<sheetData><row><c t='s'><v>0</v></c><c t='s'><v>1</v></c></row>"
                       "</sheetData></worksheet>")
        tools = WorkspaceTools(root, "read-only")
        pptx = root / "a.pptx"
        with zipfile.ZipFile(pptx, "w") as z:
            z.writestr("ppt/slides/slide1.xml",
                       "<p:sld xmlns:p='http://schemas.openxmlformats.org/presentationml/2006/main' "
                       "xmlns:a='http://schemas.openxmlformats.org/drawingml/2006/main'>"
                       "<a:t>Hello PPTX</a:t></p:sld>")
        d = tools.call("read_docx", {"path": "a.docx"})
        self.assertTrue(d["ok"])
        self.assertIn("Hello DOCX", d["output"])
        x = tools.call("read_xlsx", {"path": "a.xlsx"})
        self.assertTrue(x["ok"])
        self.assertIn("Name", x["output"])
        self.assertIn("Alice", x["output"])
        pp = tools.call("read_pptx", {"path": "a.pptx"})
        self.assertTrue(pp["ok"])
        self.assertIn("Hello PPTX", pp["output"])

    def test_background_shell(self):
        import sys as _sys
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        cmd = '"%s" -c "import time; time.sleep(0.2); print(12345)"' % _sys.executable
        try:
            out = tools.call("run_shell", {"command": cmd, "background": True})
            self.assertTrue(out["ok"])
            jid = out["job_id"]
            last = ""
            for _ in range(20):
                got = tools.call("shell_output", {"job_id": jid, "wait_seconds": 1})
                last = got.get("output") or ""
                if "12345" in last and not got.get("running"):
                    break
            self.assertIn("12345", last)
        finally:
            tools.close()

    def test_run_python(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("run_python", {"code": "print(6*7)"})
        self.assertTrue(out["ok"])
        self.assertIn("42", out["output"])

    def test_file_ops(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        (root / "a.txt").write_text("hello", encoding="utf-8")
        self.assertTrue(tools.call("make_dir", {"path": "sub"})["ok"])
        self.assertTrue(tools.call("copy_file", {"src": "a.txt", "dst": "sub/b.txt"})["ok"])
        self.assertTrue((root / "sub" / "b.txt").is_file())
        self.assertTrue(tools.call("move_file", {"src": "sub/b.txt", "dst": "c.txt"})["ok"])
        self.assertTrue((root / "c.txt").is_file())

    def test_delegate_task(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        (root / "x.txt").write_text("hi", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                if self.total_calls == 1:
                    return SimpleNamespace(content="", tool_calls=[SimpleNamespace(
                        id="c1", function=SimpleNamespace(name="list_files",
                                                          arguments='{"limit":5}'))])
                return SimpleNamespace(content="子任务完成", tool_calls=[])
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        out = ex._delegate_task({"task": "看看文件", "max_steps": 2})
        self.assertTrue(out["ok"])
        self.assertIn("子任务完成", out["output"])

    def test_tool_cache(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        class FakeTools:
            def __init__(self):
                self.calls = 0
            def call(self, name, args):
                self.calls += 1
                return {"ok": True, "output": "x" * 5000}
        class FakeLLM:
            total_tokens = 0
        tools = FakeTools()
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        a = ex._call_tool("mcp__fs__read_file", {"path": "x", "max_chars": 100})
        b = ex._call_tool("mcp__fs__read_file", {"path": "x", "max_chars": 300})
        self.assertTrue(a["ok"])
        self.assertEqual(len(a["output"]), 100)
        self.assertTrue(b.get("_cached"))
        self.assertEqual(len(b["output"]), 300)
        self.assertEqual(tools.calls, 1)

    def test_parallel_delegate(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "read-only")
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                return SimpleNamespace(content="done", tool_calls=[])
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        out = ex._parallel_delegate({"tasks": ["a", "b", "c"]})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 3)
        self.assertTrue(all(x["output"] == "done" for x in out["output"]))

    def test_parallel_delegate_timeout(self):
        import time
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        class FakeLLM:
            total_tokens = 0
        ex = AutonomousPhaseExecutor(FakeLLM(), None, "task", lambda ev: None)
        def slow(args, phase="all"):
            time.sleep(12)
            return {"ok": True, "output": "late"}
        ex._delegate_task = slow
        out = ex._parallel_delegate({"tasks": ["a", "b"], "timeout_seconds": 10})
        self.assertEqual(out["count"], 2)
        self.assertFalse(out["ok"])
        self.assertTrue(all(x.get("error") == "parallel_delegate_timeout" for x in out["output"]))

    def test_parallel_delegate_partial_failure(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "read-only")
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                q = messages[-1]["content"]
                if "bad" in q:
                    raise RuntimeError("injected failure")
                return SimpleNamespace(content="ok:" + q, tool_calls=[])
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        out = ex._parallel_delegate({"tasks": ["good1", "bad", "good2"]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["count"], 3)
        self.assertTrue(out["output"][0]["ok"])
        self.assertFalse(out["output"][1]["ok"])
        self.assertTrue(out["output"][2]["ok"])

    def test_parallel_research(self):
        from types import SimpleNamespace
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                q = messages[-1]["content"]
                return SimpleNamespace(content="answer:" + q)
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        ex = AutonomousPhaseExecutor(FakeLLM(), None, "task", lambda ev: None)
        out = ex._parallel_research({"questions": ["q1", "q2", "q3"]})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 3)
        self.assertTrue(all(x["answer"].startswith("answer:") for x in out["output"]))

    def test_interactive_shell(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("shell_open", {"command": "python -u -i"})
        self.assertTrue(out["ok"])
        sid = out["session_id"]
        try:
            listed = tools.call("list_interactive_shells", {})
            self.assertTrue(listed["ok"])
            self.assertTrue(any(x["session_id"] == sid for x in listed["output"]))
            tools.call("shell_read", {"session_id": sid, "wait_seconds": 1.0})
            self.assertTrue(tools.call("shell_send", {"session_id": sid, "text": "print(6*7)"})["ok"])
            got = tools.call("shell_read", {"session_id": sid, "wait_seconds": 1.0})
            self.assertIn("42", got["output"])
        finally:
            tools.call("shell_close", {"session_id": sid})

    def test_list_shell_jobs(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("run_shell", {"command": "python -c \"import time; time.sleep(2)\"",
                                       "background": True})
        self.assertTrue(out["ok"])
        jobs = tools.call("list_shell_jobs", {})
        self.assertTrue(jobs["ok"])
        self.assertTrue(any(x["job_id"] == out["job_id"] for x in jobs["output"]))
        tools.call("shell_stop", {"job_id": out["job_id"]})

    def test_diff_files(self):
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
        (root / "b.txt").write_text("one\nthree\n", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("diff_files", {"path_a": "a.txt", "path_b": "b.txt"})
        self.assertTrue(out["ok"])
        self.assertTrue(out["changed"])
        self.assertIn("-two", out["output"])
        self.assertIn("+three", out["output"])

    def test_browser_download(self):
        import http.server, threading
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/":
                    body = b"<a id='d' href='/file' download>dl</a>"
                    self.send_response(200); self.send_header("Content-Type", "text/html")
                    self.send_header("Content-Length", str(len(body))); self.end_headers()
                    self.wfile.write(body)
                else:
                    body = b"hello-download"
                    self.send_response(200)
                    self.send_header("Content-Disposition", "attachment; filename=dl.txt")
                    self.send_header("Content-Length", str(len(body))); self.end_headers()
                    self.wfile.write(body)
            def log_message(self, *a):
                return
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        root = Path(tempfile.mkdtemp())
        changed = []
        tools = WorkspaceTools(root, "read-only", changed=changed)
        try:
            nav = tools.call("browser_navigate", {"url": "http://127.0.0.1:%d/" % srv.server_port})
            self.assertTrue(nav["ok"])
            got = tools.call("browser_download", {"selector": "#d", "timeout": 15})
            self.assertTrue(got["ok"], got)
            # Playwright download temp file can race on busy hosts; retry once
            for _attempt in range(2):
                try:
                    body = Path(got["path"]).read_text(encoding="utf-8")
                    break
                except FileNotFoundError:
                    if _attempt:
                        raise
                    import time as _t
                    _t.sleep(0.5)
                    got = tools.call("browser_download", {"selector": "#d",
                                                          "timeout": 15})
            self.assertEqual(body, "hello-download")
            dl = [x for x in changed if x.get("op") == "download"]
            self.assertTrue(dl)
            self.assertTrue(any(str(x.get("mime") or "").startswith(
                "text/plain") for x in dl), dl)
        finally:
            tools.close()
            srv.shutdown()

    def test_browser_pdf(self):
        root = Path(tempfile.mkdtemp())
        changed = []
        tools = WorkspaceTools(root, "workspace-write", changed=changed)
        try:
            nav = tools.call("browser_navigate", {"url": "data:text/html,<html><body><h1>PDF</h1></body></html>"})
            self.assertTrue(nav["ok"])
            got = tools.call("browser_pdf", {"path": "out.pdf"})
            self.assertTrue(got["ok"], got)
            raw = (root / "out.pdf").read_bytes()
            self.assertTrue(raw.startswith(b"%PDF"))
            self.assertTrue(any(x.get("op") == "pdf" for x in changed))
        finally:
            tools.close()

    def test_tool_cache_path_forms(self):
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        (root / "c.txt").write_text("cache-path", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        class FakeLLM:
            total_tokens = 0
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        try:
            a = ex._call_tool("read_file", {"path": "c.txt", "max_chars": 4000})
            b = ex._call_tool("read_file", {"path": str(root / "c.txt"), "max_chars": 4000})
            self.assertTrue(a["ok"] and b["ok"])
            self.assertTrue(b.get("_cached"), b)
        finally:
            tools.close()

    def test_tool_cache_parallel_same_key(self):
        from concurrent.futures import ThreadPoolExecutor
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        (root / "p.txt").write_text("parallel-cache", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        class FakeLLM:
            total_tokens = 0
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fs = [pool.submit(ex._call_tool, "read_file", {"path": "p.txt"}) for _ in range(2)]
                outs = [f.result() for f in fs]
            self.assertTrue(all(o["ok"] for o in outs))
            self.assertTrue(any(o.get("_cached") for o in outs), outs)
            self.assertEqual(ex.cache_hits, 1)
        finally:
            tools.close()

    def test_ocr_image(self):
        import shutil
        import sys as _sys
        if _sys.platform != "win32":
            self.skipTest("windows ocr")
        src = Path(__file__).resolve().parent / "fixtures" / "ocr_sample.png"
        root = Path(tempfile.mkdtemp())
        shutil.copy2(src, root / "ocr.png")
        tools = WorkspaceTools(root, "read-only")
        try:
            out = tools.call("ocr_image", {"path": "ocr.png"})
            self.assertTrue(out.get("ok"), out)
            self.assertIn("HELLO", out.get("output") or "")
            out2 = tools.call("ocr_image", {"path": "ocr.png", "language": "en-US"})
            self.assertTrue(out2.get("ok"), out2)
            self.assertIn("HELLO", out2.get("output") or "")
        finally:
            tools.close()

    def test_transcribe_audio(self):
        import shutil
        import sys as _sys
        if _sys.platform != "win32":
            self.skipTest("windows asr")
        src = Path(__file__).resolve().parent / "fixtures" / "speech_en.wav"
        root = Path(tempfile.mkdtemp())
        shutil.copy2(src, root / "s.wav")
        tools = WorkspaceTools(root, "read-only")
        try:
            out = tools.call("transcribe_audio", {"path": "s.wav", "language": "en-US"})
            self.assertTrue(out.get("ok"), out)
            self.assertTrue(str(out.get("output") or "").strip(), out)
            self.assertIn("low_confidence", out)
        finally:
            tools.close()

    def test_git_add_commit(self):
        import subprocess
        root = Path(tempfile.mkdtemp())
        subprocess.run(["git", "init"], cwd=str(root), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root),
                       encoding="utf-8", errors="replace")
        subprocess.run(["git", "config", "user.name", "Test"], cwd=str(root),
                       encoding="utf-8", errors="replace")
        (root / "a.txt").write_text("x", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        self.assertTrue(tools.call("git_add", {"paths": ["a.txt"]})["ok"])
        self.assertTrue(tools.call("git_commit", {"message": "add a"})["ok"])
        log = tools.call("git_log", {"limit": 3})
        self.assertTrue(log["ok"])
        self.assertIn("add a", log["output"])
        br = tools.call("git_branches", {})
        self.assertTrue(br["ok"])
        self.assertIn("*", br["output"])
        show = tools.call("git_show", {"ref": "HEAD"})
        self.assertTrue(show["ok"])

    def test_git_status(self):
        import subprocess
        root = Path(tempfile.mkdtemp())
        subprocess.run(["git", "init"], cwd=str(root), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
        (root / "a.txt").write_text("x", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("git_status", {})
        self.assertTrue(out["ok"])
        self.assertIn("a.txt", out["output"])

    def test_http_request(self):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"ok": true}')
            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
        srv = HTTPServer(("127.0.0.1", 0), H)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            root = Path(tempfile.mkdtemp())
            tools = WorkspaceTools(root, "workspace-write")
            url = "http://127.0.0.1:%d/x" % srv.server_port
            got = tools.call("http_request", {"url": url})
            self.assertTrue(got["ok"])
            self.assertIn("ok", got["output"])
            posted = tools.call("http_request", {"url": url, "method": "POST", "body": "hello"})
            self.assertTrue(posted["ok"])
            self.assertIn("hello", posted["output"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_process_list(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("process_list", {"limit": 5})
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(out["count"], 1)
        self.assertIn("pid", out["output"][0])

    def test_system_info(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("system_info", {})
        self.assertTrue(out["ok"])
        self.assertIn("os", out["output"])
        self.assertGreater(out["output"]["disk_total_gb"], 0)

    def test_yaml_read_write(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_yaml", {"path": "a.yaml", "data": {"name": "dgtf", "n": 3}})
        self.assertTrue(out["ok"])
        got = tools.call("read_yaml", {"path": "a.yaml"})
        self.assertTrue(got["ok"])
        self.assertEqual(got["output"]["name"], "dgtf")
        self.assertEqual(got["output"]["n"], 3)

    def test_write_json_csv(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        j = tools.call("write_json", {"path": "a.json", "data": {"x": 1, "名": "值"}})
        self.assertTrue(j["ok"])
        self.assertIn("\"名\"", (root / "a.json").read_text(encoding="utf-8"))
        c = tools.call("write_csv", {"path": "a.csv", "headers": ["id", "name"],
                                     "rows": [[1, "a"], [2, "b"]]})
        self.assertTrue(c["ok"])
        self.assertIn("id,name", (root / "a.csv").read_text(encoding="utf-8"))

    def test_create_archive(self):
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("a", encoding="utf-8")
        (root / "d").mkdir()
        (root / "d" / "b.txt").write_text("b", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("create_archive", {"archive": "out.zip", "paths": ["a.txt", "d"]})
        self.assertTrue(out["ok"])
        self.assertEqual(out["files"], 2)
        self.assertTrue((root / "out.zip").is_file())
        listed = tools.call("list_archive", {"path": "out.zip"})
        names = [x["name"] for x in listed["output"]]
        self.assertIn("a.txt", names)

    def test_review_gate_negative_blocks(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import run_autonomous
        root = Path(tempfile.mkdtemp())
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                text = "\n".join(str(m.get("content") or "") for m in messages)
                if "最终复核器" in text:
                    return SimpleNamespace(content="任务未完成，关键步骤缺失。", tool_calls=[])
                return SimpleNamespace(content="ok", tool_calls=[])
        events = []
        out = run_autonomous("回答问题", FakeLLM(), root,
                             lambda ev: events.append(ev), permission="read-only",
                             max_steps=4, max_tool_steps=1, self_review=True)
        done = [e for e in events if e.get("type") == "done"][-1]
        self.assertEqual(done.get("status"), "blocked")
        self.assertEqual(done.get("warning"), "review_incomplete")
        self.assertIn("[复核未通过]", str((out.get("total") or {}).get("answer") or ""))

    def test_review_auto_repair_positive(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import run_autonomous
        root = Path(tempfile.mkdtemp())
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
                self.reviews = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                text = "\n".join(str(m.get("content") or "") for m in messages)
                if "最终复核器" in text:
                    self.reviews += 1
                    if self.reviews == 1:
                        return SimpleNamespace(content="任务未完成，关键步骤缺失。", tool_calls=[])
                    return SimpleNamespace(content="复核通过，任务完成，未发现遗漏。", tool_calls=[])
                if "自动修复器" in text:
                    return SimpleNamespace(content="修订后的最终答案：任务已完成。", tool_calls=[])
                return SimpleNamespace(content="ok", tool_calls=[])
        events = []
        llm = FakeLLM()
        out = run_autonomous("回答问题", llm, root,
                             lambda ev: events.append(ev), permission="read-only",
                             max_steps=4, max_tool_steps=1, self_review=True)
        done = [e for e in events if e.get("type") == "done"][-1]
        self.assertEqual(done.get("status"), "done")
        self.assertEqual(done.get("review_repairs"), 1)
        self.assertIsInstance(done.get("repair_deltas"), list)
        self.assertEqual(len(done.get("repair_deltas") or []), 1)
        self.assertEqual((out.get("total") or {}).get("review_repairs"), 1)
        self.assertGreaterEqual(llm.reviews, 2)
        self.assertTrue(any(e.get("type") == "repair" and "自动修复" in str(e.get("text"))
                            for e in events))
        self.assertTrue(any(e.get("type") == "review" and e.get("negative") is True
                            for e in events))
        self.assertTrue(any(e.get("type") == "repair" and e.get("attempt") == 1
                            and int(e.get("chars") or 0) > 0
                            and "before_chars" in e and "delta" in e for e in events))

    def test_review_gate_positive_not_blocked(self):
        from dgtf_super_agent.src.autonomous import _review_is_negative
        positive = ("复核：任务要求精确替换并只回答 ok，最终答案与回读证据一致。"
                    "阶段摘要未明确说明校验通过，但工具证据完整，未发现关键步骤遗漏，整体任务完成。")
        self.assertFalse(_review_is_negative(positive))
        self.assertFalse(_review_is_negative("未发现遗漏，任务完成。"))
        self.assertTrue(_review_is_negative("任务未完成，关键步骤缺失。"))
        self.assertFalse(_review_is_negative("并非未完成，整体任务完成。"))

    def test_read_task_not_write_gate(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import run_autonomous
        root = Path(tempfile.mkdtemp())
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
            def chat(self, messages, **kw):
                self.total_calls += 1
                return SimpleNamespace(content="2.4.1", tool_calls=[])
        events = []
        out = run_autonomous("读取 README.md，只回答 App 版本号。", FakeLLM(), root,
                             lambda ev: events.append(ev), permission="read-only",
                             max_steps=4, max_tool_steps=1, self_review=False)
        self.assertNotIn("[未检测到文件变更]", str((out.get("total") or {}).get("answer") or ""))
        self.assertFalse(any(e.get("type") == "retry" for e in events))

    def test_write_retry_path(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import run_autonomous
        root = Path(tempfile.mkdtemp())
        class FakeLLM:
            def __init__(self):
                self.total_tokens = 0
                self.total_calls = 0
                self.did_write = False
            def chat(self, messages, **kw):
                self.total_calls += 1
                text = "\n".join(str(m.get("content") or "") for m in messages)
                if "上一次没有产生任何文件变更" in text:
                    if not self.did_write:
                        self.did_write = True
                        return SimpleNamespace(content="", tool_calls=[SimpleNamespace(
                            id="c1", function=SimpleNamespace(name="write_file",
                                                              arguments='{"path":"a.txt","content":"hello"}'))])
                    return SimpleNamespace(content="done", tool_calls=[])
                return SimpleNamespace(content="ok", tool_calls=[])
        events = []
        out = run_autonomous("创建 a.txt，内容 hello", FakeLLM(), root,
                             lambda ev: events.append(ev), permission="workspace-write",
                             max_steps=4, max_tool_steps=1, self_review=False)
        self.assertTrue((root / "a.txt").is_file())
        self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "hello")
        self.assertTrue(any(e.get("type") == "retry" for e in events))

    def test_write_verified_after_read(self):
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("hello", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        class FakeLLM:
            total_tokens = 0
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "替换文件内容", lambda ev: None)
        ex._call_tool("edit_file", {"path": "a.txt", "old_text": "hello", "new_text": "world"})
        self.assertFalse(ex.write_state.get("verified"))
        ex._call_tool("read_file", {"path": "a.txt"})
        self.assertTrue(ex.write_state.get("verified"))

    def test_cache_invalidated_by_edit(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("hello", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        class FakeLLM:
            total_tokens = 0
        ex = AutonomousPhaseExecutor(FakeLLM(), tools, "task", lambda ev: None)
        first = ex._call_tool("read_file", {"path": "a.txt"})
        self.assertEqual(first["output"], "hello")
        edited = ex._call_tool("edit_file", {"path": "a.txt", "old_text": "hello", "new_text": "world"})
        self.assertTrue(edited["ok"])
        second = ex._call_tool("read_file", {"path": "a.txt"})
        self.assertFalse(second.get("_cached"))
        self.assertEqual(second["output"], "world")

    def test_sqlite_query(self):
        import sqlite3
        root = Path(tempfile.mkdtemp())
        db = root / "x.db"
        con = sqlite3.connect(str(db))
        con.execute("create table t (id integer, name text)")
        con.executemany("insert into t values (?, ?)", [(1, "a"), (2, "b")])
        con.commit()
        con.close()
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("sqlite_query", {"path": "x.db", "sql": "select * from t order by id"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["output"][0], [1, "a"])
        bad = tools.call("sqlite_query", {"path": "x.db", "sql": "delete from t"})
        self.assertFalse(bad["ok"])

    def test_video_metadata(self):
        root = Path(tempfile.mkdtemp())
        def box(typ, payload):
            return (8 + len(payload)).to_bytes(4, "big") + typ + payload
        ftyp = box(b"ftyp", b"isom" + b"\x00\x00\x00\x00" + b"isom")
        mvhd_payload = (b"\x00\x00\x00\x00" + b"\x00" * 8
                        + (1000).to_bytes(4, "big") + (5000).to_bytes(4, "big")
                        + b"\x00" * 80)
        moov = box(b"moov", box(b"mvhd", mvhd_payload))
        (root / "v.mp4").write_bytes(ftyp + moov)
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("read_video", {"path": "v.mp4"})
        self.assertTrue(out["ok"])
        self.assertAlmostEqual(out["duration_s"], 5.0, places=2)

    def test_audio_metadata(self):
        import wave
        root = Path(tempfile.mkdtemp())
        path = root / "a.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 800)
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("read_audio", {"path": "a.wav"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["output"]["sample_rate"], 8000)
        self.assertAlmostEqual(out["duration_s"], 0.1, places=2)

    def test_image_metadata(self):
        import base64
        root = Path(tempfile.mkdtemp())
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl9sAAAAASUVORK5CYII=")
        (root / "a.png").write_bytes(png)
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("read_image", {"path": "a.png"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["format"], "png")
        self.assertEqual(out["width"], 1)
        self.assertEqual(out["height"], 1)

    def test_archive_tools(self):
        import zipfile
        root = Path(tempfile.mkdtemp())
        z = root / "a.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("dir/hello.txt", "hello archive")
        tools = WorkspaceTools(root, "workspace-write")
        listed = tools.call("list_archive", {"path": "a.zip"})
        self.assertTrue(listed["ok"])
        self.assertIn("dir/hello.txt", [x["name"] for x in listed["output"]])
        out = tools.call("extract_archive", {"path": "a.zip", "dest": "unpacked"})
        self.assertTrue(out["ok"])
        self.assertTrue((root / "unpacked" / "dir" / "hello.txt").is_file())

    def test_long_term_memory(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("remember", {"text": "项目代号星图", "tags": ["project"]})
        self.assertTrue(out["ok"])
        got = tools.call("recall", {"query": "星图"})
        self.assertTrue(got["ok"])
        self.assertIn("项目代号星图", got["output"][0]["text"])
        read_only = WorkspaceTools(root, "read-only")
        self.assertFalse(read_only.call("remember", {"text": "x"})["ok"])

    def test_memory_forget(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        self.assertTrue(tools.call("remember", {"text": "alpha"})["ok"])
        self.assertTrue(tools.call("remember", {"text": "alpha"})["ok"])
        got = tools.call("recall", {"query": "alpha"})
        self.assertEqual(len(got["output"]), 1)
        out = tools.call("forget", {"query": "alpha"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["removed"], 1)
        self.assertEqual(tools.call("recall", {"query": "alpha"})["count"], 0)

    def test_memory_tools(self):
        root = Path(tempfile.mkdtemp())
        sess = root / "dgtf_memory" / "agent_console" / "sessions"
        sess.mkdir(parents=True)
        (sess / "s1.json").write_text(
            '[{"task":"修复登录问题","final":"已修复登录重试"}]', encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        got = tools.call("search_memory", {"query": "登录"})
        self.assertTrue(got["ok"])
        self.assertEqual(got["output"][0]["session_id"], "s1")
        got = tools.call("read_memory", {"session_id": "s1"})
        self.assertTrue(got["ok"])
        self.assertIn("修复登录问题", got["output"][0]["task"])

    def test_run_skill(self):
        root = Path(tempfile.mkdtemp())
        d = root / "dgtf_memory" / "agent_skills" / "demo"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
        (d / "run.py").write_text(
            "import os, json\nprint('SKILL', os.environ.get('DGTF_SKILL_NAME'))\n"
            "print(os.environ.get('DGTF_SKILL_ARGS'))\n", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("run_skill", {"name": "demo", "args": {"x": 1}})
        self.assertTrue(out["ok"])
        self.assertIn("SKILL demo", out["output"])
        self.assertIn('"x": 1', out["output"])

    def test_skills(self):
        root = Path(tempfile.mkdtemp())
        d = root / "dgtf_memory" / "agent_skills" / "demo"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("# Demo Skill\n\nSteps.", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        got = tools.call("list_skills", {})
        self.assertTrue(got["ok"])
        self.assertEqual(got["output"][0]["name"], "demo")
        read = tools.call("read_skill", {"name": "demo"})
        self.assertTrue(read["ok"])
        self.assertIn("Demo Skill", read["output"])
        self.assertFalse(tools.call("read_skill", {"name": "../x"})["ok"])

    def test_data_files(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_csv", {"path": "d.csv", "rows": [["a", "b"], ["1", "2"]]})
        self.assertTrue(out["ok"])
        got = tools.call("read_csv", {"path": "d.csv"})
        self.assertTrue(got["ok"])
        self.assertEqual(got["output"][0], ["a", "b"])
        out = tools.call("write_json", {"path": "d.json", "data": {"a": 1}})
        self.assertTrue(out["ok"])
        got = tools.call("read_json", {"path": "d.json"})
        self.assertTrue(got["ok"])
        self.assertEqual(got["output"]["a"], 1)

    def test_write_pdf(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_pdf", {"path": "out.pdf",
                                       "paragraphs": ["Hello PDF", "Second line"]})
        self.assertTrue(out["ok"])
        read = tools.call("read_pdf", {"path": "out.pdf"})
        self.assertTrue(read["ok"])
        self.assertIn("Hello PDF", read["output"])
        self.assertIn("Second line", read["output"])

    def test_write_pptx(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_pptx", {"path": "out.pptx",
                                        "slides": ["Hello PPTX", "第二页"]})
        self.assertTrue(out["ok"])
        read = tools.call("read_pptx", {"path": "out.pptx"})
        self.assertTrue(read["ok"])
        self.assertIn("Hello PPTX", read["output"])
        self.assertIn("第二页", read["output"])

    def test_write_xlsx(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_xlsx", {"path": "out.xlsx",
                                        "rows": [["Name", "Age"], ["Alice", 20]]})
        self.assertTrue(out["ok"])
        read = tools.call("read_xlsx", {"path": "out.xlsx"})
        self.assertTrue(read["ok"])
        self.assertIn("Name", read["output"])
        self.assertIn("Alice", read["output"])
        self.assertIn("20", read["output"])

    def test_write_docx(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write")
        out = tools.call("write_docx", {"path": "out.docx",
                                        "paragraphs": ["Hello DOCX", "第二段"]})
        self.assertTrue(out["ok"])
        read = tools.call("read_docx", {"path": "out.docx"})
        self.assertTrue(read["ok"])
        self.assertIn("Hello DOCX", read["output"])
        self.assertIn("第二段", read["output"])

    def test_revert_file(self):
        root = Path(tempfile.mkdtemp())
        backup = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "workspace-write", backup_dir=backup)
        (root / "x.txt").write_text("old", encoding="utf-8")
        tools.call("write_file", {"path": "x.txt", "content": "new"})
        tools.call("edit_file", {"path": "x.txt", "old_text": "new", "new_text": "newer"})
        out = tools.call("revert_file", {"path": "x.txt"})
        self.assertTrue(out["ok"])
        self.assertEqual((root / "x.txt").read_text(encoding="utf-8"), "new")
        self.assertTrue(tools.call("revert_file", {"path": "x.txt"})["ok"])
        self.assertEqual((root / "x.txt").read_text(encoding="utf-8"), "old")

    def test_pdf_reader(self):
        root = Path(tempfile.mkdtemp())
        pdf = root / "a.pdf"
        body = (b"%PDF-1.4\n1 0 obj << /Length 44 >>\nstream\n"
                b"BT /F1 12 Tf 72 720 Td (Hello PDF) Tj ET\n"
                b"endstream\nendobj\n%%EOF\n")
        pdf.write_bytes(body)
        tools = WorkspaceTools(root, "read-only")
        out = tools.call("read_pdf", {"path": "a.pdf"})
        self.assertTrue(out["ok"])
        self.assertIn("Hello PDF", out["output"])

    def test_browser_interaction(self):
        root = Path(tempfile.mkdtemp())
        (root / "upload.txt").write_text("up", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        html = ("data:text/html,<html><body><button id='b' "
                "onclick=\"document.getElementById('out').textContent='clicked'\">Go</button>"
                "<select id='s'><option>a</option><option>b</option></select>"
                "<input type='file' id='up'>"
                "<div id='out'>init</div></body></html>")
        try:
            nav = tools.call("browser_navigate", {"url": html})
            self.assertTrue(nav["ok"])
            html = tools.call("browser_html", {"selector": "body"})
            self.assertTrue(html["ok"])
            self.assertIn("id=\"b\"", html["output"])
            up = tools.call("browser_upload", {"selector": "#up", "path": "upload.txt"})
            self.assertTrue(up["ok"])
            wait1 = tools.call("browser_wait", {"selector": "#b", "timeout": 5})
            self.assertTrue(wait1["ok"])
            wait2 = tools.call("browser_wait", {"text": "init", "timeout": 5})
            self.assertTrue(wait2["ok"])
            sel = tools.call("browser_select", {"selector": "#s", "value": "b"})
            self.assertTrue(sel["ok"])
            click = tools.call("browser_click", {"selector": "#b"})
            self.assertTrue(click["ok"])
            read = tools.call("browser_read", {})
            self.assertTrue(read["ok"])
            self.assertIn("clicked", read["output"])
            shot = tools.call("browser_screenshot", {})
            self.assertTrue(shot["ok"])
            press = tools.call("browser_press", {"key": "TAB"})
            self.assertTrue(press["ok"])
            scroll = tools.call("browser_scroll", {"dy": 100})
            self.assertTrue(scroll["ok"])
            self.assertTrue(str(shot.get("image") or "").startswith("data:image/png;base64,"))
        finally:
            tools.browser.close()

    def test_mcp_sampling(self):
        import sys
        from dgtf_super_agent.src.mcp_client import MCPClient
        root = Path(tempfile.mkdtemp())
        srv = root / "srv.py"
        srv.write_text("""import sys, json
for line in sys.stdin:
    try: msg = json.loads(line)
    except Exception: continue
    mid = msg.get("id"); method = msg.get("method")
    if method == "initialize":
        out = {"protocolVersion": "2024-11-05", "capabilities": {"sampling": {}}, "serverInfo": {"name": "t", "version": "1"}}
    elif method == "tools/list":
        out = {"tools": [{"name": "ask", "description": "", "inputSchema": {"type": "object"}}]}
    elif method == "tools/call":
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": 77, "method": "sampling/createMessage",
            "params": {"messages": [{"role": "user", "content": {"type": "text", "text": "hello"}}], "maxTokens": 10}}) + chr(10))
        sys.stdout.flush()
        resp = json.loads(sys.stdin.readline())
        out = {"content": [{"type": "text", "text": resp["result"]["content"]["text"]}]}
    else:
        out = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": out}) + chr(10))
    sys.stdout.flush()
""", encoding="utf-8")
        c = MCPClient("t", [sys.executable, str(srv)], cwd=str(root),
                      sampling_fn=lambda prompt: "sampled:" + str(prompt))
        try:
            c.start()
            got = c.call_tool("ask", {})
            self.assertTrue(got["ok"])
            self.assertIn("sampled:", got["output"])
        finally:
            c.close()

    def test_mcp_elicitation(self):
        import sys
        from dgtf_super_agent.src.mcp_client import MCPClient
        root = Path(tempfile.mkdtemp())
        srv = root / "srv.py"
        srv.write_text("""import sys, json
for line in sys.stdin:
    try: msg = json.loads(line)
    except Exception: continue
    mid = msg.get("id"); method = msg.get("method")
    if method == "initialize":
        out = {"protocolVersion": "2024-11-05", "capabilities": {"elicitation": {}}, "serverInfo": {"name": "t", "version": "1"}}
    elif method == "tools/list":
        out = {"tools": [{"name": "ask", "description": "", "inputSchema": {"type": "object"}}]}
    elif method == "tools/call":
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": 88, "method": "elicitation/create",
            "params": {"message": "name?", "requestedSchema": {"type": "object"}}}) + chr(10))
        sys.stdout.flush()
        resp = json.loads(sys.stdin.readline())
        out = {"content": [{"type": "text", "text": json.dumps(resp.get("result"), ensure_ascii=False)}]}
    else:
        out = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": out}) + chr(10))
    sys.stdout.flush()
""", encoding="utf-8")
        c = MCPClient("t", [sys.executable, str(srv)], cwd=str(root),
                      elicit_fn=lambda p: {"action": "accept", "content": {"name": "alice"}})
        try:
            c.start()
            got = c.call_tool("ask", {})
            self.assertTrue(got["ok"])
            self.assertIn("alice", got["output"])
        finally:
            c.close()

    def test_read_only_specs_pruned(self):
        root = Path(tempfile.mkdtemp())
        ro = WorkspaceTools(root, "read-only")
        rw = WorkspaceTools(root, "workspace-write")
        ro_names = {s["function"]["name"] for s in ro.specs()}
        rw_names = {s["function"]["name"] for s in rw.specs()}
        self.assertIn("read_file", ro_names)
        self.assertNotIn("write_file", ro_names)
        self.assertNotIn("run_shell", ro_names)
        self.assertNotIn("browser_pdf", ro_names)
        self.assertIn("write_file", rw_names)
        self.assertLess(len(ro_names), len(rw_names))

    def test_edit_duplicate_noop(self):
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("hello-eval", encoding="utf-8")
        tools = WorkspaceTools(root, "workspace-write")
        first = tools.call("edit_file", {"path": "a.txt", "old_text": "hello-eval",
                                         "new_text": "hello-eval-v2"})
        self.assertTrue(first["ok"])
        second = tools.call("edit_file", {"path": "a.txt", "old_text": "hello-eval",
                                          "new_text": "hello-eval-v2"})
        self.assertTrue(second["ok"])
        self.assertTrue(second.get("no_change"))
        self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "hello-eval-v2")

    def test_mcp_client(self):
        import sys as _sys
        from dgtf_super_agent.src.mcp_client import MCPClient
        srv = Path(__file__).parent / "mock_mcp_server.py"
        c = MCPClient("mock", [_sys.executable, str(srv)])
        try:
            tools = c.start()
            names = [t.get("name") for t in tools]
            self.assertIn("echo", names)
            out = c.call_tool("echo", {"text": "hello"})
            self.assertTrue(out["ok"])
            self.assertIn("ECHO:hello", out["output"])
            self.assertTrue(c.list_resources())
            self.assertIn("RESOURCE:", c.read_resource("mock://hello")["output"])
            self.assertTrue(c.list_prompts())
            self.assertIn("PROMPT:", c.get_prompt("review")["output"])
        finally:
            c.close()

    def test_mcp_external_tools(self):
        import sys as _sys
        from dgtf_super_agent.src.mcp_client import build_external_tools
        srv = Path(__file__).parent / "mock_mcp_server.py"
        ext, clients = build_external_tools(
            {"mock": {"command": [_sys.executable, str(srv)]}})
        try:
            self.assertIn("mcp__mock__echo", ext)
            self.assertIn("mcp__mock__resources_list", ext)
            self.assertIn("mcp__mock__prompts_list", ext)
            tools = WorkspaceTools(Path(tempfile.mkdtemp()), "read-only",
                                   external_tools=ext)
            names = [x["function"]["name"] for x in tools.specs()]
            self.assertIn("mcp__mock__echo", names)
            out = tools.call("mcp__mock__echo", {"text": "x"})
            self.assertTrue(out["ok"])
            self.assertIn("ECHO:x", out["output"])
            res = tools.call("mcp__mock__resources_list", {})
            self.assertTrue(res["ok"])
            self.assertIn("mock://hello", res["output"])
            denied = WorkspaceTools(Path(tempfile.mkdtemp()), "approval",
                                    external_tools=ext,
                                    approval_fn=lambda t, a: False)
            self.assertFalse(denied.call("mcp__mock__echo", {"text": "x"})["ok"])
        finally:
            for c in clients:
                c.close()

    def test_browser_surface(self):
        root = Path(tempfile.mkdtemp())
        tools = WorkspaceTools(root, "read-only")
        names = [x["function"]["name"] for x in tools.specs()]
        self.assertIn("browser_read", names)
        self.assertIn("web_search", names)
        out = tools.call("browser_read", {"url": "ftp://example.com"})
        self.assertFalse(out["ok"])

    def test_dry_stream(self):
        root = Path(tempfile.mkdtemp())
        (root / "README.md").write_text("# demo", encoding="utf-8")
        tools = WorkspaceTools(root, "read-only")
        events = []
        run_dry("检查", tools, events.append)
        types = [e.get("type") for e in events]
        self.assertIn("start", types)
        self.assertIn("tool_call", types)
        self.assertIn("final", types)
        self.assertIn("done", types)
        self.assertTrue([e for e in events if e.get("type") == "done"][-1]["ok"])


if __name__ == "__main__":
    unittest.main()
