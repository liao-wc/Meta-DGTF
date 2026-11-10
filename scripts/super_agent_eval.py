# -*- coding: utf-8 -*-
"""Deterministic Super Agent capability eval; prints JSON."""
import base64
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_app"))

from dgtf_super_agent.src.autonomous import WorkspaceTools  # noqa: E402


def run():
    checks = []

    def check(name, fn):
        try:
            detail = fn()
            checks.append({"name": name, "ok": True, "detail": str(detail)[:500]})
        except Exception as exc:
            checks.append({"name": name, "ok": False,
                           "error": "%s: %s" % (type(exc).__name__, exc)})

    root = Path(tempfile.mkdtemp())
    tools = WorkspaceTools(root, "workspace-write")
    check("write_file", lambda: tools.call("write_file", {"path": "a.txt", "content": "hello"})["ok"])
    check("read_file", lambda: "hello" in tools.call("read_file", {"path": "a.txt"})["output"])
    check("edit_file", lambda: tools.call("edit_file", {"path": "a.txt", "old_text": "hello", "new_text": "world"})["ok"])
    check("copy_file", lambda: tools.call("copy_file", {"src": "a.txt", "dst": "b.txt"})["ok"])
    check("make_dir", lambda: tools.call("make_dir", {"path": "d"})["ok"])
    check("move_file", lambda: tools.call("move_file", {"src": "b.txt", "dst": "d/b.txt"})["ok"])
    check("list_files", lambda: "a.txt" in tools.call("list_files", {"path": "."})["output"])

    def archive():
        z = root / "x.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("z.txt", "z")
        return tools.call("list_archive", {"path": "x.zip"})["ok"] and             tools.call("extract_archive", {"path": "x.zip", "dest": "uz"})["ok"]
    check("archive", archive)

    def structured_write():
        j = tools.call("write_json", {"path": "e.json", "data": {"x": 1}})
        c = tools.call("write_csv", {"path": "e.csv", "headers": ["id"], "rows": [[1]]})
        z = tools.call("create_archive", {"archive": "e.zip", "paths": ["e.json", "e.csv"]})
        return (j["ok"] and c["ok"] and z["ok"]
                and (root / "e.zip").is_file())
    check("structured_write", structured_write)

    def sqlite():
        import sqlite3
        db = root / "e.db"
        con = sqlite3.connect(str(db))
        con.execute("create table t (id integer, name text)")
        con.execute("insert into t values (1, 'a')")
        con.commit()
        con.close()
        out = tools.call("sqlite_query", {"path": "e.db", "sql": "select * from t"})
        return out["ok"] and out["count"] == 1
    check("sqlite", sqlite)

    def audio():
        import wave
        wav = root / "e.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 800)
        out = tools.call("read_audio", {"path": "e.wav"})
        return out["ok"] and out["output"]["sample_rate"] == 8000
    check("audio", audio)

    def video():
        def box(typ, payload):
            return (8 + len(payload)).to_bytes(4, "big") + typ + payload
        ftyp = box(b"ftyp", b"isom" + b"\x00\x00\x00\x00" + b"isom")
        mvhd = box(b"mvhd", b"\x00\x00\x00\x00" + b"\x00" * 8
                   + (1000).to_bytes(4, "big") + (5000).to_bytes(4, "big")
                   + b"\x00" * 80)
        (root / "e.mp4").write_bytes(ftyp + box(b"moov", mvhd))
        out = tools.call("read_video", {"path": "e.mp4"})
        return out["ok"] and abs(out["duration_s"] - 5.0) < 0.01
    check("video", video)

    def download():
        import http.server, threading
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = (b"<a id='d' href='/f' download>dl</a>" if self.path == "/"
                        else b"eval-download")
                self.send_response(200)
                if self.path == "/f":
                    self.send_header("Content-Disposition", "attachment; filename=e.txt")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *a):
                return
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            tools.call("browser_navigate", {"url": "http://127.0.0.1:%d/" % srv.server_port})
            got = tools.call("browser_download", {"selector": "#d", "timeout": 15})
            return got["ok"] and Path(got["path"]).read_text(encoding="utf-8") == "eval-download"
        finally:
            tools.call("browser_close", {})
            srv.shutdown()
    check("browser_download", download)

    def browser_pdf():
        nav = tools.call("browser_navigate", {"url": "data:text/html,<html><body>pdf</body></html>"})
        got = tools.call("browser_pdf", {"path": "eval.pdf"})
        tools.call("browser_close", {})
        return nav["ok"] and got["ok"] and (root / "eval.pdf").read_bytes().startswith(b"%PDF")
    check("browser_pdf", browser_pdf)

    def browser():
        nav = tools.call("browser_navigate", {"url": "data:text/html,<html><body><div id='x'>hi</div></body></html>"})
        got = tools.call("browser_html", {"selector": "#x"})
        tools.call("browser_close", {})
        return nav["ok"] and got["ok"] and "hi" in got["output"]
    check("browser_html", browser)

    def yaml():
        out = tools.call("write_yaml", {"path": "e.yaml", "data": {"k": "v"}})
        back = tools.call("read_yaml", {"path": "e.yaml"})
        return out["ok"] and back["ok"] and back["output"].get("k") == "v"
    check("yaml", yaml)

    def git():
        import subprocess
        subprocess.run(["git", "init"], cwd=str(root), capture_output=True, text=True)
        (root / "g.txt").write_text("g", encoding="utf-8")
        out = tools.call("git_status", {})
        return out["ok"] and "g.txt" in out["output"]
    check("git_status", git)

    def diff():
        (root / "d1.txt").write_text("one\ntwo\n", encoding="utf-8")
        (root / "d2.txt").write_text("one\nthree\n", encoding="utf-8")
        out = tools.call("diff_files", {"path_a": "d1.txt", "path_b": "d2.txt"})
        return out["ok"] and "-two" in out["output"] and "+three" in out["output"]
    check("diff", diff)

    def http():
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"ok": true}')
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            out = tools.call("http_request", {"url": "http://127.0.0.1:%d/x" % srv.server_port})
            return out["ok"] and "ok" in out["output"]
        finally:
            srv.shutdown()
            srv.server_close()
    check("http", http)

    def screenshot():
        out = tools.call("screenshot", {"path": "e_screen.png"})
        return out["ok"] and (root / "e_screen.png").is_file()
    check("screenshot", screenshot)

    def image():
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl9sAAAAASUVORK5CYII=")
        (root / "i.png").write_bytes(png)
        out = tools.call("read_image", {"path": "i.png"})
        return out["ok"] and out["width"] == 1
    check("image", image)

    def mcp():
        from dgtf_super_agent.src.mcp_client import build_external_tools, load_mcp_servers
        servers = load_mcp_servers(ROOT / "configs" / "mcp_filesystem.json")
        ext, clients = build_external_tools(servers)
        try:
            names = sorted(ext)
            out = ext["mcp__fs__list_files"]["call"]({"limit": 2})
            return bool(names) and out.get("ok")
        finally:
            for c in clients:
                c.close()
    check("mcp_filesystem", mcp)

    def app_bridge():
        import agent_console
        cfg = agent_console.load_config()
        return "backend" in cfg and "permission" in cfg
    check("app_bridge", app_bridge)

    return {"schema": "meta_dgtf_agent.eval.v1", "checks": checks,
            "passed": sum(1 for c in checks if c["ok"]), "total": len(checks),
            "ok": all(c["ok"] for c in checks)}


if __name__ == "__main__":
    res = run()
    print(json.dumps(res, ensure_ascii=False))
    raise SystemExit(0 if res["ok"] else 1)