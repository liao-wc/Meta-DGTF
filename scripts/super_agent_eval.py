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

from meta_dgtf_agent.autonomous import WorkspaceTools  # noqa: E402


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

    def image():
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl9sAAAAASUVORK5CYII=")
        (root / "i.png").write_bytes(png)
        out = tools.call("read_image", {"path": "i.png"})
        return out["ok"] and out["width"] == 1
    check("image", image)

    def mcp():
        from meta_dgtf_agent.mcp_client import build_external_tools, load_mcp_servers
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
