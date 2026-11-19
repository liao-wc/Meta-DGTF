# -*- coding: utf-8 -*-
"""DSH → Super Agent 复用盘点。

只读 DSH 的能力清单与已导入资产的元数据，不执行 DSH，也不修改 DSH 安装。
第一轮落地：把 DSH 的 office 技能导入 SA 的 dgtf_memory/agent_skills，
其余能力按 REUSE_MATRIX 分阶段改造。
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "dgtf_super_agent" / "docs" / "dsh_capability_snapshot.json"
SKILLS_DIR = ROOT / "dgtf_memory" / "agent_skills"

# 复用优先级：P0 已落地 → P1 高价值 → P2 延伸。
# 每条都指向 SA 中具体要改的模块，避免只列 DSH 功能名。
REUSE_MATRIX = [
    {
        "id": "skills",
        "phase": "P0",
        "status": "implemented",
        "title": "DSH Skill 目录/加载器 → SA agent_skills",
        "dsh_packages": ["dsh-skill", "dsh-skill-filesystem", "dsh-tool-skill"],
        "sa_target": ["dgtf_memory/agent_skills", "dgtf_super_agent/src/autonomous.py"],
        "landed": ["office", "office-docx", "office-pptx", "office-xlsx"],
        "reuse": "DSH 技能 front matter + SKILL.md；适配 DSH 专有 office_* 工具名后，"
                 "由 SA 既有 list_skills/read_skill 直接发现，run_python 执行库代码。",
        "risk": "技能文本依赖 DSH 工具名时必须清洗，否则模型会调用不存在的工具。",
    },
    {
        "id": "agent_presets",
        "phase": "P1",
        "status": "implemented",
        "title": "Global 插件面 + Session Agent Preset → SA 动态档位",
        "dsh_packages": ["dsh-agent-preset", "dsh-agent-preset-registry",
                         "dsh-official-bundles"],
        "sa_target": ["dgtf_super_agent/src/backend_dispatch.py",
                      "dgtf_super_agent/src/autonomous.py",
                      "dgtf_app/static/app.js"],
        "landed": ["profiles.py: fast/standard/deep 映射 minimal/standard/ptc",
                   "agent_console: profile 持久化",
                   "GET /api/super_agent/profiles",
                   "App 配置页执行档位选择器 + 自动填推荐字段",
                   "autonomous: profile → 工具白名单（fast 只读工具集）+ 上下文预算绑定",
                   "profiles: fast/standard/deep 绑定 token/wall 预算 + 模型/thinking"],
        "reuse": "DSH 把进程级 host 插件（global plane）与会话级 agent preset 分开："
                 "web-host 禁用 host 的 skill/tool 行，由 preset 为每个会话挂载；"
                 "standard/ptc/minimal 等 preset 是完整可审计的插件组合。"
                 "SA 可据此建立 fast/standard/deep 动态档位，而不是只靠单个 backend 字符串。",
        "risk": "preset 是 Cordis YAML 组合，不能直接搬到 Python；先做能力矩阵与白名单映射。",
    },
    {
        "id": "goal_rounds",
        "phase": "P1",
        "status": "implemented",
        "title": "Goal Round 驱动器 → SA 自主循环",
        "dsh_packages": ["dsh-goal", "dsh-goal-round-driver", "dsh-tool-goal"],
        "sa_target": ["dgtf_super_agent/src/autonomy_loop.py",
                      "dgtf_super_agent/src/autonomy_driver.py"],
        "landed": ["goal_rounds.py: phase/revision/rounds/max/blocker/activation 纯状态",
                   "autonomy_driver: 每步记录 Round、round-limit 阻断、完成/暂停/停止同步",
                   "autonomy_driver: 进程边界自动 disarm 恢复的 active goal",
                   "autonomy_driver.edit_goal: CAS 编辑 goal/上限",
                   "使命摘要/App 任务面板输出 goal_rounds 投影 + Round 上限输入"],
        "reuse": "同会话持久 goal、round 上限、idle 才续行、blocker 码、resume 不自动复活、"
                 "取消/编辑的 race-fenced 语义。",
        "risk": "SA 现有循环已有 pause/wait/blocked；直接替换会破坏状态回放，先做适配层。",
    },
    {
        "id": "compaction",
        "phase": "P1",
        "status": "implemented",
        "title": "Compaction + Tool Result Pruner → SA 长任务上下文",
        "dsh_packages": ["dsh-compaction", "dsh-compaction-basic",
                         "dsh-compaction-tool-result-pruner",
                         "dsh-compaction-image-offload"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py",
                      "dgtf_super_agent/src/llm.py"],
        "landed": ["context_budget.py：无模型 tool-result pruner",
                   "autonomous.py：每步 LLM 调用前剪枝 + context_pruned 事件",
                   "app.js：运行视图显示上下文裁剪",
                   "session_projection：旧历史 model-free 摘要压缩",
                   "POST /api/super_agent/session/compact：会话历史压缩预览"],
        "reuse": "按 token 压力把早期对话折叠为摘要；工具结果 head/middle/tail 剪枝；"
                 "保留近期消息与回放确定性。",
        "risk": "SA 的 11 层 pipeline/证据链要求可回放，压缩必须带稳定标记与原文保留。",
    },
    {
        "id": "token_meter",
        "phase": "P1",
        "status": "implemented",
        "title": "Replay-aware Token Meter → SA 预算与占用显示",
        "dsh_packages": ["dsh-token-meter", "dsh-session-projection"],
        "sa_target": ["dgtf_super_agent/src/cost_dashboard.py",
                      "dgtf_super_agent/src/llm.py"],
        "landed": ["context_budget.py: estimate_tokens + context_pressure",
                   "adaptive_tool_char_budget: 按实际 prompt_tokens 压力收缩工具预算",
                   "autonomous: 记录 last_usage.prompt_tokens 并发 context_pressure 事件",
                   "App 运行视图显示 Token 压力与自动收紧",
                   "token_meter: 历史估算 + trace 事件回放（tokens/cache/tool_calls）",
                   "GET /api/super_agent/token_meter"],
        "reuse": "从持久会话回放估算 prompt/pressure，区分实际 usage 与估算；"
                 "为 compaction 和成本看板提供同一套计量。",
        "risk": "SA 后端有 DeepSeek/WorkBuddy/本地多种定价，需按 route 注入。",
    },
    {
        "id": "permission",
        "phase": "P1",
        "status": "implemented",
        "title": "Permission Presets → SA 权限选择器",
        "dsh_packages": ["dsh-permission-presets", "dsh-sandbox-policy",
                         "dsh-user-approval"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py",
                      "dgtf_app/static/index.html"],
        "landed": ["permission_policy.py: sandbox+approval 预设与 SA permission 映射",
                   "agent_console: permission_preset 持久化并由 permission 自动同步",
                   "GET /api/super_agent/permissions",
                   "App 权限选择器显示 DSH sandbox/approval 语义",
                   "approval_mode=ask：危险工具调用前人工批准，超时/拒绝明确失败",
                   "子 Agent 工具调用继承父级 approval 门禁，防止 delegate 绕过",
                   "approval_audit: 审批历史查询/摘要/已决清理 API"],
        "reuse": "一个产品级预设同时绑定 sandbox 模式与 approval 策略；"
                 "read-only / workspace-write / danger-full-access 的语义统一。",
        "risk": "SA 当前 permission 字符串与 DSH 预设不是一一对应，需保留旧值兼容。",
    },
    {
        "id": "workflow",
        "phase": "P1",
        "status": "implemented",
        "title": "Workflow JS 编排 → SA 多 Agent 扇出",
        "dsh_packages": ["dsh-workflow", "dsh-tool-workflow"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py",
                      "dgtf_super_agent/src/dgtf_arch/team_engine.py"],
        "landed": ["workflow_engine.py: run_pipeline / parallel / phase/log / cancel_event",
                   "autonomous: workflow_delegate 工具（tasks × stages 独立流水线，可后台）",
                   "autonomous: workflow_jobs 工具（owner 隔离的 list/get/cancel）",
                   "workflow_job_store: JSONL 持久化 job 审计历史 + 跨进程 stale 恢复",
                   "workflow_job_store: boot id 区分跨进程 job，避免误杀当前进程长任务",
                   "workflow_job_store: heartbeat 文件判活，跨进程长任务不误判 stale",
                   "GET /api/super_agent/workflow_jobs",
                   "workflow_job_store: 完成/失败投递外部 outbox（无凭据只落本地）",
                   "App 执行器状态显示最近后台工作流 + 完成通知（30s 轮询）"],
        "reuse": "agent()/parallel()/pipeline()/phase()/log() 脚本化编排；"
                 "前台等待/后台 job、失败不伪装部分成功、owner 隔离。",
        "risk": "SA 已有 parallel_delegate；先做内部适配，不引入 JS 执行沙箱的额外攻击面。",
    },
    {
        "id": "agent_team",
        "phase": "P2",
        "status": "implemented",
        "title": "Team Task DAG → SA 团队任务板",
        "dsh_packages": ["dsh-agent-team", "dsh-tool-agent-team"],
        "sa_target": ["dgtf_super_agent/src/dgtf_arch/team_engine.py",
                      "dgtf_super_agent/src/task_queue.py"],
        "landed": ["team_tasks.py: create/list/claim/complete/block + CAS revision",
                   "blocked_by 依赖与 owner 隔离",
                   "GET/POST /api/super_agent/team_tasks",
                   "autonomous.team_task 工具（standard/deep，fast 不暴露）"],
        "reuse": "共享任务 DAG、CAS 认领、blocked_by 依赖、成员消息、owner 隔离。",
        "risk": "SA 当前 team_engine 的 plan 结构不同，需双写/迁移。",
    },
    {
        "id": "spill",
        "phase": "P2",
        "status": "implemented",
        "title": "Spill Policy → SA 大输出落盘",
        "dsh_packages": ["dsh-spill-local", "dsh-spill-policy"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py"],
        "landed": ["spill.py: 超阈值工具输出落盘 dgtf_memory/spill + 预览",
                   "autonomous: tool_result 带 spill_path/spill_bytes",
                   "App 运行视图显示大输出已落盘路径与大小"],
        "reuse": "超过 inline token 预算的工具结果落盘，模型只拿预览与路径；"
                 "需要时再用 read_file 读取，避免上下文被一次大输出挤爆。",
        "risk": "落盘内容仍受工作区权限约束；不能把密钥/敏感文件写入 spill。",
    },
    {
        "id": "session",
        "phase": "P2",
        "status": "implemented",
        "title": "Session Format/Projection/Query → SA 会话存档",
        "dsh_packages": ["dsh-session", "dsh-session-format",
                         "dsh-session-persistence-jsonl", "dsh-session-query-sqlite",
                         "dsh-session-projection"],
        "sa_target": ["dgtf_super_agent/src/runstore.py",
                      "dgtf_super_agent/src/history.py"],
        "landed": ["session_projection.py: project_history / compact_history",
                   "agent_console.build_history_payload: 保留最近 8 条，旧历史压成稳定摘要",
                   "GET /api/super_agent/session_projection",
                   "GET /api/super_agent/sessions/query（分页 + 搜索）"],
        "reuse": "事件日志 + 投影 + SQLite 查询；压缩/目标/用量投影均从事件 fold 出来。",
        "risk": "历史 run.json 不能破坏；以只读适配器导入，不重写旧存档。",
    },
    {
        "id": "output_retention",
        "phase": "P2",
        "status": "implemented",
        "title": "Output Retention → SA 运行数据清理",
        "dsh_packages": ["dsh-output-retention", "dsh-spill-local"],
        "sa_target": ["dgtf_super_agent/src/retention.py"],
        "landed": ["retention.py: spill 按数量/天数清理 + 审批历史保留 pending",
                   "retention.py: workflow live heartbeat 文件按数量/天数清理",
                   "workflow_job_store.reconcile: stale job 同步删除 heartbeat",
                   "server 启动自动 sweep",
                   "GET/POST /api/super_agent/retention 查看/手动清理"],
        "reuse": "限制 spill 文件数量/天数，保留 pending 审批，防长期运行磁盘膨胀；"
                 "只清理 SA 自己生成的固定目录，不碰用户产物/会话存档。",
        "risk": "不能误删用户产物；只匹配 spill-*.txt 与 approvals.json。",
    },
    {
        "id": "agent_instructions",
        "phase": "P2",
        "status": "implemented",
        "title": "Agent Instructions → SA 项目指令自动加载",
        "dsh_packages": ["dsh-agent-instructions"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py"],
        "landed": ["agent_instructions.py: AGENTS.md/.agents/AGENTS.md/CLAUDE.md 加载与字节上限",
                   "autonomous: 项目指令合并进 instructions，start 事件带 instruction_files",
                   "App 启动行显示已加载项目指令文件"],
        "reuse": "自动读取项目级 AGENTS.md/CLAUDE.md，和用户配置 instructions 合并；"
                 "有字节上限，不读取密钥文件。",
        "risk": "项目指令属于动态/受信内容，不能替代 system 安全边界。",
    },
    {
        "id": "user_questions",
        "phase": "P2",
        "status": "implemented",
        "title": "User Questions → SA 人工提问通道",
        "dsh_packages": ["dsh-user-questions", "dsh-tool-ask-user"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py",
                      "dgtf_app/static/app.js"],
        "landed": ["autonomous.ask_user 工具：HumanChannel 提问并等待答复",
                   "question_requested / question_answered 事件",
                   "App 运行视图内嵌输入框，答复后继续 Agent"],
        "reuse": "Agent 在不确定或需决策时向用户提问；问题持久化，可跨轮/恢复；"
                 "超时/拒绝明确失败，不假装已获得答复。",
        "risk": "阻塞等待会占用工具循环；必须有超时和拒绝路径。",
    },
    {
        "id": "time_context",
        "phase": "P2",
        "status": "implemented",
        "title": "Time Context → SA 动态时间注入",
        "dsh_packages": ["dsh-time-context"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py"],
        "landed": ["time_context.py: 本地时间/时区/UTC 偏移/星期上下文",
                   "autonomous: 时间上下文注入 user 动态段，不破坏 system 前缀缓存"],
        "reuse": "当前时间作为动态用户上下文注入，避免模型把相对时间/星期/时区判断错；"
                 "system prompt 保持稳定以命中前缀缓存。",
        "risk": "时间属于动态内容，不能写进 system；否则每轮只命中不了缓存。",
    },
    {
        "id": "plan_mode",
        "phase": "P2",
        "status": "implemented",
        "title": "Plan Mode → SA 计划审阅",
        "dsh_packages": ["dsh-plan-mode", "dsh-tool-ask-user"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py",
                      "dgtf_app/static/app.js"],
        "landed": ["autonomous: plan_only 只读工具面 + Plan Mode system prompt",
                   "autonomy_driver: plan_only 使命强制 read-only / 不写工作区",
                   "autonomy_driver.approve_plan: 计划→读写执行闭环",
                   "autonomy_driver.reject_plan: 计划拒绝并持久化 plan_status",
                   "autonomy_driver.plans + GET /api/super_agent/plans：跨进程计划恢复",
                   "App 自主任务新增「只出计划」+「用此计划执行」+「拒绝计划」"],
        "reuse": "先探索/出计划，用户 Approve 才执行；Keep planning 反馈回路。",
        "risk": "SA 已有 plan 字段但无强制闸门，需要 UI 审批后才能改执行语义。",
    },
    {
        "id": "subagent",
        "phase": "P2",
        "status": "implemented",
        "title": "Subagent Continuation → SA 可继续子 Agent",
        "dsh_packages": ["dsh-subagent", "dsh-tool-subagent"],
        "sa_target": ["dgtf_super_agent/src/autonomous.py"],
        "landed": ["subagent_store.py: 子 Agent 对话持久化",
                   "delegate_task 返回 subagent_id",
                   "resume_delegate 工具：沿用上下文继续子 Agent"],
        "reuse": "子 Agent 不只是单次调用；保留上下文后可继续派工，"
                 "避免重新读取相同证据。",
        "risk": "子 Agent 对话会增长；需限制消息条数并复用 prune。",
    },
    {
        "id": "jobs",
        "phase": "P2",
        "status": "implemented",
        "title": "Jobs Registry → SA 后台任务",
        "dsh_packages": ["dsh-jobs", "dsh-jobs-local", "dsh-tool-jobs"],
        "sa_target": ["dgtf_super_agent/src/jobs.py",
                      "dgtf_super_agent/src/autonomous.py"],
        "landed": ["job_registry.py: create/update/get/list/cancel + owner 隔离",
                   "GET/POST /api/super_agent/jobs",
                   "workflow 后台 job 自动登记到统一 registry（启动/完成/失败/取消）",
                   "shell 后台 job 自动登记（启动/完成/停止/关闭）",
                   "App 执行器状态显示统一后台任务",
                   "acceptance 报告聚合 jobs"],
        "reuse": "统一 job id/owner 隔离/轮询/取消/完成监听；后台 workflow 与长命令共用。",
        "risk": "SA 已有 shell job 与 mission 两套 id，先加兼容映射。",
    },
    {
        "id": "mcp",
        "phase": "P2",
        "status": "implemented",
        "title": "MCP Manager/Resources → SA 外部工具",
        "dsh_packages": ["dsh-mcp-client", "dsh-mcp-manager", "dsh-mcp-resources"],
        "sa_target": ["dgtf_super_agent/src/mcp_client.py"],
        "landed": ["mcp_client.inventory: 启停 server 并列出 tools/resources/prompts",
                   "mcp_manager: 长期持有 clients，start/list/stop/reload",
                   "MCP resources_list/read、prompts_list/get 已注册为 Agent 工具",
                   "GET /api/super_agent/mcp/inventory",
                   "GET/POST /api/super_agent/mcp/manager",
                   "App MCP 测试同时展示工具/资源/提示数量"],
        "reuse": "MCP server 生命周期、资源/提示清单、工具名冲突与超时。",
        "risk": "SA 已有 MCP client，先补 resources 与 manager 生命周期，不改协议。",
    },
]


def _load_snapshot() -> dict:
    try:
        return json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _package_families(packages):
    families = {}
    for p in packages or []:
        name = str(p.get("name") or "")
        if not name:
            continue
        short = name.split("/")[-1]
        if short.startswith("dsh-client-ui-"):
            fam = "ui"
        elif short.startswith(("dsh-tool-", "dsh-agent-tool-")):
            fam = "tools"
        elif short.startswith(("dsh-session", "dsh-compaction", "dsh-token-meter",
                               "dsh-system-prompt", "dsh-spill", "dsh-output-retention")):
            fam = "context"
        elif short.startswith(("dsh-goal", "dsh-workflow", "dsh-jobs", "dsh-plan",
                               "dsh-agent-loop", "dsh-agent-preset", "dsh-agent-team",
                               "dsh-subagent", "dsh-ralph")):
            fam = "orchestration"
        elif short.startswith(("dsh-skill",)):
            fam = "skills"
        elif short.startswith(("dsh-permission", "dsh-sandbox", "dsh-user-approval",
                               "dsh-user-questions", "dsh-authorization")):
            fam = "permissions"
        elif short.startswith(("dsh-mcp", "dsh-web", "dsh-office", "dsh-llm",
                               "dsh-deepseek", "dsh-api")):
            fam = "integrations"
        elif short.startswith(("dsh-storage", "dsh-atomic", "dsh-fs", "dsh-http",
                               "dsh-credentials", "dsh-home", "dsh-cmdline",
                               "dsh-host-", "dsh-desktop", "dsh-acp", "dsh-headless")):
            fam = "infra"
        else:
            fam = "other"
        families[fam] = families.get(fam, 0) + 1
    return families


def _imported_skills() -> list:
    rows = []
    try:
        for d in sorted(SKILLS_DIR.iterdir()):
            meta = d / "_dsh_meta.json"
            if not d.is_dir() or not meta.is_file():
                continue
            try:
                m = json.loads(meta.read_text(encoding="utf-8"))
            except Exception:
                m = {}
            rows.append({
                "name": d.name,
                "title": _skill_title(d / "SKILL.md"),
                "dsh_package": m.get("source_package") or "",
                "dsh_version": m.get("dsh_version") or "",
                "sha256": m.get("sha256") or "",
            })
    except Exception:
        pass
    return rows


def _skill_title(p: Path) -> str:
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("#"):
                return line.strip("# ").strip()[:200]
    except Exception:
        pass
    return ""


def _plugin_graph(snapshot=None) -> dict:
    snap = snapshot if snapshot is not None else _load_snapshot()
    pg = snap.get("plugin_graph") or {}
    global_sources = []
    for src in pg.get("global_sources") or []:
        rows = src.get("rows") or []
        global_sources.append({
            "kind": src.get("kind") or "",
            "path": src.get("path") or "",
            "rows": len(rows),
            "enabled": sum(1 for r in rows if not r.get("disabled")),
            "disabled": sum(1 for r in rows if r.get("disabled")),
            "with_config": sum(1 for r in rows if r.get("has_config")),
            "plugins": [{"id": r.get("id") or "", "name": r.get("name") or "",
                         "disabled": bool(r.get("disabled")),
                         "has_config": bool(r.get("has_config"))}
                        for r in rows[:80]],
        })
    preset_sources = []
    for src in pg.get("preset_sources") or []:
        p = str(src.get("path") or "")
        fname = p.split("/")[-1]
        name = fname.replace(".patch.yml", "").replace(".patch.yaml", "")
        rows = src.get("rows") or []
        preset_sources.append({
            "name": name,
            "path": p,
            "rows": len(rows),
            "plugins": [{"id": r.get("id") or "", "name": r.get("name") or "",
                         "disabled": bool(r.get("disabled"))}
                        for r in rows[:80]],
        })
    return {
        "bundles": pg.get("bundles") or [],
        "global_sources": global_sources,
        "global_plugin_rows": sum(x["rows"] for x in global_sources),
        "session_presets": preset_sources,
        "session_preset_names": [x["name"] for x in preset_sources],
        "session_preset_rows": sum(x["rows"] for x in preset_sources),
    }


def _source_text(snap, kind, suffix=""):
    for src in (snap.get("plugin_graph") or {}).get("global_sources") or []:
        if kind and src.get("kind") != kind:
            continue
        p = str(src.get("path") or "")
        if suffix and not p.endswith(suffix):
            continue
        return str(src.get("text") or "")
    return ""


def _grab_int(text, key, default=None):
    m = re.search(r"(?m)^\s*" + re.escape(key) + r"\s*:\s*(\d+)\s*$", text or "")
    return int(m.group(1)) if m else default


def _runtime_policies(snap) -> dict:
    """从 DSH 全局插件行提取 SA 可直接对齐的关键运行参数。"""
    base = _source_text(snap, "base", "dsh-base/cordis.patch.yml")
    profile = _source_text(snap, "profile")
    pruner = {
        "threshold_chars": _grab_int(base, "thresholdChars"),
        "head_chars": _grab_int(base, "headChars"),
        "tail_chars": _grab_int(base, "tailChars"),
    }
    presets = []
    m = re.search(r"(?ms)^\s*- id:\s*permission\b.*?(?=^\s*- id:|\Z)", base)
    if m:
        block = m.group(0)
        pm = re.search(r"(?ms)^\s+presets:\s*$\n(.*)", block)
        if pm:
            cur = None
            for line in pm.group(1).splitlines():
                nm = re.match(r"^\s{10}([A-Za-z0-9_-]+):\s*$", line)
                if nm:
                    cur = {"name": nm.group(1), "sandbox": "", "approval": ""}
                    presets.append(cur)
                    continue
                sm = re.match(r"^\s+sandbox:\s*(\S+)", line)
                am = re.match(r"^\s+approval:\s*(\S+)", line)
                if cur is not None and sm:
                    cur["sandbox"] = sm.group(1)
                if cur is not None and am:
                    cur["approval"] = am.group(1)
    goal = {"max_goal_rounds": _grab_int(base, "defaultMaxGoalRounds", 256)}
    reg = {}
    for key in ("default", "selectedDefault"):
        m2 = re.search(r"(?m)^\s*" + key + r":\s*([A-Za-z0-9_-]+)\s*$", profile or "")
        if m2:
            reg[key] = m2.group(1)
    model = {}
    m3 = re.search(r"(?ms)^\s*- id:\s*agent-default-model\b.*?(?=^\s*- id:|\Z)",
                   base)
    if m3:
        for key in ("provider", "model", "reasoningEffort"):
            mm = re.search(r"(?m)^\s*" + key + r":\s*([^\s#]+)", m3.group(0))
            if mm:
                model[key] = mm.group(1)
    return {
        "tool_result_pruner": pruner,
        "permission_presets": presets,
        "goal": goal,
        "agent_preset_registry": reg,
        "default_model": model,
    }


def inventory(root=None) -> dict:
    snap = _load_snapshot()
    packages = snap.get("packages") or []
    dsh = snap.get("dsh") or {}
    profile = snap.get("profile") or {}
    try:
        from dgtf_super_agent.src.skill_library import summary as _skill_sum
        sa_skills = _skill_sum(root or ROOT)
    except Exception:
        sa_skills = {"n": 0, "skills": []}
    imported = _imported_skills()
    try:
        from dgtf_super_agent.src.context_budget import load_policy as _load_ctx
        sa_context_policy = _load_ctx()
    except Exception:
        sa_context_policy = {}
    return {
        "ok": True,
        "snapshot": str(SNAPSHOT),
        "dsh": {
            "version": dsh.get("version") or "",
            "install_root": dsh.get("install_root") or "",
            "runtime": dsh.get("runtime_versions") or {},
        },
        "package_count": int(snap.get("package_count") or len(packages)),
        "package_families": _package_families(packages),
        "bundled_skills": snap.get("bundled_skills") or [],
        "imported_skills": imported,
        "imported_skill_count": len(imported),
        "sa_experience_skills": {
            "n": int((sa_skills or {}).get("n") or 0),
            "capacity": (sa_skills or {}).get("capacity"),
        },
        "profile": {
            "root": profile.get("root") or "",
            "patch_path": profile.get("patch_path") or "",
        },
        "plugin_graph": _plugin_graph(snap),
        "runtime_policies": _runtime_policies(snap),
        "sa_context_policy": sa_context_policy,
        "reuse_matrix": REUSE_MATRIX,
        "next_actions": [
            "P1-1：goal-round/plan/permission/subagent/jobs 已收口；下一步做跨进程 job 恢复执行。",
            "P1-2：compaction 以 model-free 工具结果剪枝 + 会话历史摘要收口；如需 LLM 摘要可作为可选增强。",
            "P1-3：MCP manager 与资源/提示已收口；下一步补资源变更通知。",
            "阶段验收：复用矩阵 implemented=18 / partial=0 / planned=0。",
        ],
    }


def status() -> dict:
    inv = inventory()
    return {
        "ok": bool(inv.get("ok")),
        "dsh_version": (inv.get("dsh") or {}).get("version"),
        "package_count": inv.get("package_count"),
        "global_plugin_rows": (inv.get("plugin_graph") or {}).get("global_plugin_rows"),
        "session_presets": (inv.get("plugin_graph") or {}).get("session_preset_names"),
        "runtime_policies": inv.get("runtime_policies"),
        "sa_context_policy": inv.get("sa_context_policy"),
        "imported_skills": [x.get("name") for x in inv.get("imported_skills") or []],
        "implemented": [x["id"] for x in REUSE_MATRIX if x.get("status") == "implemented"],
        "partial": [x["id"] for x in REUSE_MATRIX if x.get("status") == "partial"],
        "planned": [x["id"] for x in REUSE_MATRIX if x.get("status") == "planned"],
        "next_actions": inv.get("next_actions"),
    }
