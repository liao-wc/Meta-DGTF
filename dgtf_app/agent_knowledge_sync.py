# -*- coding: utf-8 -*-
"""技术知识库 -> 可复评提案（agent_daemon 调用）。

只做本地追踪：
  读取 dgtf_memory/agent_knowledge.jsonl
  筛出 triage in (actionable, evaluate, observe)
  再过标题长度/模板黑名单/query-title 相关性/applicability 门控，拒收项计入 sync() 的 rejected 统计
  生成 dgtf_memory/dsh_proposals/prop-kn-<fingerprint>.json
不修改源码、不调用 LLM、不发网络请求。

同一知识条目的稳定键由 title/url/query 决定；条目内容或 triage 变化时，
旧 pending 提案自动 superseded，新指纹生成新提案，保证可复评且不重复。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE = ROOT / "dgtf_memory" / "agent_knowledge.jsonl"
PROPOSAL_DIR = ROOT / "dgtf_memory" / "dsh_proposals"
TARGET_TRIAGES = ("actionable", "evaluate", "observe")
PRIORITY = {"actionable": 0, "evaluate": 1, "observe": 2}
# 去噪门控：过短/过长标题、反爬/登录/备考模板页、低适用条目都不生成提案。
# low 仍保留在知识库中，可人工复查；sync 返回 rejected 样本供抽样，避免误杀。
MIN_TITLE_LEN = 8
MAX_TITLE_LEN = 180
OK_APPLICABILITY = ("high", "medium")
TITLE_BLOCKLIST = (
    "验证码", "访问验证", "安全验证", "人机验证", "请完成验证",
    "javascript is disabled", "enable javascript", "just a moment",
    "access denied", "captcha", "403 forbidden", "404 not found",
    "page not found", "页面不存在", "微信公众平台", "扫码登录",
    "备考", "题库", "模拟试题", "历年真题", "考试大纲", "复习资料",
    "<table", "更新记录",
)
# query 是任务上下文（而非主题检索）时，标题必须带技术/工程词；否则多是检索器
# 顺手抓来的政务/公文/生活页。正常主题 query 不做该判断，避免误杀长尾。
GENERIC_QUERY_HINTS = (
    "检查工作区", "总结工作区", "当前子任务", "前序结果", "失败目标",
    "可参考历史成功经验",
)
TECH_TITLE_HINTS = (
    "python", "java", "javascript", "typescript", "c#", "c++", "rust",
    "programming", "code", "software", "developer", "database", "network",
    "security", "cloud", "model", "agent", "api", "sdk", "json", "yaml",
    "sql", "http", "https", "tcp", "udp", "linux", "windows", "android",
    "ios", "docker", "kubernetes", "git", "aws", "azure", "server", "cache",
    "queue", "token", "prompt", "rag", "gpu", "cpu",
    "云计算", "云原生", "服务器", "数据库", "网络", "操作系统", "代码",
    "脚本", "框架", "编译", "部署", "配置", "监控", "日志", "性能",
    "并发", "缓存", "队列", "协议", "加密", "证书", "终端", "进程",
    "线程", "文件", "目录", "命令行", "浏览器", "算法", "模型", "训练",
    "推理", "微调", "向量", "检索", "知识库", "人工智能", "机器学习",
    "深度学习", "大模型", "智能体", "内存", "磁盘", "测试", "架构",
    "数据", "信息安全", "网络安全", "安全漏洞", "权限", "接口", "前端",
    "后端", "编程", "开发", "运维", "软件", "硬件", "芯片", "算力",
)
OFFTOPIC_TITLE_HINTS = (
    "人民政府", "政务", "政协", "人大", "委员会", "办公厅", "研究院",
    "申遗", "遗址", "文化遗产", "非遗", "公报", "党建", "党委", "总书记",
    "申报", "工作要点", "实施方案", "批复", "通知公告",
)


def _query_title_irrelevant(query: str, title: str) -> bool:
    """query-title 相关性粗筛：拒收通用巡检 query 抓来的无关政务/生活页。"""
    low_title = title.lower()
    low_query = query.lower()
    if any(k in low_title for k in OFFTOPIC_TITLE_HINTS) and not any(
            k in low_title for k in TECH_TITLE_HINTS):
        return True
    if any(k in low_query for k in GENERIC_QUERY_HINTS):
        if not any(k in low_title for k in TECH_TITLE_HINTS):
            return True
    return False


def _gate(row: dict) -> str:
    """返回空串表示通过，否则返回拒收原因。"""
    title = " ".join(str(row.get("title") or "").split())
    if len(title) < MIN_TITLE_LEN:
        return "title_too_short"
    if len(title) > MAX_TITLE_LEN:
        return "title_too_long"
    low = title.lower()
    for pat in TITLE_BLOCKLIST:
        if pat in low:
            return "template_blocklist"
    if _query_title_irrelevant(str(row.get("query") or ""), title):
        return "query_title_irrelevant"
    app = str(row.get("applicability") or "").strip().lower()
    if app not in OK_APPLICABILITY:
        return "applicability_%s" % (app or "missing")
    return ""


def _rows():
    """读取候选项并按门控过滤。

    返回 (通过门控的行, 被拒样本)。拒收只统计 triage 命中的候选，
    避免把「本就不追踪」的条目算进去；样本供人工抽样复核是否误杀。
    """
    out = []
    rejected = []
    try:
        text = KNOWLEDGE.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out, rejected
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            continue
        if str(rec.get("triage") or "") not in TARGET_TRIAGES:
            continue
        reason = _gate(rec)
        if reason:
            rejected.append({
                "title": str(rec.get("title") or "")[:120],
                "triage": str(rec.get("triage") or ""),
                "applicability": str(rec.get("applicability") or ""),
                "reason": reason,
            })
            continue
        out.append(rec)
    out.sort(key=lambda r: (PRIORITY.get(str(r.get("triage")), 9),
                            str(r.get("title") or "")))
    return out, rejected


def stable_key(row: dict) -> str:
    raw = "|".join(str(row.get(k) or "") for k in ("title", "url", "query"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def fingerprint(row: dict) -> str:
    raw = "|".join([
        stable_key(row),
        str(row.get("triage") or ""),
        str(row.get("action") or ""),
        str(row.get("applicability") or ""),
    ])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _atomic_json(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _plan(row: dict) -> str:
    title = str(row.get("title") or "技术知识条目")[:120]
    triage = str(row.get("triage") or "")
    return (
        "涉及文件：技术知识库及相关实现/配置（先只读复核，不直接改主链路）。\n"
        "步骤：1) 复核《%s》的适用性与时效；2) 对照当前代码/配置确认是否已落地；"
        "3) 若未落地，给出最小改动、回滚与验证命令；4) 更新知识库 triage。\n"
        "风险：知识可能过时或来源不足；不得绕过安全边界；高风险改动留人工。\n"
        "验证：运行 fast_gate、相关测试与针对性验收；记录证据链接。\n"
        "当前 triage：%s；来源：%s"
    ) % (title, triage, str(row.get("url") or "")[:300])


def _proposal(row: dict) -> dict:
    title = str(row.get("title") or "技术知识待复评")[:160]
    triage = str(row.get("triage") or "observe")
    fp = fingerprint(row)
    pid = "prop-kn-" + fp[:16]
    claim = str(row.get("claim") or row.get("content") or "").strip()
    detail = claim[:1400] or ("来源：%s" % row.get("url", ""))
    return {
        "id": pid,
        "ts": time.time(),
        "task": {
            "title": "技术知识待复评：" + title,
            "detail": detail,
            "kind": "knowledge_eval",
            "severity": "med" if triage in ("actionable", "evaluate") else "low",
        },
        "plan": _plan(row),
        "status": "pending",
        "origin": "agent_daemon_knowledge",
        "source": "agent_knowledge",
        "knowledge_key": stable_key(row),
        "knowledge_fingerprint": fp,
        "knowledge_triage": triage,
        "knowledge_url": str(row.get("url") or ""),
        "knowledge_query": str(row.get("query") or ""),
        "triage": {
            "category": "probe_quality",
            "priority": "P2",
            "auto_decision": "manual",
            "auto_reason": "knowledge_reassess",
        },
        "reassessments": [],
    }


def _scan_existing():
    out = {}
    if not PROPOSAL_DIR.is_dir():
        return out
    for p in PROPOSAL_DIR.glob("prop-kn-*.json"):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        key = str(rec.get("knowledge_key") or "")
        if key:
            out.setdefault(key, []).append((p, rec))
    return out


def sync(limit: int = 5, dry_run: bool = False) -> dict:
    """最多新增 limit 条；每轮调用即可持续追踪。

    dry_run=True 时只计算将新增/接替的提案，不写盘、不改旧提案状态，
    供门控调整前抽样确认是否误杀长尾（提案要求“先 dry-run”）。
    """
    try:
        limit = max(0, int(limit))
    except (TypeError, ValueError):
        limit = 5
    existing = _scan_existing()
    rows, rejected = _rows()
    created = skipped = superseded = would_create = would_supersede = 0
    made = []
    for row in rows:
        key = stable_key(row)
        fp = fingerprint(row)
        pid = "prop-kn-" + fp[:16]
        path = PROPOSAL_DIR / (pid + ".json")
        active = [x for x in existing.get(key, [])
                  if str(x[1].get("status")) in ("pending", "confirmed")]
        same_active = next((x for x in active
                            if str(x[1].get("knowledge_fingerprint")) == fp), None)
        if same_active is not None:
            skipped += 1
            continue
        if path.exists():
            skipped += 1
            continue
        if created + would_create >= limit:
            break
        if dry_run:
            rec = _proposal(row)
            would_create += 1
            would_supersede += len(active)
            made.append({"id": pid, "triage": rec["knowledge_triage"],
                         "title": rec["task"]["title"]})
            continue
        for p, rec in active:
            rec = dict(rec)
            rec["status"] = "superseded"
            rec["superseded_at"] = time.time()
            rec["resolution_reason"] = "知识条目已更新，由新指纹提案接替"
            _atomic_json(p, rec)
            superseded += 1
        rec = _proposal(row)
        _atomic_json(path, rec)
        made.append({"id": pid, "triage": rec["knowledge_triage"],
                     "title": rec["task"]["title"]})
        created += 1
    reasons = Counter(x["reason"] for x in rejected)
    return {"ok": True, "target": len(rows), "scanned": len(rows) + len(rejected),
            "rejected": len(rejected),
            "rejected_by_reason": dict(reasons),
            "rejected_samples": rejected[:8],
            "created": created, "skipped": skipped, "superseded": superseded,
            "dry_run": bool(dry_run),
            "would_create": would_create,
            "would_supersede": would_supersede,
            "proposals": made, "ts": time.time()}


if __name__ == "__main__":
    import argparse
    _ap = argparse.ArgumentParser(
        description="技术知识库 -> 可复评提案（本地只读追踪，不发网络请求）")
    _ap.add_argument("--limit", type=int, default=5,
                     help="本轮最多新增提案数（默认 5）")
    _ap.add_argument("--dry-run", action="store_true",
                     help="只预览门控/新增/接替结果，不写盘")
    _a = _ap.parse_args()
    print(json.dumps(sync(limit=_a.limit, dry_run=_a.dry_run),
                     ensure_ascii=False, indent=1))
