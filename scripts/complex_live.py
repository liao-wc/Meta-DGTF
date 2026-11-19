#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""live LLM 复杂重构证据：真让 Hy4 flash 产出多文件代码，三层门禁验质量。

★ 与 complex_runner.py（确定性模板）的本质区别：
  - complex_runner 用模板写文件，只证明"闭环机制能跑"；
  - 本脚本让真实 LLM（WorkBuddy CLI --model hy4flash）生成多文件代码，
    再由 parse → 落盘 → 编译 → 单测 → verifier 五层验证，证明"LLM 真能按
    复杂目标产出可验收代码"。

★ 边界（必须说清，不许外推）：
  - 样本 N=3 是小样本，不构成"SA 能重构任意代码"的普适证明；
  - 走用户自己的 WorkBuddy 额度（非欠费 DeepSeek 账户）；
  - 失败即停、不重试、硬上限 N 次调用——防额度黑洞。

存活条件：任一目标失败 → 停；CLI 认证失败 → 停；超时 → 停。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MODEL = "hy4flash"
PER_CALL_TIMEOUT = 180.0

# 三个真实的多文件任务：每个都要求"改一个已有模块 + 新增一个模块 + 写测试"。
TASKS = [
    {
        "title": "重构文本统计工具为多模块",
        "seed": {"stats.py": (
            "# -*- coding: utf-8 -*-\n"
            "def word_count(text):\n"
            "    return len(text.split())\n\n"
            "def char_count(text):\n"
            "    return len(text)\n")},
        "request": (
            "把 stats.py 里两个函数重构为两个新模块：textstats/words.py 放 word_count，"
            "textstats/chars.py 放 char_count，原 stats.py 改为从这两个模块 re-export；"
            "再写 tests/test_stats_live.py 用 unittest 测两个函数。"
            "要求：3 个文件都要给出完整内容，路径必须是相对路径（如 textstats/words.py）。"),
        "verify": "textstats/words.py textstats/chars.py tests/test_stats_live.py",
        "compile": ["stats.py", "textstats/words.py", "textstats/chars.py"],
    },
    {
        "title": "给缓存模块加过期清理并补测试",
        "seed": {"cache.py": (
            "# -*- coding: utf-8 -*-\n"
            "import time\n"
            "class Cache:\n"
            "    def __init__(self): self.data = {}\n"
            "    def set(self, k, v): self.data[k] = (v, time.time())\n"
            "    def get(self, k):\n"
            "        item = self.data.get(k)\n"
            "        return item[0] if item else None\n")},
        "request": (
            "给 cache.py 的 Cache 加 evict_expired(ttl) 方法：删除超过 ttl 秒的条目并返回删除数；"
            "新增 cache_utils.py 提供 purge_all(cache) 工具函数；"
            "再写 tests/test_cache_live.py 用 unittest 覆盖 evict_expired 和 purge_all。"
            "要求：3 个文件都要给出完整内容，路径必须是相对路径。"),
        "verify": "cache.py cache_utils.py tests/test_cache_live.py",
        "compile": ["cache.py", "cache_utils.py"],
    },
    {
        "title": "拆分配置加载器并补测试",
        "seed": {"cfgload.py": (
            "# -*- coding: utf-8 -*-\n"
            "import json\n"
            "def load(path):\n"
            "    with open(path, encoding='utf-8') as f:\n"
            "        return json.load(f)\n")},
        "request": (
            "把 cfgload.py 拆成：cfgload.py 只保留 load(path)；新增 cfgsave.py 提供 save(path, obj)；"
            "新增 validate.py 提供 validate(obj) 检查是否为 dict；"
            "再写 tests/test_cfg_live.py 用 unittest 测三个函数。"
            "要求：文件都要给出完整内容，路径必须是相对路径。"),
        "verify": "cfgload.py cfgsave.py validate.py tests/test_cfg_live.py",
        "compile": ["cfgload.py", "cfgsave.py", "validate.py"],
    },
    {
        "title": "矩阵工具拆模块并补测试",
        "seed": {"matrix.py": """# -*- coding: utf-8 -*-
def add(a, b):
    return [[a[i][j] + b[i][j] for j in range(len(a[0]))]
            for i in range(len(a))]
"""},
        "request": (
            "把 matrix.py 拆成 matrix_ops/add.py 与 matrix_ops/mul.py，"
            "原 matrix.py re-export；再写 tests/test_matrix_live.py 用 unittest 测加法和乘法。"
            "要求：3 个文件完整内容，相对路径。"),
        "verify": "matrix_ops/add.py matrix_ops/mul.py tests/test_matrix_live.py",
        "compile": ["matrix.py", "matrix_ops/add.py", "matrix_ops/mul.py"],
    },
    {
        "title": "CLI 参数解析拆分并补测试",
        "seed": {"cli.py": """# -*- coding: utf-8 -*-
import argparse
def build():
    return argparse.ArgumentParser()
"""},
        "request": (
            "把 cli.py 拆成 cli_args.py 提供 build_parser() 与 cli_run.py 提供 run(argv)；"
            "cli.py 作为入口 re-export；再写 tests/test_cli_live.py，用 unittest 编写测试覆盖解析与 run。"
            "要求：3 个文件完整内容，相对路径。"),
        "verify": "cli_args.py cli_run.py tests/test_cli_live.py",
        "compile": ["cli.py", "cli_args.py", "cli_run.py"],
    },
    {
        "title": "JSON 校验器拆分并补测试",
        "seed": {"jv.py": """# -*- coding: utf-8 -*-
def validate(obj):
    return isinstance(obj, dict)
"""},
        "request": (
            "把 jv.py 拆成 jv_schema.py 提供 schema()、jv_check.py 提供 check(obj)；"
            "jv.py re-export；再写 tests/test_jv_live.py，用 unittest 编写测试覆盖 schema 与 check。"
            "要求：3 个文件完整内容，相对路径。"),
        "verify": "jv_schema.py jv_check.py tests/test_jv_live.py",
        "compile": ["jv.py", "jv_schema.py", "jv_check.py"],
    },
]

# 解析 LLM 文本里的代码块：```python\npath: xxx.py\n<content>\n```
BLOCK_RE = re.compile(
    r"```(?:python|py)?\s*\n(?:#\s*file:\s*|path:\s*)?([A-Za-z0-9_./-]+\.py)\s*\n(.*?)```",
    re.IGNORECASE | re.DOTALL)


def parse_files(text: str) -> dict:
    """从 LLM 输出里抽出 {相对路径: 内容}；路径必须安全（不许 .. / 绝对）。"""
    out = {}
    for m in BLOCK_RE.finditer(str(text or "")):
        rel = m.group(1).strip().lstrip("./")
        body = m.group(2).rstrip() + "\n"
        if not rel or ".." in rel or rel.startswith("/") or ":" in rel:
            continue
        out[rel] = body
    return out


def write_files(root: Path, files: dict, seed: dict) -> dict:
    """先落 seed，再落 LLM 产出；原子写防半截文件。"""
    for rel, body in (seed or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    written = []
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(body, encoding="utf-8")
        tmp.replace(p)
        written.append(rel)
    return {"written": written}


def compile_check(root: Path, rels: list) -> dict:
    """编译门禁：每个 .py 必须语法正确。"""
    bad = []
    for rel in rels:
        p = root / rel
        if not p.is_file():
            bad.append({"path": rel, "error": "missing"})
            continue
        r = subprocess.run([sys.executable, "-m", "py_compile", str(p)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30)
        if r.returncode != 0:
            bad.append({"path": rel, "error": (r.stderr or "")[-500:]})
    return {"ok": not bad, "files": rels, "bad": bad}


def unittest_check(root: Path) -> dict:
    """单测门禁：跑 tests/ 下的 *live.py，必须全绿。

    ★ unittest discover 要求 tests/ 是 importable 包。LLM 交付物里不含
    __init__.py（它不算产品代码），由脚手架补一个空文件——这是测试基础设施，
    不放松"测试必须真通过"的判据。
    """
    tdir = root / "tests"
    if not tdir.is_dir():
        return {"ok": False, "error": "no_tests_dir"}
    init = tdir / "__init__.py"
    if not init.exists():
        init.write_text("# test package (harness scaffold)\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "unittest", "discover",
                        "-s", "tests", "-t", "."], cwd=str(root),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=90)
    return {"ok": r.returncode == 0,
            "output": ((r.stdout or "") + (r.stderr or ""))[-1500:]}


def verifier_check(root: Path, task: dict) -> dict:
    """产物门禁：task.verify 声明的每个文件必须存在且非空且非拒绝文本。

    ★ 不用 Verifier._check_outputs：它的路径正则只认 docs/dgtf_super_agent/
    scripts 等前缀，而 live 证据写在临时目录的相对路径（textstats/ 等），
    用它会被"零声明→假绿"。这里做等价但更严格的显式核对。
    """
    bad = ("无法", "不能完成", "尚未完成", "未实现", "TODO")
    checked = []
    for rel in task["verify"].split():
        p = root / rel
        if not p.is_file():
            return {"ok": False, "reason": "output_missing", "file": rel,
                    "checked": checked}
        try:
            body = p.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "reason": "output_unreadable", "file": rel,
                    "error": type(exc).__name__, "checked": checked}
        if not body.strip():
            return {"ok": False, "reason": "output_empty", "file": rel,
                    "checked": checked}
        if any(w in body for w in bad) and "已实现" not in body:
            return {"ok": False, "reason": "output_refusal", "file": rel,
                    "checked": checked}
        checked.append({"path": rel, "bytes": len(body)})
    return {"ok": True, "reason": "verified", "checked": checked,
            "evidence": ["output:%s bytes=%s" % (x["path"], x["bytes"])
                         for x in checked]}


def call_llm(prompt: str, model: str = MODEL,
             provider: str = "workbuddy") -> dict:
    t0 = time.time()
    if provider in ("deepseek", "remote"):
        from dgtf_super_agent.src.llm import OpenAICompatibleClient
        try:
            base = "https://api.deepseek.com/v1"
            model_name = "deepseek-chat"
            try:
                from dgtf_app import llm_credentials as _lc
                base = _lc.base_url() or base
                model_name = _lc.model() or model_name
            except Exception:
                pass
            c = OpenAICompatibleClient(base_url=base, model=model_name,
                                       timeout=PER_CALL_TIMEOUT,
                                       api_key_env="Super_Agent_API_KEY")
            msg = c.chat([{"role": "user", "content": prompt}],
                         temperature=0.2, max_tokens=4000)
            text = (msg.get("content") if isinstance(msg, dict)
                    else getattr(msg, "content", ""))
            return {"ok": bool(str(text or "").strip()),
                    "text": str(text or ""),
                    "elapsed_s": round(time.time() - t0, 1),
                    "usage": dict(getattr(c, "last_usage", {}) or {}),
                    "error": "" if str(text or "").strip() else "empty"}
        except Exception as exc:
            return {"ok": False, "elapsed_s": round(time.time() - t0, 1),
                    "error": "deepseek:" + str(exc)[:300]}
    if provider == "local":
        from dgtf_super_agent.src.llm import OpenAICompatibleClient
        try:
            c = OpenAICompatibleClient(base_url="http://127.0.0.1:8773/v1",
                                       model="local", timeout=PER_CALL_TIMEOUT,
                                       api_key_env="DGTF_LOCAL_API_KEY")
            msg = c.chat([{"role": "user", "content": prompt}],
                         temperature=0.2, max_tokens=4000)
            text = (msg.get("content") if isinstance(msg, dict)
                    else getattr(msg, "content", ""))
            return {"ok": bool(str(text or "").strip()),
                    "text": str(text or ""),
                    "elapsed_s": round(time.time() - t0, 1),
                    "usage": dict(getattr(c, "last_usage", {}) or {}),
                    "error": "" if str(text or "").strip() else "empty"}
        except Exception as exc:
            return {"ok": False, "elapsed_s": round(time.time() - t0, 1),
                    "error": "local_llm:" + str(exc)[:300]}
    from dgtf_super_agent.src.backend_impls import WorkBuddyChatBackend
    b = WorkBuddyChatBackend(model=model, timeout_s=PER_CALL_TIMEOUT)
    ok, env = b.available({})
    if not ok:
        return {"ok": False, "error": "backend_unavailable:" + str(env)[:200]}
    ok2, out = b._call(prompt)
    return {"ok": bool(ok2), "text": str(out or ""),
            "elapsed_s": round(time.time() - t0, 1),
            "error": "" if ok2 else "cli_failed"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3, help="目标数硬上限（默认 3）")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--indices", default="",
                    help="逗号分隔的任务序号，如 4,5,6；最多 3 个")
    ap.add_argument("--out", default="complex_live_evidence.json")
    ap.add_argument("--provider", default="workbuddy",
                    choices=["workbuddy", "local", "deepseek"])
    args = ap.parse_args()
    model = str(args.model or MODEL)
    n = max(1, min(3, int(args.n)))  # 硬上限 3，防额度黑洞
    idxs = []
    if str(args.indices or "").strip():
        try:
            idxs = [int(x) for x in str(args.indices).split(",") if x.strip()]
        except Exception:
            idxs = []
        idxs = [i for i in idxs if 1 <= i <= len(TASKS)][:3]
    if not idxs:
        idxs = list(range(1, n + 1))
    n = len(idxs)

    records = []
    for i, task_idx in enumerate(idxs):
        task = TASKS[task_idx - 1]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prompt = "\n".join([
                "你是资深 Python 工程师。完成下面的多文件重构任务。",
                "任务：" + task["request"],
                "现有文件内容：",
                *["--- %s ---\n%s" % (k, v) for k, v in task["seed"].items()],
                "",
                "输出要求：每个交付文件用一个 ```python 代码块，块内第一行写",
                "# file: <相对路径>，随后是该文件的完整代码。不要输出解释文字。",
            ])
            print("[%d/%d] calling %s ..." % (i + 1, n, model), flush=True)
            call = call_llm(prompt, model=model,
                            provider=str(args.provider or "workbuddy"))
            rec = {"index": task_idx, "title": task["title"], "model": model,
                   "call": {k: v for k, v in call.items() if k != "text"},
                   "verdict": "pending"}
            if not call.get("ok"):
                rec["verdict"] = "llm_failed"
                records.append(rec)
                break  # 失败即停，不重试
            files = parse_files(call.get("text") or "")
            rec["files_parsed"] = sorted(files)
            if not files:
                rec["verdict"] = "no_files_parsed"
                rec["raw_tail"] = str(call.get("text") or "")[-800:]
                records.append(rec)
                break
            write_files(root, files, task["seed"])
            comp = compile_check(root, task["compile"])
            unit = unittest_check(root)
            ver = verifier_check(root, task)
            rec["gates"] = {"compile": comp, "unittest": unit, "verifier": ver}
            ok = (comp.get("ok") and unit.get("ok") and ver.get("ok"))
            rec["verdict"] = "pass" if ok else "quality_gate_failed"
            records.append(rec)
            # 落每个目标的产出快照（临时目录会删，证据要留正文）
            rec["file_bodies"] = {k: v for k, v in files.items()}
            print("[%d/%d] %s compile=%s unittest=%s verifier=%s" % (
                i + 1, n, rec["verdict"], comp.get("ok"), unit.get("ok"),
                ver.get("ok")), flush=True)
            if not ok:
                break  # 失败即停

    passed = sum(1 for r in records if r["verdict"] == "pass")
    out = {"schema": "meta_dgtf.sa.complex_live.evidence.v1",
           "model": model, "provider": str(args.provider or "workbuddy"),
           "requested": n, "completed": len(records),
           "passed": passed, "records": records,
           "boundary": ("N<=3 小样本；验的是 LLM 真产出可编译/可测试/可核验的多文件代码，"
                        "不构成 SA 能重构任意代码的普适证明；provider 与模型见 records")}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / str(args.out or "complex_live_evidence.json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"model": model, "passed": passed,
                      "completed": len(records),
                      "failed_at": next((r["verdict"] for r in records
                                         if r["verdict"] != "pass"), None)},
                     ensure_ascii=False))
    return 0 if passed == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
