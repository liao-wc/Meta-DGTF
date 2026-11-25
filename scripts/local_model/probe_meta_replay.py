# -*- coding: utf-8 -*-
"""元层回放探针：回放已有上游 + **真跑**元层，验证第 4 层读数能落盘。

为什么需要它
------------
四层里元层（all）排最后，`--route 0,1,both,all` 意味着必须先把前三层跑完才能
进元层。本地 0.5B 档实测：单层就要 10–15 分钟（`--rounds 1` 也不生效，仍跑 3 圈），
完整四层 40 分钟以上仍跑不完 —— 元层这一层因此长期拿不到真跑证据。

而元层自己很轻：回放 0/1/both 之后只跑 all，实测 16–19 次 LLM 调用、`crystallize`
完整落盘。所以「回放上游 + 真跑元层」是本地档验证第 4 层的可行路径。

★ 诚实边界：上游三层是**回放**（来自指定产物），只有元层是本窗口真跑。
  证据里写 `replay_meta.honesty`，不冒充"四层全真跑"。

用法
----
    python scripts/local_model/probe_meta_replay.py
    python scripts/local_model/probe_meta_replay.py --from outputs/_e2e_local/xxx.packed.json

退出码：0 = 元层真跑通过；1 = 判红（真跑了但读数不合法）；2 = 没跑起来。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAVE = ROOT / "outputs" / "_e2e_local"
CFG = SAVE / "_layer_goals_cfg.yaml"
P, F = [], []


def ck(name, ok, info=""):
    (P if ok else F).append(name)
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(info)) if info and not ok else ""))


def newest_engine() -> Path | None:
    """引擎目录里最高版（不钉版本号）。"""
    best = None
    for p in glob.glob(str(ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V*.py")):
        try:
            ver = tuple(int(x) for x in Path(p).stem.split("-")[-1].lstrip("V").split(".")[:3])
        except Exception:  # noqa: BLE001
            continue
        if best is None or ver > best[0]:
            best = (ver, Path(p))
    return best[1] if best else None


def pick_source(explicit: str) -> Path | None:
    """选一份**原始真跑**、含 0/1/both 三个 view 且有 LLM 调用的产物。

    ★ 排除 route 含 "all" 的产物：那些是「回放上游 + 只跑元层」的二次产物，
      它们的 0/1/both view 是被注入的。拿它当源再回放一层，元层要重新展开
      候选（实测 600s 跑不完），而用原始真跑的源只要 16–19 次调用。
    """
    if explicit:
        p = Path(explicit)
        return p if p.is_absolute() else ROOT / p
    cands = []
    skipped_replay = 0
    for p in glob.glob(str(SAVE / "*.packed.json")):
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        rt = [str(x) for x in (d.get("route") or [])]
        if "all" in rt:
            skipped_replay += 1
            continue
        v = d.get("views") or {}
        if all(isinstance(v.get(k), dict) for k in ("0", "1", "both")) and d.get("llm_calls"):
            cands.append((os.path.getmtime(p), Path(p)))
    if skipped_replay:
        print("（已跳过 %d 份「回放产物」，只取原始真跑的源）" % skipped_replay)
    return max(cands)[1] if cands else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", default="")
    ap.add_argument("--layers", default="0,1,both")
    ap.add_argument("--question", default="")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--evidence", default="outputs/_e2e_local/_meta_replay_latest.json")
    a = ap.parse_args(argv)

    eng = newest_engine()
    if eng is None:
        print("找不到引擎文件")
        return 2
    src = pick_source(a.src)
    if src is None:
        print("找不到可回放的源产物（需含 0/1/both 三个 view 且有 LLM 调用）")
        return 2
    print("引擎：%s" % eng.name)
    print("源产物：%s" % src.name)

    # 1) 构造回放快照
    mk = ROOT / "scripts" / "local_model" / "make_replay_ckpt.py"
    ckpt = ROOT / "outputs" / "_run_ckpt" / ("replay_probe_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    r = subprocess.run([sys.executable, str(mk), "--from", str(src),
                        "--layers", a.layers, "--out", str(ckpt)]
                       + (["--question", a.question] if a.question else []),
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("构造快照失败：%s%s" % (r.stdout[-400:], r.stderr[-400:]))
        return 2
    d0 = json.loads(src.read_text(encoding="utf-8"))
    q = str(a.question or d0.get("question") or "").strip()
    print("题面：%s" % q[:60])

    # 2) 真跑元层
    before = set(glob.glob(str(SAVE / "*.packed.json")))
    cmd = [sys.executable, "-u", str(eng), q,
           "--config", str(CFG), "--route", "0,1,both,all",
           "--rounds", str(a.rounds), "--resume-ckpt", str(ckpt)]
    print("命令：%s" % " ".join(Path(x).name if i else x for i, x in enumerate(cmd)))
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=a.timeout)
        rc, out = proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as e:
        rc = None
        out = str(getattr(e, "output", "") or "")
    wall = round(time.time() - t0, 1)
    print("退出码=%s 墙钟=%ss" % (rc, wall))

    # 3) 断言
    after = set(glob.glob(str(SAVE / "*.packed.json"))) - before
    ck("R1 引擎正常退出", rc == 0, "rc=%s，日志尾：%s" % (rc, (out or "")[-300:]))
    ck("R2 有新产物落盘", bool(after), sorted(Path(x).name for x in after)[:3])
    rec = {"schema": "dgtf.meta_replay_probe.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "wall_sec": wall,
           "engine": eng.name, "from_pack": src.name,
           "layers_replayed": [x.strip() for x in a.layers.split(",") if x.strip()],
           "question": q, "exit": rc, "pass": 0, "fail": 0, "checks": []}
    if not after:
        rec["not_run"] = "没有新产物"
        Path(ROOT / a.evidence).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\nTOTAL PASS %d / FAIL %d" % (len(P), len(F)))
        return 2
    p_new = Path(sorted(after, key=lambda x: os.path.getmtime(x))[-1])
    d = json.loads(p_new.read_text(encoding="utf-8", errors="replace"))
    rec["pack"] = p_new.name
    rec["llm_calls"] = d.get("llm_calls")

    # 回放确实生效（否则等于又全跑了一遍，时长会骗人）
    ck("R3 回放确实生效（日志出现 resume 复用）", "复用快照" in (out or ""),
       "未见 resume 复用标记")
    _want_ver = eng.stem.split("-")[-1]          # "V2.4.2"
    _got_ver = str((d.get("provenance") or {}).get("engine_version"))
    ck("R4 产物来自本次引擎", _got_ver == _want_ver,
       "want=%s got=%s" % (_want_ver, _got_ver))
    v = (d.get("views") or {}).get("all") or {}
    ck("R5 元层 view 存在", bool(v))
    gv = str(v.get("goal_verdict") or "").strip()
    ck("R6 元层 verdict 非空且形态合法",
       bool(gv) and ("crystallize" in gv), gv[:80])
    gn = v.get("goal_now") or {}
    ck("R7 元层 goal_now 落盘（含主读数 crystallize）",
       isinstance(gn, dict) and "crystallize" in gn, list(gn)[:6] if isinstance(gn, dict) else gn)
    tr = v.get("goal_trace") or []
    ck("R8 goal_trace 条数 = 实际圈数（>0）", len(tr) > 0, len(tr))
    ck("R9 元层真跑（llm_calls>0，不是零 LLM 空壳）",
       int(d.get("llm_calls") or 0) > 0, d.get("llm_calls"))
    ac = d.get("all_closure") or {}
    ck("R10 元层闭合有 decision（非空）", bool(str(ac.get("decision") or "").strip()),
       "decision 为空")

    rec["pass"], rec["fail"] = len(P), len(F)
    rec["checks"] = P + ["FAIL:" + x for x in F]
    rec["goal_verdict"] = gv
    rec["goal_now"] = gn
    rec["honesty"] = "上游三层为回放；只有元层是本窗口真跑"
    pj = ROOT / a.evidence
    pj.parent.mkdir(parents=True, exist_ok=True)
    pj.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print("证据 -> %s" % pj.name)
    print("\nTOTAL PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    raise SystemExit(main())
