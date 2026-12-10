# -*- coding: utf-8 -*-
"""事实题语料批跑器（生产质量门数据积累）。

目的：生产质量门 replay_guard / process_gate_guard 的阈值（answered>=80、
official>=110、standard_all>=75%、audit_unrepaired==0）依赖 outputs/*.packed.json
里真实事实题跑次的数量与质量。本工具把「已有事实题 → 用当前生产引擎重跑」
做成可恢复的批处理，产物落 outputs/，供两个质量门离线复算。

用法：
  python scripts/fact_corpus_batch.py --list --limit 20          # 只列出候选
  python scripts/fact_corpus_batch.py --limit 5                  # 跑 5 条
  python scripts/fact_corpus_batch.py --limit 50 --sleep 2       # 批量（可中断续跑）
  python scripts/fact_corpus_batch.py --questions my.txt --limit 5
选项：
  --route all --rounds 2 --web on（默认） 传给引擎 CLI
  --state runs/fact_corpus/state.json（默认，记录已跑问题与结果，支持续跑）
退出码：0 全部成功；1 有失败项。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
STATE_DEFAULT = ROOT / "runs" / "fact_corpus" / "state.json"


def highest_engine() -> Path:
    best = None
    for p in glob.glob(str(ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V*.py")):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)\.py$", p)
        if not m:
            continue
        key = tuple(int(x) for x in m.groups())
        if best is None or key > best[0]:
            best = (key, Path(p))
    if best is None:
        raise SystemExit("未找到生产引擎 Meta-DGTF-V*.py")
    return best[1]


def _load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"schema": "dgtf.fact_corpus.state.v1", "attempts": {}}


def _save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, path)


def _candidates(limit: int) -> list:
    """从已有 pack 提取事实题（按时间新→旧），去重，过滤空题。"""
    seen, out = set(), []
    files = sorted(glob.glob(str(OUTPUTS / "*.packed.json")),
                   key=os.path.getmtime, reverse=True)
    for f in files:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8",
                                             errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        dt = d.get("decision_trace") or {}
        q = str(dt.get("question") or d.get("question") or "").strip()
        if not q or q in seen:
            continue
        if str(dt.get("question_type") or "") != "fact":
            continue
        seen.add(q)
        out.append(q)
        if limit and len(out) >= limit:
            break
    return out


def _pack_after(t0: float) -> tuple:
    best = None
    for f in glob.glob(str(OUTPUTS / "*.packed.json")):
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if m < t0:
            continue
        if best is None or m > best[0]:
            best = (m, f)
    if best:
        return best[1]
    # 引擎可能把产物先写 outputs/_staging/<run>/，批跑结束后需要提升到
    # outputs/ 根目录，否则质量门离线复算看不到新跑次。
    staged = []
    for f in glob.glob(str(OUTPUTS / "_staging" / "*" / "*.packed.json")):
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if m >= t0:
            staged.append((m, f))
    if staged:
        m, f = max(staged)
        dst = OUTPUTS / Path(f).name
        try:
            shutil.copy2(f, dst)
            return str(dst)
        except Exception:
            return f
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="")
    ap.add_argument("--config", default=str(ROOT / "dgtf_config.yaml"))
    ap.add_argument("--route", default="all")
    # ★ 四层质量门（process_gate standard_all）要求 both/all 真的跑：
    #   early_solve 的逐层 gate 与 enforce 调度会提前停层，导致 fact 题只跑 0/1。
    #   批量生产质量包时用 --early-solve off --layer-scheduler off（shadow）。
    ap.add_argument("--early-solve", default="on", choices=["on", "off"])
    ap.add_argument("--layer-scheduler", default="on",
                    choices=["on", "off", "shadow"])
    ap.add_argument("--rounds", default="1")
    ap.add_argument("--web", default="on")
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--questions", default="")
    ap.add_argument("--state", default=str(STATE_DEFAULT))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--retry-failed", action="store_true")
    args = ap.parse_args()

    if args.questions:
        qs = [ln.strip() for ln in Path(args.questions).read_text(
            encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    else:
        qs = _candidates(args.limit if not args.list else 0)
    if args.list:
        print(json.dumps({"count": len(qs), "questions": qs[:50]},
                         ensure_ascii=False, indent=1))
        return 0
    if not qs:
        print(json.dumps({"ok": True, "ran": 0, "note": "无候选事实题"},
                         ensure_ascii=False))
        return 0

    engine = Path(args.engine) if args.engine else highest_engine()
    state_path = Path(args.state)
    state = _load_state(state_path)
    attempts = state.setdefault("attempts", {})

    ran, failed = [], []
    todo = qs[: max(1, args.limit)] if args.limit else qs
    for q in todo:
        prev = attempts.get(q) or {}
        if prev.get("ok") and not args.retry_failed:
            continue
        t0 = time.time()
        cmd = [sys.executable, "-u", str(engine), q,
               "--config", args.config, "--route", str(args.route),
               "--rounds", str(args.rounds), "--web", str(args.web)]
        rec = {"question": q, "cmd": cmd, "started": t0,
               "engine": engine.name}
        try:
            # ★ 必须显式 DEVNULL：引擎跑完会走 _ask_continue() 的 input()，
            #   非交互调用若继承了不关闭的 stdin 会永久阻塞（实测后台任务卡死）。
            # ★ 用 Popen + communicate(timeout) + taskkill /T：subprocess.run 超时只杀
            #   直接子进程，若孙进程持有管道会二次阻塞（实测 900s 超时后仍挂着）。
            _env = dict(os.environ)
            if str(args.early_solve) == "off":
                _env["DGTF_EARLY_SOLVE"] = "off"
            if str(args.layer_scheduler) in ("off", "shadow"):
                _env["DGTF_LAYER_SCHEDULER"] = "off"
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8",
                                    errors="replace", env=_env,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                out, _ = proc.communicate(timeout=float(args.timeout))
                rec.update({"exit": proc.returncode,
                            "tail": (out or "")[-600:]})
                rec["ok"] = (proc.returncode == 0)
            except subprocess.TimeoutExpired:
                try:
                    subprocess.run(["taskkill", "/F", "/T", "/PID",
                                    str(proc.pid)], capture_output=True,
                                   timeout=30)
                except Exception:  # noqa: BLE001
                    try:
                        proc.kill()
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    proc.communicate(timeout=10)
                except Exception:  # noqa: BLE001
                    pass
                rec.update({"ok": False, "exit": "timeout",
                            "error": "timeout %ss（已杀进程树）" % args.timeout})
        except Exception as exc:  # noqa: BLE001
            rec.update({"ok": False, "exit": "error",
                        "error": "%s: %s" % (type(exc).__name__, exc)})
        except Exception as exc:  # noqa: BLE001
            rec.update({"ok": False, "exit": "error",
                        "error": "%s: %s" % (type(exc).__name__, exc)})
        rec["elapsed_s"] = round(time.time() - t0, 1)
        rec["pack_after"] = _pack_after(t0)
        attempts[q] = rec
        _save_state(state_path, state)
        (ran if rec.get("ok") else failed).append(rec)
        print(json.dumps({k: rec.get(k) for k in
                          ("question", "ok", "exit", "elapsed_s",
                           "pack_after")}, ensure_ascii=False), flush=True)
        if args.sleep:
            time.sleep(float(args.sleep))

    summary = {"ok": not failed, "engine": engine.name,
               "ran": len(ran), "failed": len(failed),
               "state": str(state_path),
               "attempts_total": len(attempts)}
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
