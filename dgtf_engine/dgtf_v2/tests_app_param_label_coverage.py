# -*- coding: utf-8 -*-
"""判据：dgtf_config.yaml 全量配置键在 App 参数面板都有中文标签。

根因（V2.4.31 发版门禁实测）：
- V2.4.8 / V2.4.22 往主配置加了 api.local_llm.url / api.local_llm.model /
  api.local_ctx_tokens 三个键，但 dgtf_app/params.py 的 _KEY_CN 没跟上；
- App selftest「参数标签统一成 键（中文说明）」由 627/0 掉到 626/1 ⇒
  docs/app_selftest_latest.json 变红 ⇒ fast_gate evidence_health 判红。
- 本判据把「主配置每个扁平键 → label_for 含 `（`」钉成可回归判据，
  引擎侧新增配置键时无需等 App selftest 才发现漏标签。

- A：真实 params.label_for 覆盖 dgtf_config.yaml 全量键（含本次补的 3 键）
- B：selftest 判据接线与 label_for 防双括号口径
- C：3 个变异体（逐个抹掉新补标签）必须判红
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


PARAMS_PATH = ROOT / "dgtf_app" / "params.py"
CFG_PATH = ROOT / "dgtf_config.yaml"
SELFTEST_PATH = ROOT / "dgtf_app" / "selftest.py"
ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.31.py"
NEW_KEYS = ("api.local_ctx_tokens", "api.local_llm.url", "api.local_llm.model")


def _load_params(name, src=None):
    src = src if src is not None else PARAMS_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, PARAMS_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(PARAMS_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(PARAMS_PATH), "exec"), mod.__dict__)
    return mod


def _flat(d, prefix=""):
    out = {}
    for k, v in (d or {}).items():
        key = prefix + k
        if isinstance(v, dict):
            out.update(_flat(v, key + "."))
        else:
            out[key] = v
    return out


PRM = _load_params("dgtf_params_label_cov")
CFG_KEYS = sorted(_flat(yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))))


def group_a():
    ck("A1 主配置扁平键非空", len(CFG_KEYS) >= 250, len(CFG_KEYS))
    nolit = [k for k in CFG_KEYS if "（" not in PRM.label_for(k)]
    ck("A2 全量配置键标签都含「（」", not nolit, nolit)
    dbl = [k for k in CFG_KEYS if "（（" in PRM.label_for(k)]
    ck("A3 无双括号标签", not dbl, dbl)
    for i, k in enumerate(NEW_KEYS, 4):
        lab = PRM.label_for(k)
        ck("A%d 新补键 %s 有中文说明" % (i, k),
           k in CFG_KEYS and "（" in lab and len(lab) > len(k) + 6, lab)


def group_b():
    src = PARAMS_PATH.read_text(encoding="utf-8")
    st = SELFTEST_PATH.read_text(encoding="utf-8")
    ck("B1 selftest 仍钉「参数标签统一」判据",
       "参数标签统一成「键（中文说明）」" in st and "not _nolit" in st)
    ck("B2 label_for 内层长括号转中点",
       're.sub(r"（([^（）]{3,})）", r" · \\1", cn)' in src)
    ck("B3 引擎版本锚 V2.4.31 存在", ENG_PATH.is_file())
    # ★ 2026-12-30 用户明确解冻 App 版本：不再锚定 2.16.663；改为校验
    #   版本单调向前（≥ 解冻起点 2.16.664）且当前版本有对应发布说明。
    _srv = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    _m = re.search(r'APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"', _srv)
    _ver = tuple(int(x) for x in _m.group(1).split(".")) if _m else (0, 0, 0)
    ck("B4 App 版本已解冻且 ≥ 2.16.664（有发布说明）",
       _ver >= (2, 16, 664)
       and (ROOT / "docs" / "releases"
            / ("app-V%s.md" % _m.group(1))).is_file(),
       _m.group(1) if _m else "APP_VERSION missing")


def group_c():
    src = PARAMS_PATH.read_text(encoding="utf-8")
    for i, k in enumerate(NEW_KEYS, 1):
        line = next(l for l in src.splitlines() if l.strip().startswith('"%s":' % k))
        ck("C%d.a 源码含 %s 标签行" % (i, k), src.count(line) == 1)
        m = _load_params("dgtf_params_label_mut%d" % i,
                         src.replace(line, "    # mutated out", 1))
        bad = [x for x in CFG_KEYS if "（" not in m.label_for(x)]
        ck("C%d.b 变异体（抹掉 %s 标签）⇒ 判红" % (i, k),
           bad == [k] or (k in bad and len(bad) == 1), bad)


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
