# -*- coding: utf-8 -*-
"""各后端实现 + 唯一注册表构建函数。

后端自己只声明能力/成本/可用性并跑自己的活；选择谁由 backend_dispatch.plan 决定。
新增后端 = 在这里加一个类 + 在 build_registry 注册一次，不用改两处 if/else。
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from .backend_dispatch import (BackendPort, BackendResult, BackendRegistry,
                               KIND_CHAT, KIND_TOOLS, KIND_HYBRID,
                               COST_FREE, COST_LOCAL, COST_EXTERNAL, COST_PAID)

# ★ 2026-12-12 修：原值写死 "E:/workbuddy/resources/app.asar.unpacked/cli/bin/codebuddy"，
#   但 WorkBuddy 实际装在**版本化目录** `E:/workbuddy/versions/<ver>/resources/...`，
#   少了 `versions/<ver>` 这一段 ⇒ codebuddy_entry() 永远 False ⇒
#   workbuddy_chat / workbuddy_tools 两个 q=4 后端恒不可用，SA 只能退到
#   deepseek_web(q=1)。这里保留旧值作**最后兜底**，实际用动态度发现。
CODEBUDDY_REL = "E:/workbuddy/resources/app.asar.unpacked/cli/bin/codebuddy"
_CODEBUDDY_SUFFIX = Path("resources/app.asar.unpacked/cli/bin/codebuddy")


def _ver_key(p) -> tuple:
    """版本目录名按**数字元组**比较（不按字符串）。

    ★ 字符串排序会把 22.9.0 排在 22.23.4 之前（'9' > '2'），从而选中更旧的
      版本。`_find_node` 原用 sorted(..., reverse=True) 就有这个隐患，只是本机
      当时只有一个版本没暴露。此处统一，两处共用一份实现。
    """
    import re as _re
    nums = _re.findall(r"\d+", str(getattr(p, "name", p)))
    return tuple(int(x) for x in nums) if nums else (0,)


def _discover_codebuddy() -> str:
    """按优先级找一个真实存在的 CLI 入口。

    顺序：
      1. DGTF_CODEBUDDY_EXE（显式覆盖）
      2. 已知安装根的 versions/*/resources/app.asar.unpacked/cli/bin/codebuddy
         （WorkBuddy 版本化安装：5.12.x 等；取版本号最大的）
      3. 旧硬编码 CODEBUDDY_REL（非版本化安装的后备）
    找不到就返回 ""，由调用方明确报「CLI 不存在」，**绝不猜**。
    """
    env = str(os.getenv("DGTF_CODEBUDDY_EXE") or "").strip()
    if env and Path(env).is_file():
        return env
    # 安装根候选：旧硬编码的上两级 + 常见盘符
    roots = []
    try:
        roots.append(Path(CODEBUDDY_REL).parents[4])
    except Exception:  # noqa: BLE001
        pass
    for _d in ("E:", "D:", "C:"):
        roots.append(Path(_d + "/workbuddy"))
    seen = set()
    for root in roots:
        key = str(root).lower()
        if key in seen:
            continue
        seen.add(key)
        vers = root / "versions"
        if not vers.is_dir():
            continue

        for vd in sorted([d for d in vers.iterdir() if d.is_dir()],
                         key=_ver_key, reverse=True):
            cand = vd / _CODEBUDDY_SUFFIX
            if cand.is_file():
                return str(cand)
    fallback = Path(CODEBUDDY_REL)
    return str(fallback) if fallback.is_file() else ""
ROOT = Path(__file__).resolve().parents[2]


def _lane_policy():
    """返回 (local_only, cloud_enabled, external_enabled, hybrid_mode)。"""
    try:
        from dgtf_app import local_only as _lo
        lo, ce, ee = bool(_lo.local_only()), bool(_lo.cloud_enabled()), bool(_lo.external_enabled())
    except Exception:  # noqa: BLE001
        lo, ce, ee = False, True, True
    try:
        from dgtf_app import hybrid_chain as _hc
        hm = _hc.mode() == "hybrid"
    except Exception:  # noqa: BLE001
        hm = False
    return lo, ce, ee, hm


def _local_only() -> bool:
    return _lane_policy()[0]


def _hybrid_mode() -> bool:
    return _lane_policy()[3]


def codebuddy_exe() -> Path:
    return Path(_discover_codebuddy() or CODEBUDDY_REL)


def _wb_auth_token() -> str:
    """从 CLI 登录态文件读明文 JWT（不落日志、不回显）。"""
    import json as _json
    import os as _os
    candidates = []
    local = _os.environ.get("LOCALAPPDATA") or ""
    if local:
        candidates.append(Path(local) / "CodeBuddyExtension" / "Data"
                          / "Public" / "auth" / "Tencent-Cloud.coding-copilot.info")
    for p in candidates:
        try:
            if not p.is_file():
                continue
            d = _json.loads(p.read_text(encoding="utf-8", errors="replace"))
            tok = str(((d.get("auth") or {}).get("accessToken") or "")).strip()
            if tok and tok.startswith("eyJ"):
                return tok
        except Exception:
            continue
    return ""


def _wb_auth_env() -> dict:
    """给 CLI 子进程用的环境：有 JWT 就注入，其余继承。"""
    import os as _os
    env = dict(_os.environ)
    tok = _wb_auth_token()
    if tok:
        env["CODEBUDDY_AUTH_TOKEN"] = tok
    return env


def _find_node() -> str:
    import shutil
    node = str(os.getenv("DGTF_NODE_EXE") or "") or (shutil.which("node") or "")
    if not node:
        # ★ 按版本号数字元组降序（原 reverse=True 是字符串序，见 _ver_key）
        for cand in sorted(Path.home().glob(
                ".workbuddy/binaries/node/versions/*/node.exe"),
                key=lambda c: _ver_key(c.parent), reverse=True):
            if cand.is_file():
                node = str(cand)
                break
    return node


def codebuddy_entry() -> Path:
    """找**真正能跑**的 CLI 入口。

    `bin/codebuddy` 会 require ../dist/codebuddy*；WorkBuddy 更新后 dist/
    可能只剩 codebuddy-lite-wb.mjs，入口就成了坏的。此时回退到那个 mjs
    （实测 --help 完整、-p 能走到认证检查）。
    """
    env = str(os.getenv("DGTF_CODEBUDDY_EXE") or "").strip()
    if env and Path(env).is_file():
        return Path(env)
    default = Path(_discover_codebuddy() or CODEBUDDY_REL)
    dist = default.parent.parent / "dist"
    # 标准入口只有在它依赖的 dist 文件齐备时才认
    deps = ("codebuddy", "codebuddy.js", "codebuddy-headless",
            "codebuddy-headless.js")
    if default.is_file() and (not dist.is_dir() or
                              any((dist / d).is_file() for d in deps)):
        return default
    for cand in sorted(dist.glob("codebuddy*.mjs")) if dist.is_dir() else []:
        if cand.is_file():
            return cand
    return default


def codebuddy_cmd() -> list:
    """codebuddy 是无扩展名的 Node 脚本，subprocess 不能直接执行（WinError 193）。

    Bash 下能跑是因为 shebang；Python 必须显式带 node.exe。
    """
    node = _find_node()
    p = codebuddy_entry()
    return [node, str(p)] if node and p.is_file() else []


def codebuddy_missing() -> str:
    """codebuddy_cmd() 为空时**说清缺哪一样**。

    原来三处只报「codebuddy CLI 或 node 解释器不存在」，排查时分不清是
    入口路径失效、还是 node 没装 —— 2026-12-12 实测为此多绕了一圈。
    返回 "" 表示两样都在；否则返回可直接进日志的原因。
    """
    node = _find_node()
    entry = codebuddy_entry()
    if not node:
        return "node 解释器不存在（PATH 无 node，.workbuddy/binaries 下也没扫到）"
    if not entry.is_file():
        return ("codebuddy CLI 入口不存在（找过 versions/*/resources"
                "/app.asar.unpacked/cli/bin/codebuddy 与旧硬编码路径）")
    return ""


def _decode(b) -> str:
    data = b or b""
    for enc in ("utf-8", "gbk"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _quota_exhausted_text(text: str) -> bool:
    """识别 WorkBuddy/CodeBuddy 的 429 额度不足回包（CLI 可能 rc=0 但把错误当正文）。

    只有明确额度/限流标志才算；避免把普通回答里出现的 429 误判成失败。
    """
    s = str(text or "")
    if not s:
        return False
    if ("额度已用尽" in s or "购买加量包" in s
            or "codebuddy.cn/profile/usage" in s):
        return True
    low = s.lower()
    if "429" in s and ("额度" in s or "quota" in low or "rate limit" in low
                       or "too many requests" in low):
        return True
    return False


def _extract_cli_answer(text: str) -> str:
    """codebuddy --output-format json 的结构可能因版本不同，宽进宽出。"""
    s = str(text or "").strip()
    if not s:
        return ""
    try:
        obj = json.loads(s)
        # ★ 新版本 CLI（v2.184）：--output-format json 输出消息数组流，
        #   末尾 {"type":"result","result":"最终答案",...} 才是正文（实机验证）。
        if isinstance(obj, list):
            for item in reversed(obj):
                if isinstance(item, dict) and item.get("type") == "result":
                    rv = item.get("result")
                    if isinstance(rv, str) and rv.strip():
                        return rv.strip()
            return ""
        if isinstance(obj, dict):
            for key in ("result", "answer", "text", "output", "content"):
                v = obj.get(key)
                if isinstance(v, str) and v.strip():
                    return v.strip()
            for key in ("message", "choices"):
                v = obj.get(key)
                if isinstance(v, dict) and isinstance(v.get("content"), str):
                    return v["content"].strip()
    except Exception:  # noqa: BLE001
        pass
    return s[:8000]


class DryBackend(BackendPort):
    name = "dry"
    kind = KIND_HYBRID
    capabilities = ("dry-run",)
    cost = COST_FREE

    def available(self, ctx):
        # 演练后端绝不能混进真实链：它只会回一句"演练：…"，
        # 一旦被当降级候选选中，就是**假成功**（比失败更危险）。
        ok = bool((ctx or {}).get("dry_run"))
        return ok, "" if ok else "演练后端仅在 dry_run=true 时启用"

    def run(self, task, ctx=None, emit=None):
        return BackendResult(True, answer="演练：" + str(task or "")[:200],
                             progress=True, note="dry-run 零成本")


class ActionsBackend(BackendPort):
    """结构化动作：人写/模板生成的确定性清单，零 API。"""
    name = "actions"
    kind = KIND_TOOLS
    capabilities = ("write_file", "append_file", "mkdir", "edit_file",
                    "copy_file", "delete_file", "run_cmd")
    cost = COST_FREE

    def available(self, ctx):
        return bool((ctx or {}).get("actions")), "没有动作清单"

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa import executor_port as ep
        c = dict(ctx or {})
        root = str(c.get("root") or ROOT)
        acts = list(c.get("actions") or [])
        # driver 是"每步一条动作"语义：传了 step 就只跑那一条，
        # 否则（API/模板直达）才跑整份清单。否则第一步就把后面几条重跑一遍。
        if "step" in c:
            _i = int(c.get("step") or 0)
            if _i >= len(acts):
                return BackendResult(True, answer="", progress=False,
                                     note="没有更多动作")
            acts = [acts[_i]]
        # 串/并/串并智能调度：只读动作按段并行，写/命令保持串行屏障。
        # 结果始终按原清单顺序回放，失败语义保持“遇错即停”。
        from dgtf_engine.sa import hybrid_exec as _hx
        _tasks = []
        for _i, _a in enumerate(acts):
            _op = str((_a or {}).get("op") or "")
            _par = _op in ep.READ_ONLY_OPS
            if (_a or {}).get("parallel") is True:
                _par = True
            if (_a or {}).get("parallel") is False:
                _par = False
            _tasks.append({"index": _i, "action": _a, "parallel": _par})

        def _do_one(_t):
            _a = _t.get("action") or {}
            _det = {}
            _ok, _note = ep.apply_action(
                root, _a, detail=_det,
                permission=str(c.get("permission") or "workspace-write"))
            return {"ok": bool(_ok), "note": _note,
                    "output": str(_det.get("output") or ""),
                    "op": str(_a.get("op") or "")}

        _rows = _hx.run_staged(_tasks, _do_one,
                               max_parallel=int(c.get("parallel_max") or 4))
        notes = []
        outputs = []
        _par_n = sum(1 for _t in _tasks if _t.get("parallel"))
        for _t, _r in zip(_tasks, _rows):
            _r = _r or {"ok": False, "note": "action_not_run"}
            _note = str(_r.get("note") or _r.get("error") or "")
            notes.append(_note)
            if _r.get("output"):
                outputs.append(str(_r.get("output")))
            emit({"type": "action", "op": _r.get("op") or "",
                  "ok": bool(_r.get("ok")), "note": _note,
                  "parallel": bool(_t.get("parallel"))})
            if not _r.get("ok"):
                return BackendResult(False, note=_note,
                                     output="\n".join(outputs))
        _stage = _hx.describe(_tasks)
        return BackendResult(True, answer="\n".join(notes), progress=bool(acts),
                             note="%d 条动作完成（%d 并行/串行混合）" % (
                                 len(acts), _par_n),
                             output="\n".join(outputs), meta={"hybrid": _stage})


class LocalBackend(BackendPort):
    """本机 8773。注意：当前 8773 实为 QA 校验器，不是通用模型，默认关闭。"""
    name = "local"
    kind = KIND_CHAT
    capabilities = ("chat",)
    cost = COST_LOCAL
    quality = 1

    def available(self, ctx):
        c = dict(ctx or {})
        if c.get("allow_local_nonGeneral") is True:
            return True, ""
        return False, "本地 8773 不是通用模型（实测只回 QA 校验 JSON），默认关闭"

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        c = dict(ctx or {})
        llm = OpenAICompatibleClient(
            base_url=str(c.get("llm_base_url") or "http://127.0.0.1:8773/v1"),
            model=str(c.get("llm_model") or "local"),
            api_key_env="DGTF_LOCAL_KEY", timeout=60.0)
        ans = str(llm.chat(str(task or "")) or "").strip()
        return BackendResult(bool(ans), answer=ans, progress=bool(ans),
                             note="local 模型")


class LocalHybridBackend(BackendPort):
    """纯本地 chat：按任务复杂度走 Forge 4B / wackMall 35B。"""

    name = "local_hybrid"
    kind = KIND_CHAT
    capabilities = ("chat",)
    cost = COST_LOCAL
    quality = 4

    def available(self, ctx):
        try:
            from dgtf_app import hybrid_chain as hc
            if hc.mode() != "hybrid":
                return False, "hybrid 部署未启用"
            h = hc.health_snapshot()
            ok = bool((h.get("llama") or {}).get("ok")
                      or (h.get("forge") or {}).get("ok"))
            return ok, "" if ok else "本地 4B/35B 均不可用"
        except Exception as exc:  # noqa: BLE001
            return False, "本地混合链路不可用：%s" % str(exc)[:120]

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        try:
            from dgtf_app import hybrid_chain as hc
            c = dict(ctx or {})
            t = str(task or "")
            ov = hc.preset_overrides(task=t) or {}
            base = str(ov.get("api.base_url") or hc.primary_base_url(task=t))
            model = str(ov.get("api.default_model") or "qwen3.6-35b-a3b")
            # ★ 2026-12-17（App 2.16.649）：纯 chat 不再沿用 240s 长任务超时。
            #   本地模型卡住时应尽快失败让 dispatch 换后端，而不是把整条链拖死。
            try:
                _chat_to = float(os.getenv(
                    "DGTF_SA_LOCAL_CHAT_TIMEOUT", "60") or 60)
            except (TypeError, ValueError):
                _chat_to = 60.0
            _chat_to = max(10.0, min(240.0, _chat_to))
            llm = OpenAICompatibleClient(
                base_url=base, model=model,
                api_key_env="DGTF_LOCAL_KEY", timeout=_chat_to)
            # ★ 多轮记忆：本地 4B/35B 也必须带上会话历史，不能只发当前这一句。
            msgs = []
            hist = c.get("history")
            if isinstance(hist, list):
                for _h in hist[-12:]:
                    if not isinstance(_h, dict):
                        continue
                    _r = str(_h.get("role") or "")
                    _ct = str(_h.get("content") or "").strip()
                    if _r in ("user", "assistant") and _ct:
                        msgs.append({"role": _r, "content": _ct[:4000]})
            msgs.append({"role": "user", "content": t})
            res = llm.chat(msgs)
            ans = str(getattr(res, "content", "") or "").strip()
            upstream = "wackMall 35B" if "8080" in base else "Forge 4B"
            return BackendResult(bool(ans), answer=ans, progress=bool(ans),
                                 note="本地混合（%s）" % upstream)
        except Exception as exc:  # noqa: BLE001
            return BackendResult(
                False, note="本地混合失败(%ss)：%s"
                % (_chat_to if "_chat_to" in locals() else "?",
                   str(exc)[:160]))


class EngineBackend(BackendPort):
    """DGTF 引擎：跑研究型任务（修行 / 研究 / 对撞 / 元 四层）。

    与 SA 的关系：**两条线，但有归属**。
    · 引擎产物落在 `outputs/`，格式与含义由引擎决定，SA 不改它；
    · SA 触发时通过 `opts.session_id` 传入会话 id，引擎收尾写一个
      `.sa_link.json` 旁路文件 ⇒ 产物能反查「是谁触发的」；
    · 读不到旁路文件就是"无归属"，**不猜**。

    为什么不用 `mission`：mission 是只读本地流程，不跑引擎的四层推理。
    """
    name = "engine"
    kind = KIND_TOOLS
    capabilities = ("tools", "research")
    cost = COST_LOCAL
    quality = 3

    def available(self, ctx):
        try:
            from dgtf_app import engine_runner  # noqa: F401
            return True, ""
        except Exception as exc:  # noqa: BLE001
            return False, "引擎不可用：%s" % str(exc)[:100]

    def run(self, task, ctx=None, emit=None):
        c = dict(ctx or {})
        import time as _t
        try:
            from dgtf_engine.sa import tasks as _sa_tasks
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="引擎任务桥导入失败：%s"
                                 % str(exc)[:120])
        try:
            _sub = _sa_tasks.submit(str(task or ""),
                                    {"session_id": str(c.get("session_id")
                                                     or "")})
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="引擎启动失败：%s"
                                 % str(exc)[:120])
        tid = str(_sub.get("task_id") or "")
        if emit:
            emit({"type": "tool_call", "phase": "engine", "tool": "engine_start",
                  "args": {"task_id": tid}})
        import os as _os
        wait_s = float(c.get("task_timeout_s") or 0) or float(
            _os.getenv("DGTF_ENGINE_WAIT_S", "300") or 300)
        t0 = _t.time()
        last = ""
        row = {}
        while _t.time() - t0 < wait_s:
            row = _sa_tasks.get(tid) or {}
            st = str(row.get("status") or "")
            if st and st != last:
                last = st
                if emit:
                    emit({"type": "progress", "phase": "engine", "status": st})
            if st in ("done", "error", "cancelled", "paused"):
                break
            _t.sleep(2.0)
        st = str(row.get("status") or "timeout")
        if st == "done":
            ans = str((row.get("answer") or row.get("summary")
                       or row.get("question") or ""))[:4000]
            return BackendResult(True, answer=ans or "引擎已完成",
                                 note="engine:%s" % tid,
                                 meta={"engine_task_id": tid,
                                       "engine_output": str(row.get("output_name")
                                                            or ""),
                                       "engine_status": st,
                                       "engine_session_id": str(
                                           row.get("session_id") or "")})
        if st == "timeout":
            return BackendResult(False, note="引擎超时未完成:%s" % tid)
        return BackendResult(False, note="引擎%s:%s" % (st, tid),
                             meta={"engine_task_id": tid,
                                   "engine_status": st})


class MissionBackend(BackendPort):
    """只读本地 mission：对齐旧的 MissionExecutor，零 API 成本。"""
    name = "mission"
    kind = KIND_HYBRID
    capabilities = ("local", "deterministic")
    # 档位设为 LOCAL 而非 FREE：它是会推进任务的本地路径，
    # 不该靠名字排序抢在 planned_actions / actions 前面当首选。
    cost = COST_LOCAL
    quality = 2

    def available(self, ctx):
        try:
            from dgtf_app.agent_console import local_autonomy_mission  # noqa: F401
            return True, ""
        except Exception as exc:  # noqa: BLE001
            return False, "本地 mission 不可用：%s" % str(exc)[:120]

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa.autonomy_driver import step_local_mission
        c = dict(ctx or {})
        r = step_local_mission({"goal": str(task or ""),
                                "root": str(c.get("root") or ROOT)},
                               float(c.get("timeout_s") or 90)) or {}
        ok = bool(r.get("ok"))
        # ★ 只有真拿到产出才算成功；否则交回调度层继续降级，
        #   不能把 "mission xxx done" 这种状态串当答案。
        ans = str(r.get("answer") or "").strip()
        return BackendResult(ok and bool(ans), answer=ans,
                             progress=bool(r.get("progress")),
                             note=str(r.get("note") or ""))


class DSHBackend(BackendPort):
    name = "dsh"
    kind = KIND_HYBRID
    capabilities = ("chat", "tools", "external")
    cost = COST_EXTERNAL
    # ★ 2026-11-17 用户判断「DSH 也不错」：从 2 提到 4。
    #   DSH 是 chat+tools 全能型，成本档与 WorkBuddy 相同（EXTERNAL=2），
    #   低于 remote 的 PAID(3) —— 提权后它会在 balanced/premium 下排到 remote 前面。
    quality = 4

    def available(self, ctx):
        try:
            from dgtf_engine.sa import dsh_client
            ok = bool(dsh_client.available(timeout=2))
            if ok:
                # RPC 深度健康：DSH 界面在、RPC 挂住时必须快速跳过，
                # 否则单次会白等 120s+ 才降级。
                ok = bool(dsh_client.healthy(timeout=4.0))
        except Exception:
            ok = False
        return ok, "" if ok else "DSH RPC 不可用（快速跳过）"

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa import dsh_client
        c = dict(ctx or {})
        # 20261130：所有 DSH 执行统一走隔离会话，不碰当前 DSH GUI 对话。
        # permission 由 SA 上下文下传；缺省只读，避免隔离会话越权。
        _perm = str(c.get("permission") or c.get("permission_preset") or "read-only")
        try:
            r = dsh_client.submit_isolated(
                str(task or ""), timeout=180, poll=0.8,
                backend="dsh", permission=_perm) or {}
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="DSH 隔离执行失败：%s" % str(exc)[:200])
        ans = str(r.get("answer") or "")
        _sid = str(r.get("session_id") or "")
        return BackendResult(bool(r.get("ok")) and bool(ans), answer=ans,
                             progress=bool(ans),
                             note="dsh-isolated %s%s" % (
                                 _sid[:24], " · " + str(r.get("workspace") or "")
                                 if r.get("workspace") else ""))


def _engine_chat_model() -> str:
    """对话模型沿用 Meta-DGTF 引擎参数（api.default_model）。"""
    try:
        from dgtf_engine.sa.params import llm_model
        return llm_model()
    except Exception:
        return "deepseek-flash"


class RemoteBackend(BackendPort):
    """远端 OpenAI 兼容 API，按 token 计费。"""
    name = "remote"
    kind = KIND_HYBRID
    capabilities = ("chat", "tools", "paid", "vision")
    cost = COST_PAID
    # ★ 2026-11-17 用户明确要求「remote 还是首位」：4 → 5。
    #   高于 dsh / workbuddy_* 的 4，任何模式下都排链首。
    quality = 5

    def available(self, ctx):
        from dgtf_engine.sa.executor_port import RemoteExecutor
        ex = RemoteExecutor()
        key = ex._key()
        if not key:
            return False, "缺少远端密钥"
        # ★ 余额感知：只有"明确查到欠费"才剔除 remote；探测失败(未知)放行，
        #   避免网络抖动误杀能用的后端——真撞 402 时 dispatch 链仍会降级。
        c = dict(ctx or {})
        if c.get("skip_balance_probe"):
            return True, ""
        try:
            from dgtf_engine.sa.remote_balance import check_balance
            res = check_balance(key, getattr(ex, "base_url", ""))
            self._balance = res
            if res.get("usable") is False:
                return False, "远端余额不足（只读探测，5 分钟缓存）"
            if res.get("low_balance") and not c.get("allow_low_balance"):
                return False, "远端余额低（¥%s ≤ ¥%s，本地兜底）" % (
                    res.get("amount_cny"), res.get("threshold_cny"))
        except Exception:
            pass
        return True, ""

    def run(self, task, ctx=None, emit=None):
        c = dict(ctx or {})
        from .backend_dispatch import needs_tools as _needs_tools
        # ★★ 多模态优先：带图就必须看图作答，不能再走纯文本分支。
        #   images 支持 [{name,b64} | path | url]，由前端/调用方提供。
        _imgs = c.get("images") or []
        if isinstance(_imgs, list) and _imgs:
            from dgtf_engine.sa.llm import OpenAICompatibleClient
            try:
                llm = OpenAICompatibleClient(
                    base_url="https://api.deepseek.com/v1",
                    model="deepseek-flash",
                    api_key_env="Super_Agent_API_KEY", timeout=120.0)
                import base64 as _b64
                import mimetypes as _mt
                import tempfile as _tf
                paths, urls, tmp_files = [], [], []
                for it in _imgs[:12]:          # 官方单请求最多 600 图，这里限 12 防爆
                    if isinstance(it, dict):
                        b64 = str(it.get("b64") or "").strip()
                        if b64:
                            if b64.startswith("data:"):
                                b64 = b64.split(",", 1)[-1]
                            name = str(it.get("name") or "image.jpg")
                            mime = (_mt.guess_type(name)[0] or "image/jpeg")
                            ext = "." + (mime.split("/")[-1] if "/" in mime else "jpg")
                            try:
                                raw = _b64.b64decode(b64)
                                fd, pth = _tf.mkstemp(suffix=ext)
                                with __import__("os").fdopen(fd, "wb") as fh:
                                    fh.write(raw)
                                paths.append(pth)
                                tmp_files.append(pth)
                            except Exception:
                                continue
                        elif it.get("path"):
                            paths.append(str(it["path"]))
                        elif it.get("url"):
                            urls.append(str(it["url"]))
                    elif isinstance(it, str):
                        if it.lower().startswith(("http://", "https://")):
                            urls.append(it)
                        else:
                            paths.append(it)
                if not paths and not urls:
                    return BackendResult(False, note="图片解码失败（无可用图像）")
                if emit:
                    emit({"type": "tool_call", "phase": "vision", "tool": "vision",
                          "args": {"images": len(paths) + len(urls)}})
                _q = str(task or "").strip() or "请描述这张图片的内容。"
                _ans = llm.vision(_q, image_paths=paths, image_urls=urls,
                                  detail=str(c.get("image_detail") or "auto"),
                                  thinking="enabled", reasoning_effort="high")
                for pth in tmp_files:
                    try:
                        __import__("os").unlink(pth)
                    except Exception:
                        pass
                if _ans:
                    if emit:
                        emit({"type": "tool_result", "phase": "vision",
                              "tool": "vision", "ok": True,
                              "result": "识别 %d 张图" % (len(paths) + len(urls))})
                    return BackendResult(True, answer=_ans, progress=True,
                                         note="remote 视觉（deepseek-flash · %d 图）"
                                              % (len(paths) + len(urls)))
                return BackendResult(False, note="视觉返回空")
            except Exception as _exc:  # noqa: BLE001
                return BackendResult(False, note="视觉失败：%s" % str(_exc)[:160])
        # ★ 纯对话：底层直调 DeepSeek API 返回文本（零浏览器、零截图、秒回）。
        #   不碰网页 DOM —— 那是 2.11.281 之前 deepseek_web 反复假超时的根源。
        if not _needs_tools(task, c):
            from dgtf_engine.sa.llm import OpenAICompatibleClient
            try:
                llm = OpenAICompatibleClient(
                    base_url="https://api.deepseek.com/v1",
                    model=_engine_chat_model(),   # 模型名沿用 Meta-DGTF 引擎参数
                    api_key_env="Super_Agent_API_KEY", timeout=90.0)
                # ★ 2026-12-03：纯对话人味层（语气/人设/去机器人腔）。
                from dgtf_engine.sa.chat_style import (
                    build_system_prompt as _bsp, detect_tone as _dtone,
                    humanize as _humanize, is_smalltalk as _smalltalk,
                    MAX_TOKENS as _MAXTOK)
                _hist0 = c.get("history")
                _tone = _dtone(task, _hist0)
                _small = _smalltalk(task)
                _web_chat_ok = not (_small or _tone == "emotional")
                if _small:
                    _tone = "casual"
                    _hist0 = []  # 打招呼不续写上一轮技术长文
                sys_p = _bsp(_tone,
                             str(c.get("system_extra") or ""),
                             "",
                             str(c.get("reply_style") or "natural"))
                if _small:
                    sys_p += ("\n用户只是在打招呼/寒暄：用一两句自然回应即可，"
                              "不要讲技术、不要汇报系统状态、不要列清单。")
                _mem0 = str(c.get("memory") or "").strip()
                if _mem0:
                    sys_p += ("\n\n更早会话摘要（可参考，不要机械复述）：\n"
                              + _mem0[-3000:])
                try:
                    from dgtf_engine.sa import chat_context as _cc
                    _pb0 = _cc.profile_block()
                    if _pb0:
                        sys_p += "\n\n" + _pb0
                    _cp0 = _cc.capability_prompt(task)
                    if _cp0:
                        sys_p += "\n\n" + _cp0
                except Exception:
                    pass
                try:
                    from dgtf_engine.sa.clock import now_line as _now_line
                    sys_p += (chr(10) * 2) + _now_line()
                except Exception:
                    pass
                # ★ 实时类问题先联网取事实，再让模型基于事实作答。
                #   两条路：优先官方 web_tools（模型自主多步搜索+读页，质量最高）；
                #   不可用时退回手工 RAG（一次预检索 + 塞进 system prompt）。
                _RT = ("今天", "今日", "最新", "现在", "当前", "新闻", "天气",
                       "股价", "汇率", "行情", "价格", "发布", "上市", "本周",
                       "本月", "最近", "今年", "实时", "刚刚", "http")
                _txt = str(task or "")
                _need_web = (bool(c.get("allow_web", True)) and _web_chat_ok
                             and any(w in _txt for w in _RT))
                # 服务端联网工具：模型自己决定搜什么、搜几次、打开哪些页面
                _web_tools_on = False
                if _need_web and c.get("use_web_tools", True):
                    _web_tools_on = True
                    if emit:
                        emit({"type": "tool_call", "phase": "web_tools",
                              "tool": "deepseek_web_search",
                              "args": {"query": _txt[:80]}})
                if _need_web and not _web_tools_on:
                    try:
                        from dgtf_engine.sa import web_search as _ws
                        if emit:
                            emit({"type": "tool_call", "phase": "web",
                                  "tool": "web_search", "args": {"query": _txt[:80]}})
                        _rows, _st = _ws.search(_txt, max_results=5,
                                                ori_question=_txt)
                        if _rows:
                            # 官方自带权威度：优先用权威 ≥3 的结果，避免低质站点
                            _good = [r for r in _rows
                                     if isinstance(r, dict)
                                     and (r.get("authority") or 0) >= 3]
                            _use = _good or _rows
                            _ctx_txt = "\n".join(
                                "- %s（%s）%s" % (r.get("title"), r.get("url"),
                                                 ("：" + r.get("claim")) if r.get("claim") else "")
                                for r in _use[:5])
                            sys_p += ("\n\n以下是刚刚联网检索到的资料，请优先依据它们回答，"
                                      "并在末尾标注来源链接；资料不足就直说：\n" + _ctx_txt)
                            if emit:
                                emit({"type": "tool_result", "phase": "web",
                                      "tool": "web_search", "ok": True,
                                      "result": "检索到 %d 条（%s）" % (len(_rows), _st)})
                        elif emit:
                            emit({"type": "tool_result", "phase": "web",
                                  "tool": "web_search", "ok": False,
                                  "result": "未检索到可用结果（%s）" % _st})
                    except Exception:
                        pass
                # ★ 多轮：把会话历史拼进 messages（没有历史就退化为单轮）。
                hist = _hist0
                msgs = [{"role": "system", "content": sys_p}]
                if isinstance(hist, list):
                    for h in hist[-12:]:
                        if not isinstance(h, dict):
                            continue
                        r = str(h.get("role") or "")
                        ct = str(h.get("content") or "").strip()
                        if r in ("user", "assistant") and ct:
                            msgs.append({"role": r, "content": ct[:4000]})
                msgs.append({"role": "user", "content": str(task or "")})
                # ★ 思考档位随难度自适应：寒暄/事实直答关思考（快）；
                #   推理/多步/代码类开思考（准）。ctx 可显式覆盖。
                _q = str(task or "")
                _hard = any(w in _q for w in (
                    "为什么", "如何", "证明", "推导", "比较", "分析", "设计",
                    "架构", "优化", "算法", "实现", "重构", "调试", "报错",
                    "计算", "多少", "方案", "权衡", "评估", "解释"))
                _think = str(c.get("thinking") or "").strip()
                if _think not in ("enabled", "disabled"):
                    _think = "enabled" if (_hard or len(_q) > 60) else "disabled"
                _effort = str(c.get("reasoning_effort") or "").strip()
                # 官方 effort 仅 low/high/max（medium 会被映射成 high）
                if _effort not in ("low", "high", "max"):
                    _effort = "high"
                _kw = {"thinking": _think, "reasoning_effort": _effort}
                if _web_tools_on:
                    # ★ 开思考 + 联网 = 深度思考搜索（多步推理中搜索、开网页、页内查找）
                    _kw["thinking"] = "enabled"
                    _kw["tools"] = [{"type": "deepseek_web_search"},
                                    {"type": "deepseek_read_url"}]
                    _kw.pop("reasoning_effort", None)
                _kw.pop("max_tokens", None)
                _resp = llm.chat(msgs, max_tokens=_MAXTOK.get(_tone, 800),
                                 temperature=0.3 if _tone == "technical" else 0.75,
                                 **_kw)
                ans = str(_resp.content or "").strip()
                _reason = str(getattr(_resp, "reasoning_content", "") or "").strip()
                if _reason and emit:
                    emit({"type": "text",
                          "text": "推理：" + _reason[:300].replace("\n", " ")})
                # ★ 服务端工具返回的引用：拼成「来源」清单（官方不在正文加角标）
                if _web_tools_on:
                    try:
                        _srcs, _seen = [], set()
                        for _st in (getattr(_resp, "server_tool_calls", None) or []):
                            for _call in (_st.get("calls") or []):
                                for _s in (_call.get("sources") or []):
                                    _u = str(_s.get("url") or "")
                                    if _u and _u not in _seen:
                                        _seen.add(_u)
                                        _srcs.append("· %s（%s）"
                                                     % (str(_s.get("title") or "")[:80], _u))
                                _pg = _call.get("page") or {}
                                _u2 = str(_pg.get("url") or "")
                                if _u2 and _u2 not in _seen:
                                    _seen.add(_u2)
                                    _srcs.append("· %s（%s）"
                                                 % (str(_pg.get("title") or "")[:80], _u2))
                        for _an in (getattr(_resp, "annotations", None) or []):
                            _uc = (_an or {}).get("url_citation") or {}
                            _u3 = str(_uc.get("url") or "")
                            if _u3 and _u3 not in _seen:
                                _seen.add(_u3)
                                _srcs.append("· %s（%s）"
                                             % (str(_uc.get("title") or "")[:80], _u3))
                        if _srcs and ans:
                            ans = ans + "\n\n**来源**\n" + "\n".join(_srcs[:8])
                        if emit:
                            emit({"type": "tool_result", "phase": "web_tools",
                                  "tool": "deepseek_web_search", "ok": True,
                                  "result": "模型自主联网：%d 条来源" % len(_srcs)})
                    except Exception:
                        pass
                from dgtf_engine.sa.chat_context import finalize_answer as _finalize
                ans = _finalize(task, ans, tone=_tone)
                if ans:
                    note = "remote 对话（deepseek-flash"
                    note += " · 思考" + ("开" if _think == "enabled" else "关")
                    if _web_tools_on:
                        note += " · 官方联网工具"
                    if isinstance(hist, list) and hist:
                        note += " · 上下文 %d 条" % len(hist[-12:])
                    note += "）"
                    return BackendResult(True, answer=ans, progress=True, note=note)
                return BackendResult(False, note="remote 对话返回空")
            except Exception as _exc:  # noqa: BLE001
                return BackendResult(False, note="remote 对话失败：%s" % str(_exc)[:160])
        # 任务/工具：autonomous function calling
        from dgtf_engine.sa.executor_port import RemoteExecutor
        # ★ 透传 emit：让执行中的思考/工具调用实时出现在「执行过程」。
        #   任务型给足时间（复杂任务 90s 常不够，与 App async 超时对齐）。
        try:
            _to = float(c.get("task_timeout_s") or 240)
        except Exception:
            _to = 240.0
        # ★ 2026-11-17：原来固定用 RemoteExecutor() 的默认 max_steps=3，
        #   "重构一个模块"这种任务会在第 3 步被硬停、产出半成品。
        #   改为按任务复杂度估（显式传入的 step_max_steps 优先）。
        from dgtf_engine.sa.executor_port import estimate_steps as _est
        _ms, _mt = _est(str(task or ""), c)
        r = RemoteExecutor(max_steps=_ms, max_tool_steps=_mt).run(
            {"goal": str(task or ""),
             "root": str(c.get("root") or ROOT),
             "permission": "workspace-write"},
            timeout_s=_to, emit=emit)
        return BackendResult(r.ok, answer=r.output or r.note,
                             progress=r.progress, note=r.note)


class WorkBuddyChatBackend(BackendPort):
    """WorkBuddy 作为对话模型后端：codebuddy -p 非交互调用。

    登录态由 WorkBuddy 桌面端管理；CLI 未登录时 run() 会明确报
    "Authentication required"，调度层据此降级，绝不静默失败。
    """
    name = "workbuddy_chat"
    kind = KIND_CHAT
    capabilities = ("chat", "connector")
    cost = COST_EXTERNAL
    # ★ 2026-11-17：3 → 4。与 remote 同质量但成本更低（EXTERNAL 2 < PAID 3），
    #   同质量下按成本排序 ⇒ 会排到 remote 之前。
    quality = 4

    def __init__(self, model: str = "fast-model", timeout_s: float = 120.0):
        self.model = str(model or "fast-model")
        self.timeout_s = float(timeout_s or 120)

    def available(self, ctx):
        if not codebuddy_cmd():
            return False, (codebuddy_missing() or "codebuddy CLI 不可用")
        c = dict(ctx or {})
        if c.get("allow_workbuddy") is False:
            return False, "调用方禁用 WorkBuddy"
        st = wb_login_state()
        if st.get("at") and not st.get("ok"):
            # probe_wb_login 的 why 已含完整原因，别再套一层前缀
            return False, str(st.get("why") or "WorkBuddy CLI 未登录")[:100]
        return True, ""

    def _call(self, prompt: str, extra=None) -> tuple:
        cmd = codebuddy_cmd()
        if not cmd:
            return False, (codebuddy_missing() or "codebuddy CLI 不可用")
        # ★ 以 Super Agent 身份回答：不让底层 CLI 自称 CodeBuddy Code，
        #   否则用户在统一对话框里看到的是工具身份、体验割裂。
        sa_sys = ("你是 Meta-DGTF 的 Super Agent，一个统一智能助手。"
                  "直接回答问题，不要提及 CodeBuddy、CLI 或底层实现细节。")
        try:
            from dgtf_engine.sa.clock import now_line as _now_line
            sa_sys += (chr(10) * 2) + _now_line()
        except Exception:
            pass
        cmd = cmd + ["-p", "--output-format", "json",
                     "--model", self.model,
                     "--append-system-prompt", sa_sys] + list(extra or []) + [str(prompt or "")]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True,
                               timeout=self.timeout_s, env=_wb_auth_env())
        except subprocess.TimeoutExpired:
            return False, "codebuddy 超时 %.0fs" % self.timeout_s
        except Exception as exc:  # noqa: BLE001
            return False, "%s: %s" % (type(exc).__name__, str(exc)[:160])
        text = _decode(p.stdout) + ("\n" + _decode(p.stderr) if p.stderr else "")
        if "Authentication required" in text or "/login" in text:
            return False, "WorkBuddy CLI 未登录：请先执行 codebuddy /login"
        if p.returncode != 0:
            return False, "codebuddy rc=%d：%s" % (p.returncode, text[:160])
        ans = _extract_cli_answer(text)
        if _quota_exhausted_text(text) or _quota_exhausted_text(ans):
            return False, "WorkBuddy 额度已用尽（429），请充值或切换后端"
        return True, ans

    def run(self, task, ctx=None, emit=None):
        c = dict(ctx or {})
        # ★ 多轮：CLI 只接单条 prompt，把历史压成「对话记录」前置。
        hist = c.get("history")
        prompt = str(task or "")
        if isinstance(hist, list) and hist:
            lines = []
            for h in hist[-12:]:
                if not isinstance(h, dict):
                    continue
                r = str(h.get("role") or "")
                ct = str(h.get("content") or "").strip()
                if not ct:
                    continue
                if r == "user":
                    lines.append("用户：" + ct[:1500])
                elif r == "assistant":
                    lines.append("助手：" + ct[:1500])
            if lines:
                prompt = ("以下是本会话此前的对话记录（供你理解上下文）：\n"
                          + "\n".join(lines)
                          + "\n\n用户最新消息：" + prompt
                          + "\n\n请只回答用户最新消息，不要重复历史内容。")
        ok, out = self._call(prompt)
        return BackendResult(ok, answer=out if ok else "", progress=ok,
                             note=out if not ok else "workbuddy_chat 完成")

    @staticmethod
    def probe_login() -> tuple:
        """诊断用：零成本读本地凭证判定登录态（不发计费调用）。"""
        st = _wb_local_login_state()
        return bool(st["ok"]), st["why"]


class WorkBuddyToolsBackend(BackendPort):
    """WorkBuddy 作为工具池：带 MCP 配置与工具白名单的非交互调用。"""
    name = "workbuddy_tools"
    kind = KIND_HYBRID
    capabilities = ("tools", "connector", "skill")
    cost = COST_EXTERNAL
    # ★ 2026-11-17：3 → 4（同上）
    quality = 4

    def __init__(self, timeout_s: float = 180.0):
        self.timeout_s = float(timeout_s or 180)

    def available(self, ctx):
        if not codebuddy_cmd():
            return False, (codebuddy_missing() or "codebuddy CLI 不可用")
        c = dict(ctx or {})
        if c.get("allow_workbuddy") is False:
            return False, "调用方禁用 WorkBuddy"
        st = wb_login_state()
        if st.get("at") and not st.get("ok"):
            # probe_wb_login 的 why 已含完整原因，别再套一层前缀
            return False, str(st.get("why") or "WorkBuddy CLI 未登录")[:100]
        return True, ""

    def run(self, task, ctx=None, emit=None):
        c = dict(ctx or {})
        extra = []
        if c.get("mcp_config"):
            extra += ["--mcp-config", str(c["mcp_config"])]
        if c.get("allowed_tools"):
            extra += ["--allowedTools", str(c["allowed_tools"])]
        if c.get("permission_mode"):
            extra += ["--permission-mode", str(c["permission_mode"])]
        ok, out = WorkBuddyChatBackend(timeout_s=self.timeout_s)._call(task, extra)
        return BackendResult(ok, answer=out if ok else "", progress=ok,
                             note=out if not ok else "workbuddy_tools 完成")


_WB_LOGIN = {"at": 0.0, "ok": False, "why": "未探测", "busy": False}
_WB_TTL = 300.0


def _wb_local_login_state() -> dict:
    """零成本登录态：只读本地 CLI 凭证文件，不发子进程 / 网络 / 模型调用。

    ★ 2026-11-18：原来的 probe_wb_login 每 5 分钟真跑一次 `codebuddy -p`
      「只回复 OK」探登录态，是一条**计费调用**（glm-5.3-flash，约 0.37/次），
      App 常开 = 每 5 分钟扣一次。这里换成读 CLI 自己的 auth 文件：
      token 存在且 JWT 未过期即判有凭证，全程纯文件读。
    历史事故（2026-11-16）：桌面端 hasSession=true 但 CLI hasAccessToken=false
      ⇒ 判据必须是 CLI 自己的 accessToken + exp，不能看桌面端 sessionState。
    代价：本地有效 ≠ 服务端一定放行（可能已吊销）。真实可用性由第一次业务
      调用验证；失败会按失败留痕降级，绝不静默吞。
    """
    import base64 as _b64
    import json as _json
    import time as _t
    tok = _wb_auth_token()
    if not tok:
        return {"ok": False,
                "why": "WorkBuddy CLI 未登录：本地无 accessToken（请执行 codebuddy /login）"}
    exp = None
    try:
        seg = tok.split(".")[1]
        seg += "=" * (-len(seg) % 4)
        payload = _json.loads(_b64.urlsafe_b64decode(seg).decode("utf-8", "replace"))
        exp = payload.get("exp")
    except Exception:  # noqa: BLE001 — 解析不出 exp 不当成有凭证，也不误杀
        exp = None
    if exp is None:
        return {"ok": True, "why": "本地凭证有效（未解析到 exp，未做联网验证）"}
    try:
        valid = float(exp) > float(_t.time())
    except Exception:  # noqa: BLE001
        valid = False
    if not valid:
        return {"ok": False, "why": "WorkBuddy CLI 本地凭证已过期（请重新执行 codebuddy /login）"}
    return {"ok": True, "why": "本地凭证有效（零成本探测，未做联网验证）"}


def wb_login_state() -> dict:
    """当前缓存的登录态（纯读，不触发探测）。"""
    return dict(_WB_LOGIN)


def probe_wb_login(force: bool = False, timeout_s: float = 45.0) -> dict:
    """零成本探测登录态（读本地凭证，不发计费调用），结果缓存 5 分钟。

    供 App 启动后台预热与 /api/agent/backends 使用；调度层只读缓存，
    不会在 plan() 里同步等 12 秒。
    """
    import time as _t
    now = float(_t.time())
    if (not force) and _WB_LOGIN["at"] and now - float(_WB_LOGIN["at"]) < _WB_TTL:
        return wb_login_state()
    if _WB_LOGIN["busy"]:
        if not force:
            return wb_login_state()
        # 手动刷新遇到后台正在探测时不能立刻返回旧值（点了像没反应）；
        # 等它结束再决定要不要自己重跑。
        import time as _tw
        deadline = float(_tw.time()) + timeout_s
        while _WB_LOGIN["busy"] and float(_tw.time()) < deadline:
            _tw.sleep(0.3)
        if _WB_LOGIN["at"] and float(_tw.time()) - float(_WB_LOGIN["at"]) < _WB_TTL:
            return wb_login_state()
    _WB_LOGIN["busy"] = True
    try:
        # ★ 2026-11-18：不再 _call("只回复 OK")——那是每 5 分钟扣积分的账单。
        st = _wb_local_login_state()
        _WB_LOGIN.update({"at": float(_t.time()), "ok": bool(st["ok"]),
                          "why": str(st["why"])[:200]})
    finally:
        _WB_LOGIN["busy"] = False
    return wb_login_state()


def build_registry(ctx: dict = None) -> BackendRegistry:
    """构建唯一注册表。只注册，不做网络探测（探测留给 available/dispatch）。"""
    r = BackendRegistry()
    from dgtf_engine.sa.deepseek_web_backend import DeepSeekWebBackend, DEFAULT_WAIT_S
    from dgtf_engine.sa.planned_actions_backend import PlannedActionsBackend
    from dgtf_engine.sa.workbuddy_web_backend import WorkBuddyWebBackend
    from dgtf_engine.sa.local_llm_backend import LocalLLMBackend
    _wait = float((ctx or {}).get("web_wait_s") or DEFAULT_WAIT_S)
    r.register(DryBackend())
    r.register(ActionsBackend())
    r.register(PlannedActionsBackend(wait_s=_wait))
    r.register(MissionBackend())
    # ★ [SA V0.15.5] 本地 8080 35B 直连后端：所有车道可见，
    #   available() 用 /props 探针判定服务端是否就绪，不引入假成功。
    r.register(LocalLLMBackend())
    # ★ 2026-11-17：引擎后端。SA 终于能触发 DGTF 引擎（研究/对撞/元），
    #   产物落 outputs/ 并带 .sa_link.json 旁路 ⇒ 可反查触发它的会话。
    r.register(EngineBackend())
    _lo, _ce, _ee, _hm = _lane_policy()
    if _hm:
        # 三车道 hybrid：本地 chat 与外部/云并存，默认本地优先
        r.register(LocalHybridBackend())
    if _lo:
        # 纯本地硬门：只留本地后端
        return r
    if _ce:
        r.register(DeepSeekWebBackend(wait_s=_wait))
        r.register(RemoteBackend())
    if _ee:
        r.register(WorkBuddyChatBackend())
        r.register(WorkBuddyToolsBackend())
        r.register(WorkBuddyWebBackend(wait_s=_wait))
        r.register(DSHBackend())
    # LocalBackend(8773) 是旧 QA 校验器，不是通用 chat；只在 legacy 注册
    if not _hm:
        r.register(LocalBackend())
    return r
