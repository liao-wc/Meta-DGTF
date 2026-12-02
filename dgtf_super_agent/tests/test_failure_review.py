# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import chat_orchestrator as co  # noqa: E402


def test_failure_review_task(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    (tmp_path / "dgtf_memory" / "learning").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "learning" / "lessons.jsonl").write_text(
        '{"product":"p1","ok":false,"failed_stages":["quality"],"rounds":2}\n',
        encoding="utf-8")
    r = co.try_local_task("失败复盘")
    assert r and r.get("ok")
    assert r.get("failed") == 1
    assert (tmp_path / r["evidence"]).is_file()
