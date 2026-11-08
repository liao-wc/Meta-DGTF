# -*- coding: utf-8 -*-
"""发布前暂存：staging → 审计 → 发布/阻止。"""
from __future__ import annotations
import json, shutil
from pathlib import Path


def stage_artifacts(md: str | Path, packed: str | Path,
                    stage_root: str | Path = "outputs/_staging") -> dict:
    md = Path(md); pk = Path(packed)
    stage = Path(stage_root) / md.stem
    stage.mkdir(parents=True, exist_ok=True)
    smd = stage / md.name; spk = stage / pk.name
    if md.is_file(): shutil.copy2(md, smd)
    if pk.is_file(): shutil.copy2(pk, spk)
    return {"schema": "dgtf.publication_stage.v1", "stage_dir": str(stage),
            "md": str(smd), "packed": str(spk),
            "staged": smd.is_file() and spk.is_file()}


def publish_stage_dir(stage_dir, final_dir, md: str | Path) -> dict:
    """staging 目录整体发布：先审计，通过才移动到正式目录。"""
    import json
    from dgtf_v2.audit_stages import audit_post_output
    sd = Path(stage_dir); fd = Path(final_dir); md = Path(md)
    pk = md.with_name(md.stem + ".packed.json")
    audit = audit_post_output(md, pk)
    if audit.get("status") == "fail":
        try:
            (sd / "BLOCKED.json").write_text(json.dumps({"audit": audit}, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return {"schema": "dgtf.publication_result.v1", "published": False,
                "audit": audit, "staged_md": str(md), "final_dir": str(fd)}
    try:
        (md.with_name(md.stem + ".audit.json")).write_text(
            json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    fd.mkdir(parents=True, exist_ok=True)
    _errors = []
    for p in list(sd.iterdir()):
        if not p.is_file():
            continue
        _dst = fd / p.name
        try:
            if _dst.exists():
                # 不覆盖已有正式产物：给同内容加 .dup 后缀保留两者。
                _dst = fd / (p.stem + ".dup" + p.suffix)
            shutil.move(str(p), str(_dst))
        except Exception as exc:  # noqa: BLE001
            try:
                shutil.copy2(str(p), str(_dst))
                p.unlink()
            except Exception as exc2:  # noqa: BLE001
                _errors.append("%s: %s / %s" % (p.name, exc, exc2))
    if _errors:
        try:
            (fd / (md.stem + ".publish_error.json")).write_text(
                json.dumps({"errors": _errors, "stage": str(sd)},
                           ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return {"schema": "dgtf.publication_result.v1", "published": False,
                "audit": audit, "errors": _errors,
                "staged_md": str(md), "final_dir": str(fd)}
    return {"schema": "dgtf.publication_result.v1", "published": True,
            "audit": audit, "final_md": str(fd / md.name),
            "final_packed": str(fd / pk.name)}


def publish(stage_info: dict, final_md: str | Path, final_packed: str | Path,
            audit=None) -> dict:
    smd = Path(stage_info.get("md") or ""); spk = Path(stage_info.get("packed") or "")
    fmd = Path(final_md); fpk = Path(final_packed)
    if audit is None:
        from dgtf_v2.audit_stages import audit_post_output
        audit = audit_post_output(smd, spk)
    ok = (audit.get("status") == "pass" and smd.is_file() and spk.is_file())
    if ok:
        shutil.move(str(smd), str(fmd))
        shutil.move(str(spk), str(fpk))
    else:
        blocked = Path(stage_info.get("stage_dir") or "") / "BLOCKED.json"
        try:
            blocked.write_text(json.dumps({"audit": audit}, ensure_ascii=False, indent=2),
                               encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    return {"schema": "dgtf.publication_result.v1", "published": ok,
            "audit": audit, "final_md": str(fmd), "final_packed": str(fpk)}
