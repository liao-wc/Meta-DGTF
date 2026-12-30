# -*- coding: utf-8 -*-
"""统一后端调度层：一个注册表 + 一个纯函数决策 + 一条带留痕的降级执行链。

为什么要有这一层
----------------
此前后端选择散在两处：`autonomy.choose_executor()` 的八种 executor 与
`executor_port.pick()` 的六种实现，各有各的 if/else、各有各的优先级，
新增一个后端要同时改两处，还很容易出现"上游选了 A、下游实际跑 B"。

这一层把三件事分开：
1. `BackendPort` —— 后端自己声明能力、成本、可用性，不参与决策；
2. `BackendRegistry` —— 唯一的注册表，后端注册一次即可；
3. `plan()` —— **纯函数**决策：按能力匹配 + 成本从低到高 + 可用性过滤，
   产出一条 `chain`（首选 + 降级候选）与 `reasons`；不执行、不碰 IO；
4. `dispatch()` —— 只负责按 chain 试跑、失败降级、全程留痕。

成本不是"省钱优先"的拍脑袋排序，而是**零成本 → 本地 → 外部 → 付费**：
在同能力后端里先试零成本的；付费后端永远排在最后，且失败会留痕。
"""
from __future__ import annotations

import threading as _threading
from dataclasses import dataclass, field

# 能力：chat 只对话；tools 能动手；hybrid 两者都行
KIND_CHAT = "chat"
KIND_TOOLS = "tools"
KIND_HYBRID = "hybrid"
KINDS = (KIND_CHAT, KIND_TOOLS, KIND_HYBRID)

# 成本档：数字只用于排序，不代表真实金额
COST_FREE = 0       # 零 API 成本（演练 / 结构化动作 / 已登录网页）
COST_LOCAL = 1      # 本机模型（电费）
COST_EXTERNAL = 2   # 外部本地工具（DSH / WorkBuddy CLI）
COST_PAID = 3       # 按 token 计费（远端 API）
COSTS = (COST_FREE, COST_LOCAL, COST_EXTERNAL, COST_PAID)


def _cfg(name: str, default: str = "") -> str:
    """进程环境优先；没有则从工作区 .env 读取（App 启动未导出变量时兜底）。"""
    import os as _os
    import pathlib as _pl
    _v = _os.getenv(name)
    if _v:
        return _v
    try:
        _p = _pl.Path(__file__).resolve().parents[2] / ".env"
        for _line in _p.read_text(encoding="utf-8", errors="replace").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _val = _line.split("=", 1)
            if _k.strip() == name:
                return _val.strip().strip('"').strip("'")
    except Exception:  # noqa: BLE001
        pass
    return default


# ★ [SA V0.16.9] 多后端效率开关统一读 dgtf_config.yaml 的 sa 段：
#   优先级 显式 ctx > 环境变量 > 配置 > 内置默认；按 (path, mtime) 缓存。
_SA_CFG_FILE = None
_SA_CFG_CACHE = {"path": "", "mtime": -1.0, "data": {}}


def reset_sa_config_cache() -> None:
    _SA_CFG_CACHE.update({"path": "", "mtime": -1.0, "data": {}})


def sa_config(path=None) -> dict:
    """读取 SA 配置段（dict）；失败/缺段返回 {}。

    优先级：显式 path / 测试钩子 _SA_CFG_FILE（只读该文件）→ 生产默认走
    dgtf_engine.sa.params.engine_flat()（出厂 dgtf_config.yaml + 用户
    dgtf_config.user.yaml 合并）。★ [SA V0.16.13] 此前只读工厂 yaml，App
    参数面板保存到 user yaml 的 sa.* 永远不生效。
    """
    try:
        import pathlib as _pl
        if path or _SA_CFG_FILE:
            pth = _pl.Path(path if path else _SA_CFG_FILE)
            mt = pth.stat().st_mtime if pth.is_file() else -1.0
            if (_SA_CFG_CACHE.get("path") == str(pth)
                    and _SA_CFG_CACHE.get("mtime") == mt):
                return dict(_SA_CFG_CACHE.get("data") or {})
            data = {}
            if pth.is_file():
                import yaml as _yaml
                cfg = _yaml.safe_load(pth.read_text(encoding="utf-8",
                                                     errors="replace")) or {}
                sec = cfg.get("sa") if isinstance(cfg, dict) else None
                data = dict(sec) if isinstance(sec, dict) else {}
            _SA_CFG_CACHE.update({"path": str(pth), "mtime": mt, "data": data})
            return dict(data)
        # 生产路径：与 App/引擎共用唯一合并实现（factory + user）。
        from dgtf_engine.sa import params as _sp
        flat = _sp.engine_flat()
        return {str(k)[3:]: v for k, v in flat.items()
                if str(k).startswith("sa.")}
    except Exception:  # noqa: BLE001
        return {}


def _cfg_true(v) -> bool:
    if isinstance(v, bool):
        return v
    return str(v or "").strip().lower() in ("1", "true", "on", "yes")


def _flag_off(v) -> bool:
    """统一“显式关闭”判定：False / 0 / "0" / "false" / "off" / "no" / ""。

    ★ [SA V0.16.14] 此前 allow_web_fresh 等用 `is not False`、dispatch_cache
    用 `is True/is False`，来自 YAML/HTTP 的字符串 "false"、0 不能关闭开关。
    None 表示未显式设置，不算关闭。
    """
    if v is None:
        return False
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)):
        return v == 0
    return str(v).strip().lower() in ("0", "false", "off", "no", "")


def _flag_on(v, default: bool = False) -> bool:
    if v is None:
        return bool(default)
    return not _flag_off(v)


# 任务里出现这些词就认为"要动手"，不是纯对话
# 【写操作】改/删/建
WRITE_WORDS = ("写文件", "写个文件", "写一份", "追加", "写入", "写到",
               "存到", "保存到", "改文件", "修改", "重构", "删除",
               "创建", "新建", "保存到", "生成文件", "做个", "修复", "实现",
               "改成", "改为", "换成", "替换", "调整", "统一为", "保持一致",
               "对齐", "更新为", "改一下",
               "write", "edit", "delete", "refactor", "fix", "implement",
               "replace", "update")
# 【执行】命令/构建/部署
EXEC_WORDS = ("执行", "跑一下", "运行", "命令", "构建", "编译", "测试", "部署",
              "启动", "安装", "爬", "run ", "execute", "compile", "deploy",
              "build", "install", "npm ", "git ")
# 【只读探查】读文件/查代码/搜仓库 —— 也算"要动手"（需真实访问本地）
READ_WORDS = ("读取", "读一下", "查看", "看看", "找一下", "找出", "搜索", "检索",
              "列出", "列举", "统计", "数一下", "分析", "检查", "审查", "诊断",
              "这个文件", "这个目录", "项目里", "代码里", "文件里", "仓库",
              "read ", "search", "find ", "list ", "grep", "analyze", "inspect")
# 【工作区指代】提到本地路径即视为需访问文件系统
PATH_HINTS = ("dgtf_app/", "dgtf_engine/", "dgtf_super_agent/", "scripts/",
              "docs/", ".py", ".md", ".json", ".yaml", "/", "\\")
TOOL_WORDS = WRITE_WORDS + EXEC_WORDS + READ_WORDS


@dataclass
class BackendResult:
    ok: bool = False
    answer: str = ""
    progress: bool = False
    note: str = ""
    output: str = ""
    cost: int = -1   # -1 = 后端未单独结算，用后端自己的档位
    meta: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"ok": bool(self.ok), "answer": str(self.answer)[:8000],
                "progress": bool(self.progress), "note": str(self.note)[:500],
                "output": str(self.output)[:4000],
                "cost": (int(self.cost) if self.cost >= 0 else None),
                "meta": dict(self.meta or {})}


class BackendPort:
    """一个后端。只描述自己，不做全局决策。"""
    name = "base"
    kind = KIND_CHAT
    capabilities: tuple = ()
    cost = COST_FREE
    # 20261130：所有执行后端统一归属 SA；后端只是 SA 的执行身份。
    owner = "SA"
    managed_by = "sa"
    # 质量/可靠档（越大越优先）：4=底层直返API 3=底层直返CLI 2=本地/外部文本
    # 1=网页DOM(脆弱) 0=网页shadowDOM(读不到正文)。成本只在同 quality 内比。
    quality = 0

    def available(self, ctx: dict) -> tuple:
        """返回 (是否可用, 原因)。原因必须可观测，不允许静默不可用。"""
        return True, ""

    def run(self, task: str, ctx: dict, emit=None) -> BackendResult:
        raise NotImplementedError


class BackendRegistry:
    """唯一注册表。同名注册会覆盖，用于测试注入与运行时替换。"""

    def __init__(self):
        self._items: dict = {}

    def register(self, backend: BackendPort) -> BackendPort:
        name = str(getattr(backend, "name", "") or "").strip()
        if not name:
            raise ValueError("backend name required")
        if getattr(backend, "kind", KIND_CHAT) not in KINDS:
            raise ValueError("bad backend kind: %s" % getattr(backend, "kind", ""))
        self._items[name] = backend
        return backend

    def get(self, name: str):
        return self._items.get(str(name or "").strip())

    def names(self) -> list:
        return sorted(self._items)

    def all(self) -> list:
        return [self._items[k] for k in self.names()]


def needs_tools(task: str, ctx: dict = None) -> bool:
    """任务是否要动手。ctx 里的显式声明优先。

    判定顺序：显式声明 > 动作词 > 工作区路径指代。
    ★ 只读探查（读取/查看/列出/分析）也算——它们必须真实访问本地文件，
      交给纯对话模型会得到"我无法读取文件"的假成功（实测过）。
    """
    c = dict(ctx or {})
    if "needs_tools" in c:
        return bool(c.get("needs_tools"))
    text = str(task or "").lower()
    if any(w in text for w in TOOL_WORDS):
        return True
    import re as _re
    # ★ 2026-12-03：自然说法“在 tmp 下写一个 hello.txt”此前被判纯对话，
    #   结果只给 bash 片段、不执行。这里补文件动作/目标文件模式。
    if _re.search(r"(写|创建|新建|保存|存|生成|建)\s*(一?个|一份)?\s*"
                  r"[^\s，。]{0,24}\.(txt|md|py|json|csv|log|html|sh|yaml|yml)",
                  text):
        return True
    if _re.search(r"(在|到)[^\s，。]{1,30}(下|里|中)?\s*"
                  r"(写|创建|新建|保存|存|生成)", text):
        return True
    return any(h in text for h in PATH_HINTS)


def write_intent(task: str, ctx: dict = None) -> bool:
    """是否含写/执行意图（比只读更危险，需要能持久化+可回滚的后端）。"""
    c = dict(ctx or {})
    if c.get("write_intent") is not None:
        return bool(c.get("write_intent"))
    text = str(task or "").lower()
    if any(w in text for w in (WRITE_WORDS + EXEC_WORDS)):
        return True
    import re as _re
    return bool(_re.search(r"(写|创建|新建|保存|存|生成|建)\s*(一?个|一份)?\s*"
                           r"[^\s，。]{0,24}\.(txt|md|py|json|csv|log|html|sh|yaml|yml)",
                           text))


def _cost(b) -> int:
    v = getattr(b, "cost", COST_FREE)
    return int(v) if v in COSTS else COST_PAID


def _ownership_map(registry: BackendRegistry) -> dict:
    out = {}
    for b in registry.all():
        out[b.name] = {
            "owner": str(getattr(b, "owner", "SA") or "SA"),
            "managed_by": str(getattr(b, "managed_by", "sa") or "sa"),
            "identity": "SA/" + b.name,
        }
    return out


_DSH_NEED_WORDS = (
    "dsh", "deepseek harness", "harness", "隔离会话", "外部会话",
    "浏览器", "browser", "网页", "gui", "桌面", "截图", "点击",
    "输入框", "子代理", "subagent", "多步", "项目分析", "分析当前项目",
    "审视项目", "代码修复", "修复代码", "重构", "复杂任务",
)


def _dsh_required(task: str, ctx=None) -> bool:
    """只有显式或确需 DSH 能力的任务才把 DSH 放链首。"""
    c = ctx or {}
    backend = str(c.get("backend") or c.get("prefer_backend") or "").lower()
    if backend == "dsh":
        return True
    text = str(task or "").lower()
    return any(w in text for w in _DSH_NEED_WORDS)


def plan(task: str, ctx: dict, registry: BackendRegistry) -> dict:
    """纯函数：算出尝试链。不执行、不探测网络、不写文件。

    返回 {chain:[name,...], reasons:[str,...], chosen:name, unavailable:[{name,why}]}
    """
    c = dict(ctx or {})
    reasons = []
    unavailable = []
    usable = []
    from dgtf_engine.sa import backend_router as _br
    _intent_info = _br.detect_intents(task, c)
    _intents = list(_intent_info.get("intents") or [])
    _want_tools_pre = needs_tools(task, c)
    _write_pre = write_intent(task, c)
    _task_cls_pre = ("write" if _write_pre
                     else ("tool" if _want_tools_pre else "chat"))
    _blocked = set()
    if not _flag_on(c.get("ignore_circuit")):
        _blocked = _br.circuit_blocked_names(
            str(c.get("root") or "."), _task_cls_pre)
    _excluded = {str(x) for x in (c.get("exclude_backends") or [])
                 if str(x)}
    _auto_circuit = {str(x) for x in (c.get("auto_circuit_backends") or [])
                     if str(x)}
    _low_bal = bool(c.get("low_balance"))
    if _blocked:
        reasons.append("熔断期跳过：" + ",".join(sorted(_blocked)))
    if _intents:
        reasons.append("意图：" + ",".join(_intents))
    if _low_bal:
        reasons.append("低余额保护：已排除按token计费的付费后端")

    # ★ [SA V0.16.17] 先做排除/熔断/低余额/显式/dry 的纯本地短路，再做
    #   available() 探测：已排除/冷却/dry-run 的后端不应触发 HTTP 健康探测
    #   （local_llm → /props、remote → 余额、dsh → RPC、hybrid → 多探针）。
    #   显式指定也只探测目标后端，不再为其余 11 个后端付探测成本。
    want = str(c.get("backend") or "").strip()
    if want:
        b = registry.get(want)
        if b is None:
            return {"chain": [], "reasons": ["显式后端不存在：" + want],
                    "chosen": "", "unavailable": unavailable}
        why = ""
        if want in _excluded:
            why = ("auto_circuit（failing_backends）"
                   if want in _auto_circuit else "excluded_by_ctx")
        elif want in _blocked:
            why = "熔断中（backend_circuit open）"
        elif _low_bal and _cost(b) >= COST_PAID:
            why = "low_balance_paid_blocked"
        if why:
            unavailable.append({"name": want, "why": why})
            return {"chain": [], "reasons": ["显式后端不可用：%s（%s）" % (want, why)],
                    "chosen": "", "unavailable": unavailable}
        ok, why = b.available(c)
        if not ok:
            why = str(why or "不可用")
            unavailable.append({"name": want, "why": why})
            return {"chain": [], "reasons": ["显式后端不可用：%s（%s）" % (want, why)],
                    "chosen": "", "unavailable": unavailable}
        # ★ [SA V0.16.14] 显式指定也不能绕过带图硬约束：不支持 vision 的
        #   local_llm/remote 等会“看不见图却照样答”，属于假成功。
        if c.get("images") and "vision" not in (
                getattr(b, "capabilities", ()) or ()):
            return {"chain": [],
                    "reasons": reasons + ["显式后端不支持视觉：" + want],
                    "chosen": "", "unavailable": unavailable}
        reasons.append("显式指定：" + want)
        return {"chain": [want], "reasons": reasons, "chosen": want,
                "unavailable": unavailable,
                "ownership": _ownership_map(registry)}

    if c.get("dry_run") and registry.get("dry") is not None:
        reasons.append("演练模式：只跑 dry，不碰真实后端")
        return {"chain": ["dry"], "reasons": reasons, "chosen": "dry",
                "unavailable": unavailable,
                "ownership": _ownership_map(registry)}

    for b in registry.all():
        if b.name in _excluded:
            unavailable.append({
                "name": b.name,
                "why": ("auto_circuit（failing_backends）"
                        if b.name in _auto_circuit else "excluded_by_ctx")})
            continue
        if b.name in _blocked:
            unavailable.append({"name": b.name,
                                "why": "熔断中（backend_circuit open）"})
            continue
        if _low_bal and _cost(b) >= COST_PAID:
            unavailable.append({"name": b.name,
                                "why": "low_balance_paid_blocked"})
            continue
        ok, why = b.available(c)
        if ok:
            usable.append(b)
        else:
            unavailable.append({"name": b.name, "why": str(why or "不可用")})

    # ★ 多模态硬约束：带图时只有声明 vision 的后端能接。
    #   否则降级到纯文本后端会「看不见图却照样给答案」= 假成功。
    if c.get("images"):
        vis = [b for b in usable if "vision" in (getattr(b, "capabilities", ()) or ())]
        _drop = [b.name for b in usable if b not in vis]
        if _drop:
            reasons.append("带图：已排除不支持视觉的后端 " + ",".join(_drop))
        if not vis:
            return {"chain": [], "reasons": reasons + ["没有支持视觉的可用后端"],
                    "chosen": "", "unavailable": unavailable}
        primary = sorted(vis, key=lambda b: (-int(getattr(b, "quality", 0) or 0),
                                             _cost(b), b.name))
        chain = [b.name for b in primary]
        reasons.append("视觉链：" + ",".join(chain))
        return {"chain": chain, "reasons": reasons,
                "chosen": chain[0] if chain else "", "unavailable": unavailable,
                "ownership": _ownership_map(registry)}

    want_tools = needs_tools(task, c)
    reasons.append("任务类型：" + ("工具/任务" if want_tools else "对话"))
    # ★ 2026-12-03：mission 是本地巡检/自主任务后端，不是聊天模型。
    #   纯对话时它靠 local_first 加分抢到链首，会把“你好”回答成巡检报告。
    if not want_tools:
        _mission_words = ("巡检", "状态", "体检", "自主", "任务", "目标",
                          "待办", "检查", "mission", "运行情况", "运行状态")
        _qt = str(task or "").lower()
        if not any(w in _qt for w in _mission_words):
            _drop = [b.name for b in usable if b.name in ("mission",)]
            if _drop:
                usable = [b for b in usable
                          if b.name not in ("mission",)]
                reasons.append("纯对话：排除本地巡检/本地模型后端：" +
                               ",".join(_drop))
        # 个人/上下文问题不能交给联网检索：web 后端看不到会话历史，
        # 会把“我叫什么名字”答成网上同名文章的证据。
        # ★ [SA V0.16.12] 与 detect_intents 共用 is_context_question：只认
        #   自指/回指句式，不再因裸“我”把“帮我查天气”误判成个人上下文。
        _ctx_q = (not _intent_info.get("explicit")
                  and _br.is_context_question(_qt))
        if _ctx_q:
            _web_drop = [b.name for b in usable
                         if b.name in ("deepseek_web", "workbuddy_web")]
            if _web_drop:
                usable = [b for b in usable
                          if b.name not in ("deepseek_web", "workbuddy_web")]
                reasons.append("上下文问题：排除 web 检索后端：" +
                               ",".join(_web_drop))
    primary_kinds = (KIND_TOOLS, KIND_HYBRID) if want_tools else (KIND_CHAT, KIND_HYBRID)
    backup_kinds = (KIND_CHAT, KIND_HYBRID) if want_tools else (KIND_TOOLS, KIND_HYBRID)

    # ★ 动态最优：预算模式 × 时段。
    #   frugal  = 能用免费/本地就不花钱（成本优先）
    #   balanced= 质量与成本平衡（默认，remote 居首）
    #   premium = 质量优先（复杂/关键任务，可接受更贵）
    _mode = str(c.get("budget_mode")
                or _cfg("DGTF_BUDGET_MODE", "")
                or "").strip().lower()
    if _mode not in ("frugal", "balanced", "premium", "local_first",
                     "local_only"):
        _mode = "balanced"
    # 本地权重：local_first 下把本地动作/引擎/任务/本地模型整体提前；
    # 显式云端/远程后端不受影响（build_plan 前面的 prefer/显式分支优先）。
    _local_bonus = 0.0
    if _mode == "local_first":
        try:
            _local_bonus = float(c.get("local_bonus")
                                 or _cfg("DGTF_LOCAL_BONUS", "2.0"))
        except (TypeError, ValueError):
            _local_bonus = 2.0
    _LOCAL_NAMES = ("actions", "planned_actions", "engine", "mission",
                    "local_llm")
    _BONUS_NAME = {"actions": 4.0, "planned_actions": 4.0,
                   "engine": 2.0, "mission": 2.0,
                   "local_hybrid": 2.0, "local_llm": 2.0}
    _offpeak = None
    try:
        from dgtf_engine.sa.official_tools import is_offpeak as _is_off
        _offpeak = bool(_is_off())
    except Exception:
        _offpeak = None
    reasons.append("预算模式：%s%s" % (
        _mode, ("（半价时段）" if _offpeak else ("（高峰时段）" if _offpeak is False else ""))))

    # 调用方可声明首选后端（同成本档下按字母序会埋没"用户明确要用的"后端）。
    # 这里只把首选提到链首，不改变能力匹配与降级语义。
    preferred = str(c.get("prefer_backend") or "").strip()
    if (_mode == "local_first" and preferred
            and preferred not in (_LOCAL_NAMES + ("local_hybrid",))):
        reasons.append("local_first：忽略非本地首选后端 " + preferred)
        preferred = ""

    # ★ [SA V0.16.3] 统计健康位：仅做同档 tie-break，不推翻 quality/cost/首选。
    _bstats = {}
    try:
        _bstats = _br.backend_stats(str(c.get("root") or "."),
                                    task_cls=_task_cls_pre)
    except Exception:  # noqa: BLE001
        _bstats = {}

    def _health(name):
        row = _bstats.get(str(name) or "") or {}
        n = int(row.get("n") or 0)
        if n < 3:
            return (1, 0.0)
        okr = float(row.get("ok_rate") or 0)
        rank = 0 if okr >= 0.8 else (2 if okr < 0.5 else 1)
        return (rank, round(float(row.get("avg_ms") or 0), 1))

    def _order(b):
        # 首选后端最前；其余按模式加权：frugal 重成本、premium 重质量。
        q = int(getattr(b, "quality", 0) or 0)
        cost = _cost(b)
        _h = _health(b.name)
        if _mode == "frugal":
            # ★ 2026-11-17 用户要求：**本地降为兜底**。
            #   原来 frugal 只看成本，会把 quality<=2 的本地路径（mission / local）
            #   顶到链首 —— 但本机只有 Qwen2.5-0.5B，它只能做自检/路由这类判断，
            #   拿去答真实任务会给出「看起来完成了其实是垃圾」的答案，
            #   比不答更糟。这里让质量档先于成本：quality>2 的优先，
            #   本地只在前者全部不可用时才被选中。
            # 按**名字**判本地（不能按 quality：mission 与 dsh 同为 2，
            # 只比 quality 会让 mission 靠成本优势排到 dsh 前面）。
            _low = 1 if b.name in ("mission",) else 0
            score = (_low, 0 if b.name == preferred else 1, cost, -q, _h, b.name)
        elif _mode == "premium":
            # 质量降序优先，同质量再比成本；本地同样垫底
            _low = 1 if b.name in ("mission",) else 0
            score = (_low, 0 if b.name == preferred else 1, -q, cost, _h, b.name)
        elif _mode in ("local_first", "local_only"):
            # 本地优先/仅本地：本地动作/引擎/任务/本地模型加权。
            # local_only 在链组装阶段再做过滤，这里共用权重。
            _bonus = _BONUS_NAME.get(b.name, 0.0) * _local_bonus
            if b.name == "local_hybrid" and want_tools:
                _bonus = 0.0  # 纯本地 chat 后端不抢工具任务
            score = (0 if b.name == preferred else 1, -(q + _bonus),
                     cost, _h, b.name)
        else:
            # balanced：本地垫底 —— 本机只有 0.5B，任何模式下都不该抢在
            # 能真正执行的执行器前面。
            _low = 1 if b.name in ("mission",) else 0
            score = (_low, 0 if b.name == preferred else 1, -q, cost, _h, b.name)
        return score

    def _tool_rank(b):
        caps = set(getattr(b, "capabilities", ()) or ())
        if b.kind == KIND_TOOLS or "tools" in caps:
            return 0
        return 1

    def _primary_key(b):
        return ((_tool_rank(b) if want_tools else 0), _order(b))

    primary = sorted([b for b in usable if b.kind in primary_kinds],
                     key=_primary_key)
    backup = sorted([b for b in usable if b.kind in backup_kinds], key=_order)
    if preferred:
        reasons.append("首选后端：" + preferred)
    # ★ 2026-11-17：本地（mission/local）**在合并阶段也要垫底**。
    #   只靠 `_order()` 的 _low 位不够 —— 那只管 primary/backup **各自内部**的排序，
    #   合并后 mission(HYBRID→primary) 仍会排在 workbuddy_chat(CHAT→backup) 前面，
    #   而后者质量是 4、前者只有 2。这里把本地单独拎到最后追加。
    _LOW = ("mission",)
    # ★ 2026-11-17 用户提醒「DeepSeek 网页版也是免费的」：
    #   frugal 是**省钱模式**，应该愿意接受"能力不完美但零成本"的后端。
    #   原来 chain 恒按 primary + backup 合并（工具任务优先 KIND_TOOLS/HYBRID），
    #   于是 `deepseek_web`（COST_FREE，但 kind=CHAT）永远排在付费后端后面，
    #   frugal 也就省不下钱。这里在 frugal 下**按纯成本重排** primary+backup。
    if _mode == "local_only":
        _LOCAL_ONLY = ("actions", "planned_actions", "engine", "mission",
                       "local_hybrid", "local_llm")
        chain = []
        for b in sorted(primary + backup, key=_order):
            if b.name == "local_hybrid" and want_tools:
                continue
            if b.name in _LOCAL_ONLY and b.name not in chain:
                chain.append(b.name)
        reasons.append("local_only：仅本地后端 " + ",".join(chain))
    elif _mode == "local_first":
        # 先 primary（能力匹配）再 backup（降级）；否则工具任务会被
        # backup 里的本地 chat 抢先，出现「只会说话却去执行」的假成功。
        chain = []
        for b in sorted(primary, key=_primary_key):
            if b.name == "local_hybrid" and want_tools:
                continue
            if b.name not in chain:
                chain.append(b.name)
        for b in sorted(backup, key=_order):
            if b.name == "local_hybrid" and want_tools:
                continue
            if b.name not in chain:
                chain.append(b.name)
    elif _mode == "frugal":
        # 注意：KIND_HYBRID 会同时落进 primary 和 backup，
        # 直接用列表推导会产生重复项（实测 `dsh → dsh`），必须去重。
        chain = []
        for b in sorted(primary + backup, key=_order):
            if b.name in _LOW or b.name in chain:
                continue
            chain.append(b.name)
        for b in sorted(primary + backup, key=_order):
            if b.name in _LOW and b.name not in chain:
                chain.append(b.name)
    else:
        chain = []
        for b in primary + backup:
            if b.name in _LOW:
                continue
            if b.name not in chain:
                chain.append(b.name)
        for b in primary + backup:
            if b.name in _LOW and b.name not in chain:
                chain.append(b.name)
    # ★ 20261130 用户修正：不要所有任务都交给 DSH。
    #   简单本地动作（文件/命令/状态/测试）优先 actions/engine/mission；
    #   只有显式 DSH、浏览器/GUI、复杂代理/项目分析/代码修复等才把 DSH 提前。
    #   DSH 仍是兜底执行器，但不再无条件抢占所有动手任务。
    _must_act = bool(want_tools or write_intent(task, c))
    _dsh_need = _dsh_required(task, c)
    if _must_act and _dsh_need and "dsh" in chain and chain[0] != "dsh":
        chain = ["dsh"] + [x for x in chain if x != "dsh"]
        reasons.append("DSH 适配任务：隔离执行优先")
    elif _must_act and not _dsh_need:
        # 只有真正能动手的本地执行器可以插到工具任务链首；
        # mission/local_hybrid 是本地对话/确定性后端，不声明 tools 能力，
        # 插队会让「工具任务」落到只会说话的后端（假成功）。
        _local_front = [x for x in ("actions", "planned_actions", "engine")
                        if x in chain]
        if _local_front:
            _seen = set()
            chain = [x for x in (_local_front + chain) if not (
                x in _seen or _seen.add(x))]
            reasons.append("本地动手任务：本地执行器优先，DSH 兜底")
    # ★ M2：研究型/显式引擎任务优先 Meta-DGTF 引擎（任务与产物统一走引擎）。
    _need_name = str((ctx or {}).get("need") or "")
    _engine_ask = any(k in str(task or "") for k in
                      ("用引擎", "引擎跑", "跑引擎", "引擎研究"))
    if "engine" in chain and (_need_name == "research" or _engine_ask):
        if chain[0] != "engine":
            chain = ["engine"] + [x for x in chain if x != "engine"]
            reasons.append("M2：研究/引擎任务 → Meta-DGTF 引擎优先")
    # ★ [SA V0.16.0] 意图路由：
    #   1) 实时/联网问题且非代码/非上下文题 → 免费网页后端优先，避免本地
    #      35B 无新鲜信息还硬答；
    #   2) 巡检/状态任务且非动手任务 → mission 优先，别让聊天模型写巡检报告。
    # ★ [SA V0.16.12] “搜索一下新闻”会带工具词，但语义是实时联网题：
    #   detect_intents 已排除代码/上下文题，这里不再用 _want_tools_pre 二次否决。
    #   写操作仍绝不路由网页；隐私硬约束由 _intents/_ctx_q 控制。
    if ("web_fresh" in _intents and not _write_pre
            and not _flag_off(c.get("allow_web_fresh"))):
        _web_front = [x for x in _br.WEB_NAMES if x in chain]
        if _web_front and chain and chain[0] not in _web_front:
            chain = _web_front + [x for x in chain if x not in _web_front]
            reasons.append("实时信息：网页后端优先 " + ",".join(_web_front))
    if ("status" in _intents and "mission" in chain and not _want_tools_pre
            and not _flag_off(c.get("allow_status_route"))):
        if chain[0] != "mission":
            chain = ["mission"] + [x for x in chain if x != "mission"]
            reasons.append("状态/巡检：mission 优先")
    # ★ [SA V0.16.12] research / desktop_agent 意图真正接入 plan：
    #   此前只有 web_fresh/status 两个分支消费 _intents，INTENT_MATRIX 闲置；
    #   “深度研究一下…”和“用浏览器打开网页并截图”会落到 remote。
    if ("research" in _intents and "engine" in chain
            and not _flag_off(c.get("allow_research_route"))):
        if chain[0] != "engine":
            chain = ["engine"] + [x for x in chain if x != "engine"]
            reasons.append("研究意图：engine 优先")
    if ("desktop_agent" in _intents and "dsh" in chain
            and not _flag_off(c.get("allow_desktop_route"))):
        _desk_action = any(w in str(task or "").lower() for w in (
            "打开", "访问", "截图", "点击", "输入", "填写", "登录", "下载",
            "抓取", "爬取", "爬", "操作", "控制", "自动化", "浏览网页",
            "上网", "截屏", "录屏", "浏览一下"))
        _desk_question = any(w in str(task or "").lower() for w in (
            "怎么", "如何", "为什么", "是什么", "区别", "原理", "教程"))
        if _desk_action and not _desk_question and chain[0] != "dsh":
            chain = ["dsh"] + [x for x in chain if x != "dsh"]
            reasons.append("桌面/浏览器操作：DSH 优先")
    _ownership = _ownership_map(registry)
    if primary:
        reasons.append("首选：" + ",".join(b.name for b in primary))
    if backup:
        reasons.append("降级候选：" + ",".join(b.name for b in backup))
    if not chain:
        reasons.append("没有可用后端")
    return {"chain": chain, "reasons": reasons,
            "chosen": chain[0] if chain else "", "unavailable": unavailable,
            "ownership": _ownership, "intents": _intents,
            "task_class": _task_cls_pre}


def timeline(events) -> list:
    """把 emit 事件规范化成会话视图可直接渲染的 [{type,text,ok}]。

    这是"输出层"：后端内部事件名可能变，但前端只认这里的稳定结构。
    不认识的事件按通用条目渲染，不丢信息。
    """
    out = []
    for e in (events or []):
        if not isinstance(e, dict):
            continue
        t = str(e.get("type") or "event")
        ok = None if e.get("ok") is None else bool(e.get("ok"))
        if t == "dispatch_plan":
            chain = " → ".join(str(x) for x in (e.get("chain") or [])) or "(空)"
            why = "；".join(str(x) for x in (e.get("reasons") or []))[:200]
            text = "调度链：" + chain + ("（" + why + "）" if why else "")
            ok = True
        elif t == "dispatch_attempt":
            note = str(e.get("note") or "")[:140]
            text = "尝试 " + str(e.get("backend") or "?") +                    (" ✓" if ok else " ✗") + ("：" + note if note else "")
        elif t == "dispatch_cache_hit":
            text = "调度缓存命中：" + str(e.get("backend") or "?")
            ok = True
        elif t in ("action", "plan_action"):
            note = str(e.get("note") or "")[:140]
            text = "动作 " + str(e.get("op") or
                                (e.get("action") or {}).get("op") or "?") + \
                   (" ✓" if ok else " ✗") + ("：" + note if note else "")
        elif t == "plan":
            ops = e.get("ops") or []
            text = "规划产出 " + str(e.get("count") or 0) + " 条动作" + \
                   ("：" + "、".join(str(x) for x in ops) if ops else "")
            ok = True
        elif t == "plan_reject":
            text = "规划动作被拒：" + str(e.get("why") or "")[:160]
            ok = False
        elif t in ("deepseek_web", "workbuddy_web"):
            stage = str(e.get("stage") or "")
            label = "DeepSeek" if t == "deepseek_web" else "WorkBuddy"
            text = label + " 网页版：" + stage + \
                   ("（%s 字符）" % e.get("chars") if e.get("chars") else "")
            ok = True
        # ── 执行器（autonomous）事件：让「执行过程」显示真实步骤而非裸类型名 ──
        elif t == "start":
            text = "开始执行：" + str(e.get("task") or "")[:90]
            ok = True
        elif t == "phase":
            _ph = str(e.get("phase") or "")
            _st = str(e.get("status") or "")
            _ti = str(e.get("title") or "")
            text = "阶段 %s %s%s" % (_ph, _st, ("：" + _ti) if _ti else "")
            ok = True if _st in ("start", "done") else None
        elif t == "tool_call":
            _tool = str(e.get("tool") or "?")
            _args = e.get("args") or e.get("input") or {}
            _brief = ""
            if isinstance(_args, dict):
                for _k in ("path", "file", "command", "pattern", "query", "goal"):
                    if _args.get(_k):
                        _brief = str(_args[_k])[:80]
                        break
                if not _brief and _args:
                    _brief = str(_args)[:60]
            text = "工具 %s%s" % (_tool, ("：" + _brief) if _brief else "")
        elif t == "tool_result":
            _tool = str(e.get("tool") or "?")
            _res = str(e.get("result") or e.get("output") or "")[:100]
            text = "结果 %s%s%s" % (_tool, (" ✓" if ok else (" ✗" if ok is False else "")),
                                   ("：" + _res) if _res else "")
        elif t == "text":
            text = "思考：" + str(e.get("text") or "")[:160]
            ok = True
        elif t == "error":
            text = "错误：" + str(e.get("error") or "")[:160]
            ok = False
        elif t == "retry":
            text = "重试阶段 %s" % str(e.get("phase") or "")
        elif t == "delegate":
            text = "委派 %s：%s" % (str(e.get("phase") or ""),
                                   str(e.get("task") or "")[:80])
        # ── DGTF 完整架构事件：层/审计/发布/验收/外部验证 ──
        elif t == "arch_layer":
            st = str(e.get("status") or "")
            text = "架构层 %s %s" % (
                str(e.get("layer") or "?"),
                ("✓" if st in ("executed", "legacy") else
                 ("✗" if st == "error" else "·")))
            if e.get("title"):
                text += " " + str(e.get("title"))
            if e.get("summary"):
                text += "：" + str(e.get("summary"))[:120]
            if e.get("reason"):
                text += "（" + str(e.get("reason"))[:80] + "）"
            ok = st in ("executed", "legacy")
        elif t == "arch_audit":
            text = "审计 %s %s %s" % (
                str(e.get("title") or e.get("stage") or "?"),
                str(e.get("status") or ""),
                "%s/%s" % (e.get("passed") or 0, e.get("checks") or 0))
            ok = str(e.get("status") or "") != "fail"
        elif t == "arch_publish":
            text = "发布 %s%s" % (
                "✓" if e.get("published") else "✗（阻断）",
                ("：" + str(e.get("dir") or "")) if e.get("dir") else "")
            ok = bool(e.get("published"))
        elif t == "arch_accept":
            text = "验收 " + str(e.get("status") or "")
            ok = str(e.get("status") or "") not in ("fail", "blocked")
        elif t == "arch_external":
            text = "外部验证 " + str(e.get("status") or "")
            ok = None
        elif t == "arch_legacy":
            text = "旧链补架构信封：" + str(e.get("mode") or e.get("run_id") or "")
            ok = None
        else:
            text = str(e.get("text") or e.get("note") or t)[:160]
        out.append({"type": t, "text": str(text)[:300],
                    "ok": (None if ok is None else bool(ok))})
    # 规划/审计/发布事件优先保留，其余取最近 120 条；保持原时间顺序。
    if len(out) <= 120:
        return out
    arch_idx = [i for i, x in enumerate(out)
                if str(x.get("type") or "").startswith("arch_")]
    rest_idx = [i for i, x in enumerate(out) if i not in set(arch_idx)]
    keep = set(arch_idx + rest_idx[-max(0, 120 - len(arch_idx)):])
    return [x for i, x in enumerate(out) if i in keep]


_NEG_CACHE = {}
_NEG_SKIP_NAMES = ("actions", "planned_actions", "dry")
_NEG_CACHE_MAX = 4096


def reset_negative_cache() -> None:
    """清空进程内负缓存（测试/运维用）。"""
    _NEG_CACHE.clear()


def _neg_prune(now=None) -> None:
    """有界负缓存：清过期键；仍超上限时按最早到期淘汰。"""
    try:
        import time as _t
        ts = float(now if now is not None else _t.time())
        for k in [k for k, v in _NEG_CACHE.items()
                  if float(v or 0) <= ts]:
            _NEG_CACHE.pop(k, None)
        _max = max(1, int(_NEG_CACHE_MAX))
        if len(_NEG_CACHE) > _max:
            overflow = len(_NEG_CACHE) - _max
            for k, _v in sorted(_NEG_CACHE.items(),
                                key=lambda kv: float(kv[1] or 0)
                                )[:overflow]:
                _NEG_CACHE.pop(k, None)
    except Exception:  # noqa: BLE001
        pass


def _neg_key(root, name, cls, task=""):
    try:
        import hashlib as _h
        tk = _h.sha1(str(task or "").encode("utf-8")).hexdigest()[:12]
    except Exception:  # noqa: BLE001
        tk = ""
    return (str(root or "."), str(name or ""), str(cls or ""), tk)


def negative_blocked(root, name, cls, now=None, task="") -> bool:
    if str(name or "") in _NEG_SKIP_NAMES:
        return False
    try:
        import time as _t
        ts = float(now if now is not None else _t.time())
        exp = float(_NEG_CACHE.get(_neg_key(root, name, cls, task)) or 0)
        if exp and ts < exp:
            return True
        if exp:
            _NEG_CACHE.pop(_neg_key(root, name, cls, task), None)
    except Exception:  # noqa: BLE001
        pass
    return False


def _neg_fail(root, name, cls, ttl_s, task=""):
    if str(name or "") in _NEG_SKIP_NAMES:
        return
    try:
        ttl = float(ttl_s or 0)
        if ttl <= 0:
            return
        import time as _t
        _now = float(_t.time())
        _NEG_CACHE[_neg_key(root, name, cls, task)] = (
            _now + max(0.001, ttl))
        _neg_prune(_now)
    except Exception:  # noqa: BLE001
        pass


def _neg_ok(root, name, cls, task=""):
    _NEG_CACHE.pop(_neg_key(root, name, cls, task), None)


# ★ [SA V0.16.15] workbuddy_web 不参与对冲：它可能只返回 reply_unreadable
#   占位（shadow DOM 读不到正文），对冲早返回会绕过 relay，把提示语当答案。
#   它仍在普通链里，由正常路径走 relay 取真实答案。
_HEDGE_SAFE = ("local_llm", "remote", "workbuddy_chat",
               "deepseek_web", "local_hybrid")


def _hedge_after_s(ctx) -> float:
    raw = (ctx or {}).get("hedge_after_ms")
    if raw in (None, ""):
        raw = __import__("os").environ.get("DGTF_SA_HEDGE_MS", "")
    if raw in (None, ""):
        raw = sa_config().get("hedge_after_ms", 0)
    try:
        return max(0.0, float(raw or 0) / 1000.0)
    except (TypeError, ValueError):
        return 0.0


def _hedge_race(b1, b2, task, ctx, emit, hedge_s, to1, to2):
    """延迟对冲竞速：主后端 hedge_s 内未回则并发启动 partner，先成功者胜。

    返回 {winner: 1|2|0, partner_started: bool, outcomes: {1:o, 2:o}}
    outcome = {result: BackendResult, ms: int, timeout: bool}
    """
    import queue as _q
    import threading as _th
    import time as _tm
    _qbox = _q.Queue()
    start = _tm.time()
    outcomes = {}

    def _spawn(b, tag):
        def _call():
            t0 = _tm.time()
            try:
                r = b.run(task, ctx, emit=emit)
                _qbox.put((tag, r, None, int((_tm.time() - t0) * 1000)))
            except BaseException as exc:  # noqa: BLE001
                _qbox.put((tag, None, exc, int((_tm.time() - t0) * 1000)))
        th = _th.Thread(target=_call, daemon=True,
                        name="hedge-" + str(getattr(b, "name", "?")))
        th.start()
        return th

    def _take(item):
        tag, r, err, ms = item
        if err is not None or r is None:
            note = ("%s: %s" % (type(err).__name__, str(err)[:200])
                    if err is not None else "empty_result")
            rr = BackendResult(False, note=note)
        elif not isinstance(r, BackendResult):
            d = r if isinstance(r, dict) else {}
            rr = BackendResult(ok=bool(d.get("ok")),
                               answer=str(d.get("answer") or ""),
                               note=str(d.get("note") or ""))
        else:
            rr = r
        outcomes[tag] = {"result": rr, "ms": int(ms), "timeout": False}

    _spawn(b1, 1)
    try:
        _take(_qbox.get(timeout=max(0.01, float(hedge_s))))
    except _q.Empty:
        pass
    partner_started = False
    if 1 not in outcomes:
        _spawn(b2, 2)
        partner_started = True
    dead1 = start + float(to1)
    dead2 = (start + float(hedge_s) + float(to2)) if partner_started else 0.0
    while True:
        while True:
            try:
                _take(_qbox.get_nowait())
            except _q.Empty:
                break
        for tag in (1, 2):
            o = outcomes.get(tag)
            if o and o.get("result") and o["result"].ok:
                return {"winner": tag, "partner_started": partner_started,
                        "outcomes": outcomes}
        now = _tm.time()
        if 1 not in outcomes and now >= dead1:
            outcomes[1] = {"result": BackendResult(
                False, note="backend_timeout: %.1fs" % float(to1)),
                "ms": int((now - start) * 1000), "timeout": True}
        if (partner_started and 2 not in outcomes and now >= dead2):
            outcomes[2] = {"result": BackendResult(
                False, note="backend_timeout: %.1fs" % float(to2)),
                "ms": int((now - start - float(hedge_s)) * 1000),
                "timeout": True}
        tags = (1, 2) if partner_started else (1,)
        if all(t in outcomes for t in tags):
            return {"winner": 0, "partner_started": partner_started,
                    "outcomes": outcomes}
        waits = []
        if 1 not in outcomes:
            waits.append(max(0.01, dead1 - now))
        if partner_started and 2 not in outcomes:
            waits.append(max(0.01, dead2 - now))
        try:
            _take(_qbox.get(timeout=min(0.05, min(waits))))
        except _q.Empty:
            pass


def _run_backend_with_timeout(b, task: str, ctx: dict, emit, timeout_s: float):
    """Run one backend with a hard timeout; keep chain alive on a stuck backend."""
    import queue as _q
    import threading as _th
    _box = _q.Queue(maxsize=1)

    def _call():
        try:
            _box.put((b.run(task, ctx, emit=emit), None))
        except BaseException as _exc:  # noqa: BLE001
            _box.put((None, _exc))

    th = _th.Thread(target=_call, daemon=True,
                    name="backend-" + str(getattr(b, "name", "?")))
    th.start()
    th.join(max(0.05, float(timeout_s)))
    if th.is_alive():
        return None, "backend_timeout: %.1fs" % float(timeout_s)
    res, err = _box.get_nowait()
    if err is not None:
        raise err
    return res, ""


# ★ [SA V0.16.7] L6 审计回流：只统计真实跑过的尝试，跳过占位行
_SKIP_STAT_NOTES = ("negative_cache_open", "circuit_open",
                    "backend_not_found", "hedged_out")


def _with_l6_accounting(meta, rec_stats: bool, rec_fb: bool) -> dict:
    """把「本次 dispatch 已接管 L6 回流」的标记带进结果 meta。

    arch 路径（trace_arch / FeedbackMemory.record_arch）看到该标记后只记
    运行级汇总，不再把计划内/胜出后端重复计为真实尝试。
    """
    out = dict(meta or {})
    out["l6_accounting"] = {"stats": bool(rec_stats),
                            "feedback": bool(rec_fb)}
    return out


def _record_backend_stat(root: str, cls: str, name: str, ok: bool,
                         ms) -> None:
    """把一次真实 dispatch 尝试写入 ActionStats，口径与 arch 路径一致。"""
    try:
        from dgtf_engine.sa.arch.action_runtime import ActionStats
        c = str(cls or "chat")
        lat = float(ms or 0.0)
        ActionStats(root).record_many([
            ("backend", str(name), bool(ok), lat),
            ("backend_class", "%s|%s" % (str(name), c), bool(ok), lat),
        ])
    except Exception:  # noqa: BLE001
        pass


def _record_feedback_episode(root: str, task: str, ctx: dict, name: str,
                             ok: bool, ms, task_cls: str = "") -> None:
    """dispatch 真实尝试回流 FeedbackMemory：episode + backend Q 表。

    task_class 用 feedback_memory 的 _task_class（与 prefer_backend/backend_scores
    同口径）；★ [SA V0.16.13] ctx 未带 capability_class 时按 dispatch 的
    task_cls 映射 answer/tools（此前落空 cap="qa"），与 arch decision/
    sa_core.prefer_backend 的 answer/tools 对齐。reward 二值（1.0 / 0.0）。
    """
    try:
        from dgtf_engine.sa.feedback_memory import FeedbackMemory, _task_class
        c = dict(ctx or {})
        cap = str(c.get("capability_class") or "")
        if not cap:
            cap = {"chat": "answer", "tool": "tools",
                   "write": "tools"}.get(
                       str(task_cls or c.get("task_class") or "chat"),
                       "answer")
        cls = _task_class(str(task or ""), cap)
        fm = FeedbackMemory(root)
        r = 1.0 if ok else 0.0
        fm.add_episode({
            "task": str(task or "")[:2000], "task_class": cls,
            "capability": cap, "mode": "dispatch",
            "backend": str(name), "engine": "backend_dispatch",
            "status": "pass" if ok else "fail", "ok": bool(ok),
            "quality": 1.0 if ok else 0.0, "reward": r,
            "ms": int(ms or 0), "summary": "",
            "lesson": "dispatch 成功" if ok else "dispatch 失败",
            "reward_hacking": [], "run_id": "",
        })
        fm.update_backend_q(cls, cap, str(name), r)
    except Exception:  # noqa: BLE001
        pass


_CIRCUIT_MIN_N = 4


def _maybe_refresh_circuit(root: str, cls: str, name: str) -> None:
    """某后端失败且统计样本足够时刷新熔断台账（failing_backends 写 circuit）。

    只有达到最小样本（n>=4）才触发，避免首次失败就重写 circuit 文件；
    是否真的开路仍由 failing_backends 按成功率判定。
    """
    try:
        from dgtf_engine.sa import backend_router as _br
        st = (_br.backend_stats(root).get(str(name)) or {})
        if int(st.get("n") or 0) < _CIRCUIT_MIN_N:
            return
        from dgtf_engine.sa.arch.action_runtime import failing_backends
        failing_backends(root, min_n=_CIRCUIT_MIN_N, max_success=0.35,
                         task_cls=str(cls or ""))
    except Exception:  # noqa: BLE001
        pass


def _dispatch_uncached(task: str, ctx: dict = None,
                        registry: BackendRegistry = None,
                        emit=None, planned: dict = None) -> dict:
    """按 plan 的链逐个试跑；成功即止，失败降级；全程留痕。

    planned 由架构层 oracle 传入，避免同一 run 重复调用 available()/plan()。
    """
    emit = emit or (lambda ev: None)
    reg = registry or BackendRegistry()
    p = dict(planned) if isinstance(planned, dict) and planned.get("chain") is not None else plan(task, ctx or {}, reg)
    p.setdefault("chain", [])
    p.setdefault("reasons", [])
    p.setdefault("unavailable", [])
    p.setdefault("chosen", (p["chain"] or [""])[0] if p["chain"] else "")
    emit({"type": "dispatch_plan", "chain": p["chain"],
          "reasons": p["reasons"], "unavailable": p["unavailable"]})
    if not p["chain"]:
        return {"ok": False, "answer": "", "backend": "",
                "owner": "SA", "managed_by": "sa",
                "stop_reason": "no_backend", "plan": p, "attempts": []}
    attempts = []
    # ★ [SA V0.16.1] 自适应超时 + 熔断兜底：
    #   - 每个后端按历史延迟取超时（stats n>=3 ⇒ 3×avg，夹 10~180s）；
    #   - 即使调用方传了 planned 链，冷却期内的后端也不执行（除非 ignore_circuit）。
    from dgtf_engine.sa import backend_router as _br
    _droot = str((ctx or {}).get("root") or ".")
    _dcls = str((ctx or {}).get("task_class") or p.get("task_class") or "")
    _dstats = _br.backend_stats(_droot, task_cls=_dcls)
    _dblocked = set()
    if not _flag_on((ctx or {}).get("ignore_circuit")):
        _dblocked = _br.circuit_blocked_names(_droot, _dcls)
    try:
        _nraw = (ctx or {}).get("negative_ttl_s")
        if _nraw in (None, ""):
            _nraw = __import__("os").environ.get("DGTF_SA_NEGATIVE_TTL", "")
        if _nraw in (None, ""):
            _nraw = sa_config().get("negative_ttl_s", 20.0)
        # ★ [SA V0.16.14] 0 在 ctx/env/配置统一表示“关闭负缓存”（原 ctx/config
        #   0 被 or 20.0 静默改成 20s，env 0 又变 1s）。
        _neg_ttl = max(0.0, float(20.0 if _nraw is None else _nraw))
    except (TypeError, ValueError):
        _neg_ttl = 20.0
    _neg_on = _neg_ttl > 0 and not _flag_on(
        (ctx or {}).get("ignore_negative_cache"))
    # ★ [SA V0.16.7] L6 审计回流：dispatch 真实尝试写 ActionStats
    #   显式 record_stats=True/False 优先；否则 ctx 显式带 root 且非 dry_run 才写，
    #   避免无 root 的临时调用把统计写进默认工作区。
    _rec_flag = (ctx or {}).get("record_stats")
    _root_ok = (bool((ctx or {}).get("root"))
                and not (ctx or {}).get("dry_run"))
    if _rec_flag is None:
        _rec_stats = (_root_ok
                      and _cfg_true(sa_config().get("record_stats", True)))
    else:
        _rec_stats = _flag_on(_rec_flag)
    if _rec_stats and not _dcls:
        try:
            from dgtf_engine.sa.arch.action_runtime import task_class as _tc
            _dcls = _tc(task)
        except Exception:  # noqa: BLE001
            _dcls = "chat"
    # ★ [SA V0.16.8] dispatch 尝试回流 FeedbackMemory（episode + backend Q）；
    #   缺省跟随 record_stats，可用 ctx record_feedback=False/True 单独关开。
    _fb_flag = (ctx or {}).get("record_feedback")
    _cfg_fb = sa_config().get("record_feedback")
    if _fb_flag is not None:
        _rec_fb = _flag_on(_fb_flag)
    elif not _root_ok:
        _rec_fb = False
    elif _cfg_fb is None:
        _rec_fb = _rec_stats
    else:
        _rec_fb = _cfg_true(_cfg_fb)
    # ★ [SA V0.16.5] L4 只读 chat 延迟对冲（默认关，hedge_after_ms>0 才启用）
    _hedge_s = _hedge_after_s(ctx)
    _hedge_partner = ""
    _hedge_skip = set()
    if _hedge_s > 0 and len(p["chain"]) > 1:
        _h_p0 = p["chain"][0]
        if (not needs_tools(task, ctx or {}) and not write_intent(task, ctx or {})
                and _h_p0 in _HEDGE_SAFE and _h_p0 not in _dblocked
                # ★ [SA V0.16.11] 主后端在负缓存期时不能绕过 L5 再打一次；
                #   交给普通循环产出 negative_cache_open 并继续降级。
                and not (_neg_on and negative_blocked(
                    _droot, _h_p0, _dcls, task=task))):
            for _hn in p["chain"][1:]:
                if _hn not in _HEDGE_SAFE or _hn in _dblocked:
                    continue
                if _neg_on and negative_blocked(_droot, _hn, _dcls, task=task):
                    continue
                if reg.get(_hn) is None:
                    continue
                _hedge_partner = _hn
                break
    if _hedge_partner:
        _hb1 = reg.get(p["chain"][0])
        _hb2 = reg.get(_hedge_partner)
        _ht1 = _br.backend_timeout_s(p["chain"][0], ctx or {}, root=_droot,
                                     stats=_dstats)
        _ht2 = _br.backend_timeout_s(_hedge_partner, ctx or {}, root=_droot,
                                     stats=_dstats)
        _hr = _hedge_race(_hb1, _hb2, task, ctx or {}, emit, _hedge_s, _ht1, _ht2)
        _hrows = {}
        for _tag, _nm, _hb, _ht in ((1, p["chain"][0], _hb1, _ht1),
                                    (2, _hedge_partner, _hb2, _ht2)):
            if _tag == 2 and not _hr.get("partner_started"):
                continue
            _o = (_hr.get("outcomes") or {}).get(_tag) or {
                "result": BackendResult(False, note="hedged_out"),
                "ms": 0, "timeout": False}
            _rr = _o["result"]
            _row = {"backend": _nm, "ok": bool(_rr.ok), "note": _rr.note,
                    "ms": int(_o.get("ms") or 0),
                    "cost": (int(_rr.cost) if _rr.cost >= 0 else _cost(_hb)),
                    "owner": str(getattr(_hb, "owner", "SA") or "SA"),
                    "managed_by": str(getattr(_hb, "managed_by", "sa") or "sa"),
                    "identity": "SA/" + _nm,
                    "timeout": bool(_o.get("timeout")),
                    "timeout_s": round(float(_ht), 1), "hedged": True}
            _hrows[_tag] = _row
            attempts.append(_row)
            emit({"type": "dispatch_attempt", **_row})
            if _rec_stats and _rr.note not in _SKIP_STAT_NOTES:
                _record_backend_stat(_droot, _dcls, _nm, _rr.ok,
                                     _o.get("ms"))
                if not _rr.ok:
                    _maybe_refresh_circuit(_droot, _dcls, _nm)
            if _rec_fb and _rr.note not in _SKIP_STAT_NOTES:
                _record_feedback_episode(_droot, task, ctx or {}, _nm,
                                         _rr.ok, _o.get("ms"), task_cls=_dcls)
            # ★ [SA V0.16.11] 占位行 hedged_out 不是真实失败（超时仍按真失败
            #   记）；它只表示败方尚未返回，不能写负缓存，否则慢但健康的后端
            #   会被错误封住 20s。
            if _rr.note in _SKIP_STAT_NOTES:
                pass
            elif _rr.ok:
                _neg_ok(_droot, _nm, _dcls, task=task)
            else:
                _neg_fail(_droot, _nm, _dcls, _neg_ttl, task=task)
        _win = int(_hr.get("winner") or 0)
        if _win:
            _wnm = p["chain"][0] if _win == 1 else _hedge_partner
            _wr = (_hr["outcomes"][_win])["result"]
            _wmeta = dict(getattr(_wr, "meta", {}) or {})
            _wmeta["hedged"] = True
            if _win == 1:
                _wmeta["hedged_partner"] = _hedge_partner
            else:
                _wmeta["hedged_from"] = p["chain"][0]
            _wmeta = _with_l6_accounting(_wmeta, _rec_stats, _rec_fb)
            return {"ok": True, "answer": _wr.answer, "backend": _wnm,
                    "owner": "SA", "managed_by": "sa",
                    "backend_identity": "SA/" + _wnm,
                    "stop_reason": "ok", "plan": p, "attempts": attempts,
                    "output": _wr.output, "meta": _wmeta,
                    "cost": (_hrows.get(_win) or {}).get("cost", 0)}
        _hedge_skip = {p["chain"][0]}
        if _hr.get("partner_started"):
            _hedge_skip.add(_hedge_partner)
    for name in p["chain"]:
        if name in _hedge_skip:
            continue
        if _neg_on and negative_blocked(_droot, name, _dcls, task=task):
            attempts.append({"backend": name, "ok": False,
                             "note": "negative_cache_open", "ms": 0,
                             "cost": 0, "owner": "SA", "managed_by": "sa",
                             "identity": "SA/" + name, "timeout": False,
                             "timeout_s": 0.0})
            emit({"type": "dispatch_attempt", **attempts[-1]})
            continue
        if name in _dblocked:
            attempts.append({"backend": name, "ok": False,
                             "note": "circuit_open", "ms": 0,
                             "cost": 0, "owner": "SA", "managed_by": "sa",
                             "identity": "SA/" + name, "timeout": False,
                             "timeout_s": 0.0})
            emit({"type": "dispatch_attempt", **attempts[-1]})
            continue
        b = reg.get(name)
        t0 = __import__("time").time()
        _timed_out = False
        _bt = _br.backend_timeout_s(name, ctx or {}, root=_droot, stats=_dstats)
        if b is None:
            attempts.append({"backend": name, "ok": False,
                             "note": "backend_not_found", "ms": 0,
                             "cost": 0, "owner": "SA", "managed_by": "sa",
                             "identity": "SA/" + name, "timeout": False,
                             "timeout_s": _bt})
            emit({"type": "dispatch_attempt", **attempts[-1]})
            continue
        try:
            r, _to_note = _run_backend_with_timeout(b, task, ctx or {}, emit, _bt)
            if _to_note:
                _timed_out = True
                r = BackendResult(False, note=_to_note)
            elif r is None:
                r = BackendResult()
            if not isinstance(r, BackendResult):
                r = BackendResult(ok=bool(r.get("ok")),
                                  answer=str(r.get("answer") or ""),
                                  note=str(r.get("note") or ""))
        except Exception as exc:  # noqa: BLE001
            r = BackendResult(False, note="%s: %s" % (type(exc).__name__, str(exc)[:200]))
        row = {"backend": name, "ok": bool(r.ok), "note": r.note,
               "ms": int((__import__("time").time() - t0) * 1000),
               "cost": (int(r.cost) if r.cost >= 0 else _cost(b)),
               "owner": str(getattr(b, "owner", "SA") or "SA"),
               "managed_by": str(getattr(b, "managed_by", "sa") or "sa"),
               "identity": "SA/" + name, "timeout": bool(_timed_out),
               "timeout_s": round(float(_bt), 1)}
        attempts.append(row)
        emit({"type": "dispatch_attempt", **row})
        if _rec_stats and r.note not in _SKIP_STAT_NOTES:
            _record_backend_stat(_droot, _dcls, name, r.ok, row["ms"])
            if not r.ok:
                _maybe_refresh_circuit(_droot, _dcls, name)
        if _rec_fb and r.note not in _SKIP_STAT_NOTES:
            _record_feedback_episode(_droot, task, ctx or {}, name,
                                     r.ok, row["ms"], task_cls=_dcls)
        if r.ok:
            _neg_ok(_droot, name, _dcls, task=task)
        else:
            _neg_fail(_droot, name, _dcls, _neg_ttl, task=task)
        if r.ok:
            # ★ 兜底接力：某后端"发送成功但答案正文不可读"（如 WorkBuddy
            #   网页版 shadow DOM），则用链里下一个可用 chat 后端取真实答案。
            #   两者都留痕，不能把提示语当真答案静默交付。
            if _flag_on((ctx or {}).get("allow_relay"), True) and \
                    (r.meta or {}).get("reply_unreadable"):
                emit({"type": "dispatch_relay",
                      "from": name, "why": "答案正文不可读，转下一个后端"})
                for nxt in p["chain"][p["chain"].index(name) + 1:]:
                    nb = reg.get(nxt)
                    if nb is None or nb.kind != KIND_CHAT:
                        continue
                    if nxt in _dblocked or (_neg_on and negative_blocked(
                            _droot, nxt, _dcls, task=task)):
                        continue
                    _nbt = _br.backend_timeout_s(nxt, ctx or {}, root=_droot,
                                                 stats=_dstats)
                    _nto = False
                    _nt0 = __import__("time").time()
                    try:
                        nr, _to_note = _run_backend_with_timeout(
                            nb, task, ctx or {}, emit, _nbt)
                        if _to_note:
                            _nto = True
                            nr = BackendResult(False, note=_to_note)
                        elif nr is None:
                            nr = BackendResult()
                        if not isinstance(nr, BackendResult):
                            nr = BackendResult(
                                ok=bool(nr.get("ok")),
                                answer=str(nr.get("answer") or ""),
                                note=str(nr.get("note") or ""))
                    except Exception as _rexc:  # noqa: BLE001
                        nr = BackendResult(
                            False, note="%s: %s" % (
                                type(_rexc).__name__, str(_rexc)[:200]))
                    # ★ [SA V0.16.15] relay 也是真实后端调用：超时、熔断/负缓存、
                    #   dispatch_attempt 留痕、ActionStats/FeedbackMemory、成本
                    #   与负缓存全部和主循环同口径，不再只记占位方。
                    _nrow = {"backend": nxt, "ok": bool(nr.ok), "note": nr.note,
                             "ms": int(max(0.0, __import__("time").time()
                                           - _nt0) * 1000), "cost": (
                                 int(nr.cost) if nr.cost >= 0 else _cost(nb)),
                             "owner": str(getattr(nb, "owner", "SA") or "SA"),
                             "managed_by": str(
                                 getattr(nb, "managed_by", "sa") or "sa"),
                             "identity": "SA/" + nxt, "timeout": bool(_nto),
                             "timeout_s": round(float(_nbt), 1),
                             "relay": True}
                    attempts.append(_nrow)
                    emit({"type": "dispatch_attempt", **_nrow})
                    if _rec_stats and nr.note not in _SKIP_STAT_NOTES:
                        _record_backend_stat(_droot, _dcls, nxt, nr.ok,
                                             _nrow["ms"])
                        if not nr.ok:
                            _maybe_refresh_circuit(_droot, _dcls, nxt)
                    if _rec_fb and nr.note not in _SKIP_STAT_NOTES:
                        _record_feedback_episode(
                            _droot, task, ctx or {}, nxt, nr.ok,
                            _nrow["ms"], task_cls=_dcls)
                    if nr.ok:
                        _neg_ok(_droot, nxt, _dcls, task=task)
                    else:
                        _neg_fail(_droot, nxt, _dcls, _neg_ttl, task=task)
                    if nr and getattr(nr, "ok", False) and str(nr.answer or "").strip():
                        emit({"type": "dispatch_relay_done",
                              "from": name, "backend": nxt})
                        _rmeta = _with_l6_accounting(
                            {"relayed_from": name, **(nr.meta or {})},
                            _rec_stats, _rec_fb)
                        return {"ok": True, "answer": nr.answer,
                                "backend": nxt, "owner": "SA",
                                "managed_by": "sa",
                                "backend_identity": "SA/" + nxt,
                                "stop_reason": "relay",
                                "plan": p, "attempts": attempts,
                                "output": nr.output, "meta": _rmeta,
                                "cost": _nrow["cost"]}
            _rmeta = _with_l6_accounting(r.meta, _rec_stats, _rec_fb)
            return {"ok": True, "answer": r.answer, "backend": name,
                    "owner": "SA", "managed_by": "sa",
                    "backend_identity": "SA/" + name,
                    "stop_reason": "ok", "plan": p, "attempts": attempts,
                    "output": r.output, "meta": _rmeta, "cost": row["cost"]}
    return {"ok": False, "answer": "", "backend": "",
            "owner": "SA", "managed_by": "sa",
            "stop_reason": "all_failed", "plan": p, "attempts": attempts,
            "meta": _with_l6_accounting({}, _rec_stats, _rec_fb)}


_DISP_CACHE = None
_DISP_CACHE_LOCK = _threading.Lock()

# ★ [SA V0.16.14] L5 缓存指纹：凡可能改变答案的 ctx 字段都纳入，只剔除
#   记账/调参/追踪等不影响答案的控制键。此前只列 13 个键，换 thinking /
#   memory / llm_model / session_id 等仍命中旧答案，存在错误复用与跨会话泄漏。
_CACHE_CTX_IGNORE = frozenset({
    "dispatch_cache", "ignore_dispatch_cache", "ignore_negative_cache",
    "ignore_circuit", "record_stats", "record_feedback", "hedge_after_ms",
    "negative_ttl_s", "backend_timeout_s", "task_timeout_s", "allow_relay",
    "run_id", "runId", "route_trace_id", "emit", "events",
    "backend_registry", "_registry", "_orch_plan", "_orch_controller",
    "_events", "_d_events",
})
_CACHE_ENV_KEYS = (
    "DGTF_SA_LOCAL_LLM_MODEL", "DGTF_SA_LOCAL_LLM_URL",
    "DGTF_SA_LOCAL_LLM_TIMEOUT", "DGTF_LLM_BASE_URL", "DGTF_LLM_MODEL",
    "DGTF_BUDGET_MODE",
)


def _stable_cache_value(v, depth: int = 0):
    """把 ctx 值规范化成可稳定序列化的结构（对象按类型名，避免 id 漂移）。"""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if depth > 8:
        return "<deep:%s>" % type(v).__name__
    if isinstance(v, (list, tuple)):
        return [_stable_cache_value(x, depth + 1) for x in v]
    if isinstance(v, dict):
        items = sorted(v.items(), key=lambda kv: str(kv[0]))
        return {str(k): _stable_cache_value(val, depth + 1)
                for k, val in items}
    return "<%s>" % type(v).__name__


def _cache_fingerprint(ctx: dict) -> str:
    """返回完整 ctx+影响答案的环境/引擎模型配置指纹（只存 sha1）。"""
    try:
        import hashlib as _h
        import json as _json
        c = dict(ctx or {})
        clean = {str(k): _stable_cache_value(v)
                 for k, v in c.items()
                 if str(k) not in _CACHE_CTX_IGNORE}
        import os as _os
        env = {k: str(_os.environ.get(k) or "") for k in _CACHE_ENV_KEYS}
        # remote 的模型/思考档来自 dgtf_config（params），prompt 会随其变化。
        cfg = {}
        try:
            from dgtf_engine.sa import params as _sp
            cfg = {"model": _sp.llm_model(),
                   "thinking": _sp.llm_thinking(),
                   "effort": _sp.llm_effort()}
        except Exception:  # noqa: BLE001
            cfg = {}
        blob = _json.dumps({"ctx": clean, "env": env, "cfg": cfg},
                           ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"), default=str)
        return _h.sha1(blob.encode("utf-8")).hexdigest()[:20]
    except Exception:  # noqa: BLE001
        return ""


def _dispatch_cache_ttl() -> float:
    """当前 env/配置的 dispatch 缓存 TTL 秒（0=关闭）。"""
    try:
        _raw = __import__("os").environ.get("DGTF_SA_DISPATCH_CACHE_TTL", "")
        if str(_raw).strip() == "":
            _raw = sa_config().get("dispatch_cache_ttl_s", 60)
        return float(_raw or 0)
    except (TypeError, ValueError):
        return 60.0


def _dispatch_cache():
    """懒建 dispatch 专用 AnswerCache（默认 TTL 60s；env/配置可调，0 关闭）。

    ★ [SA V0.16.17] env/配置 TTL 变化时热替换；`reset_dispatch_cache(ttl_s)`
    显式指定的 TTL 标记 `_explicit_ttl=True`，不被自动刷新覆盖（测试/运维）。
    模块级锁避免首次并发创建多个缓存实例。
    """
    global _DISP_CACHE
    from dgtf_engine.sa.cache import AnswerCache
    ttl = _dispatch_cache_ttl()
    cur = _DISP_CACHE
    if cur is not None and getattr(cur, "_explicit_ttl", False):
        return cur
    if cur is not None and abs(float(getattr(cur, "ttl_s", 0.0)) - ttl) < 1e-9:
        return cur
    with _DISP_CACHE_LOCK:
        cur = _DISP_CACHE
        if cur is not None and getattr(cur, "_explicit_ttl", False):
            return cur
        if cur is None or abs(float(getattr(cur, "ttl_s", 0.0)) - ttl) >= 1e-9:
            _DISP_CACHE = AnswerCache(ttl_s=ttl, max_items=200)
        return _DISP_CACHE


def reset_dispatch_cache(ttl_s=None) -> None:
    """测试/运维用：清空并可选重设 TTL。"""
    from dgtf_engine.sa.cache import AnswerCache
    global _DISP_CACHE
    if ttl_s is None:
        _DISP_CACHE = None
    else:
        _DISP_CACHE = AnswerCache(ttl_s=float(ttl_s), max_items=200)
        _DISP_CACHE._explicit_ttl = True


def dispatch_cache_stats() -> dict:
    return _dispatch_cache().snapshot()


def _dispatch_cache_eligible(task: str, ctx: dict) -> bool:
    c = dict(ctx or {})
    # ctx dispatch_cache=True/False > env DGTF_SA_DISPATCH_CACHE > 配置 sa.dispatch_cache；
    # 默认关，避免无配置场景下静默复用旧回答；ignore_dispatch_cache 优先关闭。
    # ★ [SA V0.16.14] 接受 bool / 0/1 / "true"/"false" 等，不再只认 Python bool。
    if c.get("dispatch_cache") is not None:
        _on = _flag_on(c.get("dispatch_cache"))
    else:
        _env = __import__("os").environ.get("DGTF_SA_DISPATCH_CACHE", "")
        if str(_env).strip() != "":
            _on = _cfg_true(_env)
        else:
            _on = _cfg_true(sa_config().get("dispatch_cache"))
    if not _on or _flag_on(c.get("ignore_dispatch_cache")):
        return False
    if (c.get("history") or c.get("images") or c.get("attachments")
            or c.get("dry_run")):
        return False
    try:
        from dgtf_engine.sa import backend_router as _br2
        ints = _br2.detect_intents(task, c).get("intents") or []
    except Exception:  # noqa: BLE001
        ints = []
    if ints != ["chat"]:
        return False
    try:
        if needs_tools(task, c) or write_intent(task, c):
            return False
    except Exception:  # noqa: BLE001
        return False
    return True


def _dispatch_cache_key(task: str, ctx: dict, planned: dict) -> str:
    c = dict(ctx or {})
    chain = list((planned or {}).get("chain") or [])
    if not chain or chain[0] not in _HEDGE_SAFE:
        return ""
    ck = _cache_fingerprint(c)
    if not ck:
        return ""
    from dgtf_engine.sa.cache import AnswerCache
    return AnswerCache.key("dispatch", ",".join(map(str, chain)),
                           str(task or ""), 0, ck)


def dispatch(task: str, ctx: dict = None, registry: BackendRegistry = None,
             emit=None, planned: dict = None) -> dict:
    """带 L5 答案缓存的调度入口；实际执行委托 _dispatch_uncached。"""
    emit = emit or (lambda ev: None)
    c = dict(ctx or {})
    reg = registry or BackendRegistry()
    p0 = planned if (isinstance(planned, dict)
                     and planned.get("chain") is not None) else None
    key = ""
    if _dispatch_cache_eligible(task, c):
        if p0 is None:
            try:
                p0 = plan(task, c, reg)
            except Exception:  # noqa: BLE001
                p0 = None
        if p0 is not None:
            key = _dispatch_cache_key(task, c, p0)
    if key:
        hit = _dispatch_cache().get(key)
        if isinstance(hit, dict) and hit.get("ok"):
            out = dict(hit)
            out["stop_reason"] = "cache_hit"
            meta = dict(out.get("meta") or {})
            meta["cached"] = True
            out["meta"] = meta
            bname = str(out.get("backend") or "")
            out["attempts"] = [{
                "backend": bname, "ok": True, "note": "dispatch_cache_hit",
                "ms": 0, "cost": int(out.get("cost") or 0),
                "owner": "SA", "managed_by": "sa",
                "identity": "SA/" + bname, "timeout": False, "cached": True}]
            emit({"type": "dispatch_cache_hit", "backend": bname})
            return out
    out = _dispatch_uncached(task, c, reg, emit=emit,
                             planned=(p0 if p0 is not None else planned))
    if key and isinstance(out, dict) and out.get("ok"):
        try:
            _dispatch_cache().put(key, out)
        except Exception:  # noqa: BLE001
            pass
    return out


def backend_ownership(registry: BackendRegistry = None) -> dict:
    """所有执行后端的统一身份归属清单（不探测可用性、不执行）。"""
    reg = registry or BackendRegistry()
    rows = []
    for b in reg.all():
        rows.append({
            "name": b.name,
            "owner": str(getattr(b, "owner", "SA") or "SA"),
            "managed_by": str(getattr(b, "managed_by", "sa") or "sa"),
            "identity": "SA/" + b.name,
            "kind": str(getattr(b, "kind", "")),
            "capabilities": list(getattr(b, "capabilities", ()) or ()),
            "cost": _cost(b),
            "quality": int(getattr(b, "quality", 0) or 0),
        })
    return {"ok": True, "owner": "SA", "managed_by": "sa",
            "policy": "all_execution_backends_owned_by_sa",
            "count": len(rows), "backends": rows}


def negative_cache_snapshot(root: str = ".", task_cls: str = "") -> dict:
    """只读负缓存读数（不清理、不写入、不泄露 task 指纹）。"""
    try:
        import time as _t
        now = _t.time()
        entries = []
        for (r, name, cls, _task), exp in list(_NEG_CACHE.items()):
            try:
                e = float(exp or 0)
            except Exception:  # noqa: BLE001
                continue
            if e <= now:
                continue
            if root and str(r) != str(root):
                continue
            if task_cls and str(cls) != str(task_cls):
                continue
            entries.append({"backend": str(name), "class": str(cls),
                            "remaining_s": round(e - now, 1)})
        entries.sort(key=lambda x: (x["backend"], x["class"]))
        return {"size": len(_NEG_CACHE), "max": int(_NEG_CACHE_MAX),
                "active": len(entries), "entries": entries}
    except Exception as exc:  # noqa: BLE001
        return {"size": 0, "max": int(_NEG_CACHE_MAX), "active": 0,
                "entries": [], "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:120])}


def dispatch_cache_snapshot() -> dict:
    """只读 dispatch 缓存与有效开关；不懒建缓存（避免 GET 产生初始化副作用）。"""
    try:
        import os as _o
        cfg = sa_config()
        cur = _DISP_CACHE
        out = {
            "initialized": cur is not None,
            "ttl_configured_s": _dispatch_cache_ttl(),
            "config": {"dispatch_cache": bool(_flag_on(cfg.get("dispatch_cache"))),
                       "dispatch_cache_ttl_s": cfg.get("dispatch_cache_ttl_s")},
            "env": {
                "DGTF_SA_DISPATCH_CACHE": _o.environ.get("DGTF_SA_DISPATCH_CACHE", ""),
                "DGTF_SA_DISPATCH_CACHE_TTL": _o.environ.get("DGTF_SA_DISPATCH_CACHE_TTL", ""),
            },
            "switches": {
                "hedge_after_ms": {"config": cfg.get("hedge_after_ms"),
                                   "env": _o.environ.get("DGTF_SA_HEDGE_MS", "")},
                "negative_ttl_s": {"config": cfg.get("negative_ttl_s"),
                                   "env": _o.environ.get("DGTF_SA_NEGATIVE_TTL", "")},
            },
        }
        if cur is not None:
            out["cache"] = cur.snapshot()
            out["explicit_ttl"] = bool(getattr(cur, "_explicit_ttl", False))
        return out
    except Exception as exc:  # noqa: BLE001
        return {"initialized": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:120])}


def clear_cache_targets(target: str = "both", root: str = ".") -> dict:
    """清当前进程的 dispatch / negative cache；其他进程需各自清（API 返回说明）。

    ★ [SA V0.16.29] 只清内存缓存，不动熔断台账/ActionStats/答案缓存策略。
    """
    t = str(target or "both").strip().lower()
    if t in ("all", "both", ""):
        t = "both"
    if t not in ("dispatch", "negative", "both"):
        return {"ok": False, "error": "bad_target", "allowed":
                ["dispatch", "negative", "both"]}
    cleared = []
    if t in ("dispatch", "both"):
        reset_dispatch_cache(None)
        cleared.append("dispatch")
    if t in ("negative", "both"):
        reset_negative_cache()
        cleared.append("negative")
    return {"ok": True, "target": t, "cleared": cleared,
            "scope": "current_process",
            "dispatch_cache": dispatch_cache_snapshot(),
            "negative_cache": negative_cache_snapshot(root)}


def sa_health_report(root: str = ".", task_cls: str = "",
                     registry: BackendRegistry = None) -> dict:
    """SA 后端只读健康聚合：health（聚合+任务类）/ 熔断 active / 负缓存 / dispatch 缓存。

    ★ [SA V0.16.21] 单一诊断入口，口径与 plan()/dispatch() 一致：
    - health 的 task_class 行优先与回退规则同 backend_stats；
    - circuit 用 circuit_blocked_names(root, task_cls) 的 active 判断；
    - 不调用 available()、不写统计/熔断、不懒建缓存。
    """
    root = str(root or ".")
    cls = str(task_cls or "")
    from dgtf_engine.sa import backend_router as _br
    from dgtf_engine.sa.arch import action_runtime as _ar
    agg = _br.backend_stats(root)
    scoped = _br.backend_stats(root, task_cls=cls) if cls else {}
    circ = _ar.circuit_status(root)
    blocked = _br.circuit_blocked_names(root, cls)
    neg = negative_cache_snapshot(root, cls)
    neg_by_name = {}
    for e in neg.get("entries") or []:
        neg_by_name[e["backend"]] = neg_by_name.get(e["backend"], 0) + 1
    names = set(agg) | set(scoped) | set(blocked)
    if registry is not None:
        try:
            names |= {str(b.name) for b in registry.all()}
        except Exception:  # noqa: BLE001
            pass
    backends = {}
    for name in sorted(names):
        srow = scoped.get(name) or {}
        _scoped = bool(srow.get("class_scoped"))
        h = srow if _scoped else agg.get(name)
        backends[name] = {
            "health": h or {},
            "aggregate_health": agg.get(name) or {},
            "class_scoped": _scoped,
            "circuit_blocked": name in blocked,
            "negative_active": int(neg_by_name.get(name, 0)),
        }
    return {
        "ok": True, "schema": "dgtf.sa.backend_health.v1",
        "root": root, "task_class": cls,
        "checked_at": __import__("time").time(),
        "backends": backends,
        "blocked": sorted(blocked),
        "circuit": circ,
        "negative_cache": neg,
        "dispatch_cache": dispatch_cache_snapshot(),
    }
