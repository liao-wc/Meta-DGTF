# -*- coding: utf-8 -*-
"""Port dgtf_engine/dgtf_v2 kernel into Super Agent (complete core).

- Copies all non-test Python modules (root + formal/).
- Copies the current production engine snapshot (Meta-DGTF-V2.4.1.py) and its
  data file; older engine snapshots are historical versions, not kernel.
- Rewrites absolute dgtf_v2 imports to the ported package path.
- Writes PORT_MANIFEST.json + port_info.py so a gate can verify completeness.

Usage:
    python scripts/port_dgtf_v2_kernel.py [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "dgtf_engine" / "dgtf_v2"
TARGET = ROOT / "dgtf_super_agent" / "src" / "dgtf_v2_port"
PORT_PKG = "dgtf_engine.sa.v2_port"
ENGINE_NAME = "Meta-DGTF-V2.4.1.py"
DATA_FILES = ("README.md", "NAMING.md", "history_manifest.json",
              "quality_predictor_model.json")
ENGINE_DATA = ("engine/dual_judge_prior.json",)

_ABS_FROM = re.compile(r"(?m)^(\s*)from dgtf_v2((?:\.[A-Za-z_][\w.]*)?) import")
_ABS_IMPORT = re.compile(r"(?m)^(\s*)import dgtf_v2((?:\.[A-Za-z_][\w.]*)?)")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _rewrite(text: str, rel: str) -> str:
    out = _ABS_FROM.sub(lambda m: m.group(1) + "from " + PORT_PKG
                        + m.group(2) + " import", text)
    out = _ABS_IMPORT.sub(lambda m: m.group(1) + "import " + PORT_PKG
                          + m.group(2), out)
    # engine file: root/core path and prior path
    out = out.replace("_V2_PROJECT_ROOT = Path(__file__).resolve().parents[3]",
                      "_V2_PROJECT_ROOT = Path(__file__).resolve().parents[4]")
    out = out.replace('_V2_CORE_ROOT = _V2_PROJECT_ROOT / "dgtf_engine"',
                      "_V2_CORE_ROOT = _V2_PROJECT_ROOT")
    out = out.replace('"dgtf_engine/dgtf_v2/engine/dual_judge_prior.json"',
                      '"dgtf_engine/sa/v2_port/engine/dual_judge_prior.json"')
    # provenance.py: look for the ported engine directory, not the original
    out = out.replace('ROOT / "dgtf_engine" / "dgtf_v2" / "engine"',
                      'Path(__file__).resolve().parent / "engine"')
    return out


def _copy_py(src: Path, dst: Path) -> dict:
    raw = src.read_bytes()
    text = raw.decode("utf-8")
    new = _rewrite(text, src.name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    # 保留源文件 CRLF，避免 Windows write_text 把 \r\n 再转成 \r\r\n
    dst.write_bytes(new.encode("utf-8"))
    return {"name": src.stem if src.parent == SOURCE else
            str(src.relative_to(SOURCE)).replace("\\", "/"),
            "source_sha256": _sha(raw),
            "target_sha256": _sha(new.encode("utf-8"))}


def _copy_data(src: Path, dst: Path) -> dict:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    raw = dst.read_bytes()
    return {"name": str(src.relative_to(SOURCE)).replace("\\", "/"),
            "sha256": _sha(raw), "bytes": len(raw)}


def collect() -> tuple[list[Path], list[Path], list[Path], list[str]]:
    py, data, engine, excluded = [], [], [], []
    for p in sorted(SOURCE.glob("*.py")):
        if p.name.startswith("tests") or p.name == "tests.py":
            excluded.append("tests/" + p.name)
            continue
        py.append(p)
    formal = SOURCE / "formal"
    if formal.is_dir():
        for p in sorted(formal.glob("*.py")):
            py.append(p)
    for rel in DATA_FILES:
        p = SOURCE / rel
        if p.is_file():
            data.append(p)
    eng = SOURCE / "engine" / ENGINE_NAME
    if eng.is_file():
        engine.append(eng)
    for rel in ENGINE_DATA:
        p = SOURCE / rel
        if p.is_file():
            data.append(p)
    for p in sorted((SOURCE / "engine").glob("Meta-DGTF-V*.py")):
        if p.name != ENGINE_NAME:
            excluded.append("engine/" + p.name + "（历史版本快照）")
    return py, data, engine, excluded


def build(check: bool = False) -> dict:
    py, data, engine, excluded = collect()
    modules = []
    data_rows = []
    for p in py:
        rel = p.relative_to(SOURCE).with_suffix(".py")
        dst = TARGET / rel
        modules.append(str(rel).replace("\\", "/"))
        if not check:
            _copy_py(p, dst)
    for p in data:
        rel = p.relative_to(SOURCE)
        dst = TARGET / rel
        data_rows.append(str(rel).replace("\\", "/"))
        if not check:
            _copy_data(p, dst)
    eng_row = ""
    for p in engine:
        rel = p.relative_to(SOURCE)
        dst = TARGET / rel
        eng_row = str(rel).replace("\\", "/")
        if not check:
            _copy_py(p, dst)
    if check:
        missing = [m for m in modules if not (TARGET / m).is_file()]
        if missing:
            return {"ok": False, "missing": missing[:20],
                    "missing_n": len(missing)}
        return {"ok": True, "modules": len(modules),
                "data": len(data_rows), "engine": eng_row,
                "excluded": len(excluded)}
    manifest = {
        "schema": "meta_dgtf.super_agent.kernel_port.v1",
        "source": "dgtf_engine/dgtf_v2",
        "target": "dgtf_engine/sa/v2_port",
        "ported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "module_count": len(modules),
        "data_count": len(data_rows),
        "engine": eng_row,
        "modules": sorted(modules),
        "data": sorted(data_rows),
        "excluded": excluded,
    }
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / "PORT_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    info = [
        "# -*- coding: utf-8 -*-",
        '"""Generated by scripts/port_dgtf_v2_kernel.py — do not hand-edit."""',
        "from __future__ import annotations",
        "",
        'SCHEMA = "meta_dgtf.super_agent.kernel_port.v1"',
        'SOURCE = "dgtf_engine/dgtf_v2"',
        'PORTED_AT = %r' % manifest["ported_at"],
        "MODULE_COUNT = %d" % len(modules),
        "DATA_COUNT = %d" % len(data_rows),
        'ENGINE_FILE = %r' % eng_row,
        "MODULES = (",
    ] + ["    %r," % m for m in sorted(modules)] + [
        ")",
        "EXCLUDED = (",
    ] + ["    %r," % x for x in excluded] + [
        ")",
        "",
        "def status():",
        "    return {\"schema\": SCHEMA, \"source\": SOURCE,",
        "            \"ported_at\": PORTED_AT,",
        "            \"module_count\": MODULE_COUNT,",
        "            \"data_count\": DATA_COUNT,",
        "            \"engine\": ENGINE_FILE}",
    ]
    (TARGET / "port_info.py").write_text("\n".join(info) + "\n",
                                        encoding="utf-8")
    return {"ok": True, "modules": len(modules), "data": len(data_rows),
            "engine": eng_row, "excluded": len(excluded)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Port dgtf_v2 kernel into Super Agent")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        r = build(check=a.check)
    except Exception as exc:  # noqa: BLE001
        print("PORT FAILED: %s: %s" % (type(exc).__name__, exc))
        return 1
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())