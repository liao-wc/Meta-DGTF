# -*- coding: utf-8 -*-
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _load_script():
    p = ROOT / "scripts" / "compact_hot_memory.py"
    spec = importlib.util.spec_from_file_location("compact_hot_memory", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_compact_hot_memory_apply(tmp_path, monkeypatch):
    import types
    mod = _load_script()
    mem = tmp_path / "memory.jsonl"
    arch = tmp_path / "memory.archive.jsonl"
    man = tmp_path / "manifest.json"
    rows = []
    for i in range(6):
        rows.append({"id": "s%d" % i, "plane": "semantic", "key": "k1",
                     "valid_from": i, "value": "v%d" % i})
    for i in range(30):
        rows.append({"id": "e%d" % i, "plane": "episodic",
                     "valid_from": i, "value": "x" * 10})
    mem.write_text("\n".join(json.dumps(r) for r in rows) + "\n",
                   encoding="utf-8")
    monkeypatch.setattr(mod, "MEM", mem)
    monkeypatch.setattr(mod, "ARCH", arch)
    monkeypatch.setattr(mod, "MAN", man)
    monkeypatch.setattr(sys, "argv", ["compact_hot_memory.py", "--apply",
                                      "--keep-last", "10"])
    assert mod.main() == 0
    kept = [json.loads(x) for x in mem.read_text(encoding="utf-8").splitlines() if x]
    sem = [r for r in kept if r.get("plane") == "semantic"]
    epi = [r for r in kept if r.get("plane") == "episodic"]
    assert len(sem) == 1 and sem[0]["id"] == "s5"
    assert len(epi) == 10 and epi[-1]["id"] == "e29"
    archived = [json.loads(x) for x in arch.read_text(encoding="utf-8").splitlines() if x]
    assert len(archived) == 25
    assert man.is_file()
