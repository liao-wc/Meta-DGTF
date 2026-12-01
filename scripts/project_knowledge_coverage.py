# -*- coding: utf-8 -*-
"""Project-domain knowledge coverage from agent_knowledge.jsonl."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOW = ROOT / 'dgtf_memory' / 'agent_knowledge.jsonl'
OUT = ROOT / 'docs' / 'reports' / 'project_knowledge_coverage_latest.json'

DOMAINS = {
    'engine': ['引擎', 'dgtf', '算法', 'v2', '推理', '模型', 'llm'],
    'app': ['app', '应用', '工作台', '面板'],
    'scripts': ['脚本', '自动化', 'tool', '工具'],
    'docs': ['文档', '报告', '规范', 'readme'],
    'artifacts': ['产物', 'packed', '输出', 'artifact'],
    'execution_backends': ['后端', '路由', '调度', 'backend', 'dispatch'],
    'dsh_mcp': ['dsh', 'mcp', 'harness', 'agent'],
    'ui_api': ['api', '接口', 'ui', '前端', '界面'],
    'conversation': ['对话', 'chat', '会话'],
    'guard': ['守护', 'guard', '看门', '巡检'],
    'xiaosa': ['小sa', '自我', 'self'],
    'learning': ['学习', '知识', 'learning', '训练'],
    'feedback': ['反馈', 'feedback', '练习'],
    'iteration': ['迭代', 'iteration', '进化', '演化'],
    'security': ['安全', '权限', '越权', 'sandbox'],
    'data': ['数据', '存储', '记忆', 'memory'],
}


def main() -> int:
    rows = []
    if KNOW.is_file():
        for ln in KNOW.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                r = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(r, dict):
                rows.append(r)
    text_rows = []
    for r in rows:
        txt = ' '.join(str(r.get(k) or '') for k in ('title', 'query', 'claim', 'content')).lower()
        text_rows.append((r, txt))
    domains = {}
    for name, kws in DOMAINS.items():
        hits = []
        for r, txt in text_rows:
            if any(k.lower() in txt for k in kws):
                hits.append({'title': str(r.get('title') or '')[:120],
                             'triage': r.get('triage')})
        _tc = {t: sum(1 for x in hits if x.get('triage') == t)
               for t in set(x.get('triage') for x in hits)}
        _applied = int(_tc.get('already_applied') or 0)
        _evaluate = int(_tc.get('evaluate') or 0)
        _strong = (_applied + _evaluate) >= 2
        domains[name] = {'count': len(hits), 'ok': len(hits) > 0,
                         'triage_counts': _tc,
                         'applied': _applied, 'evaluate': _evaluate,
                         'observe': int(_tc.get('observe') or 0),
                         'depth_ok': bool(_strong)}
    missing = [d for d, v in domains.items() if not v['ok']]
    depth_missing = [d for d, v in domains.items() if not v['depth_ok']]
    out = {'schema': 'dgtf.project_knowledge_coverage.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'knowledge_rows': len(rows), 'domains': domains,
           'covered': len(domains) - len(missing), 'total': len(domains),
           'missing': missing,
           'depth_covered': len(domains) - len(depth_missing),
           'depth_missing': depth_missing,
           'coverage_ratio': round((len(domains) - len(missing)) / max(1, len(domains)), 3),
           'depth_ratio': round((len(domains) - len(depth_missing)) / max(1, len(domains)), 3)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])
    return 0


if __name__ == '__main__':
    sys.exit(main())