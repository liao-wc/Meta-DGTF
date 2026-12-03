# -*- coding: utf-8 -*-
"""Derive failure lessons from real failed tasks/iterations and propose skills."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_super_agent.src import skill_lifecycle as sl  # noqa: E402
from dgtf_engine.sa import self_iteration as si  # noqa: E402

TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'failure_lessons_latest.json'


def get(path, timeout=45):
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


FIXES = {
    'cancelled': ('取消/终止后状态可能悬挂',
                 'cancel 后轮询 terminal；看门狗4s强制 cancelled 并归档；retry 前确认 terminal。',
                 '任务状态=cancelled 且 retry 返回新任务'),
    'timeout': ('任务超时',
                '检查 timeout_s/后端硬超时；超时后降级或取消，不无限等待。',
                '状态为 error/cancelled 且有 timeout 原因'),
    'error': ('任务执行失败',
              '读取错误与日志尾部，定位后端/输入/权限；修复后跑最小复验。',
              '同类任务再次执行成功'),
    'failed': ('自迭代失败',
               '回滚/清理 worktree；检查测试命令与 diff；缩小改动面重试。',
               'iteration 终态 failed/rolled_back 且主分支干净'),
    'rejected': ('提案被审批拒绝',
                 '记录拒绝理由；调整方案或降级为只读观察，不重复同一提案。',
                 '新提案有明确差异与验收'),
}


def _task_lessons():
    made = []
    try:
        tasks = get('/api/tasks').get('tasks') or []
    except Exception:  # noqa: BLE001
        tasks = []
    for t in tasks:
        status = str(t.get('status') or '')
        if status not in ('error', 'cancelled', 'timeout', 'failed'):
            continue
        base = FIXES.get(status) or FIXES['error']
        symptom = '%s：%s' % (status, str(t.get('question') or '')[:120])
        cause = str(t.get('error') or t.get('stop_reason') or '')[:300]
        res = fr.record(symptom, cause, base[1], base[2],
                        source='task', source_id=str(t.get('id') or ''),
                        tags=['task', status])
        made.append({'kind': 'task', 'id': t.get('id'), 'status': status,
                     'lesson': (res.get('lesson') or {}).get('id'),
                     'deduplicated': bool(res.get('deduplicated'))})
    return made


def _iteration_lessons():
    made = []
    try:
        its = si.list_iterations(limit=50).get('iterations') or []
    except Exception:  # noqa: BLE001
        its = []
    for it in its:
        status = str(it.get('status') or '')
        if status not in ('failed', 'rejected'):
            continue
        base = FIXES.get(status) or FIXES['error']
        symptom = '%s：%s' % (status, str(it.get('hypothesis') or '')[:120])
        cause = str(it.get('error') or it.get('reason') or '')[:300]
        res = fr.record(symptom, cause, base[1], base[2],
                        source='iteration', source_id=str(it.get('id') or ''),
                        tags=['iteration', status])
        made.append({'kind': 'iteration', 'id': it.get('id'), 'status': status,
                     'lesson': (res.get('lesson') or {}).get('id'),
                     'deduplicated': bool(res.get('deduplicated'))})
    return made


def _propose_skills(made):
    out = []
    seen = set()
    for m in made:
        lid = m.get('lesson')
        if not lid or lid in seen:
            continue
        seen.add(lid)
        rows = fr.lessons('', limit=100)
        row = next((r for r in rows if r.get('id') == lid), None)
        if not row:
            continue
        res = sl.propose('失败教训：' + str(row.get('symptom') or '')[:100],
                         goal_pattern=str(row.get('symptom') or ''),
                         steps=[str(row.get('fix') or '')],
                         tools=['task_queue', 'self_iteration'],
                         verifier=str(row.get('verify') or ''),
                         provenance=['lesson:' + lid, str(row.get('source_id') or '')])
        _sid = (res.get('skill') or {}).get('id')
        if _sid:
            fr.link_skill(lid, _sid)
        out.append({'lesson': lid, 'skill': _sid,
                    'deduplicated': bool(res.get('deduplicated')),
                    'status': (res.get('skill') or {}).get('status')})
    return out


def main() -> int:
    made = _task_lessons() + _iteration_lessons()
    skills = _propose_skills(made)
    out = {'schema': 'dgtf.failure_lessons.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'derived': made, 'skills': skills,
           'summary': fr.summary(200)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'lessons': len(fr.summary(200).get('lessons') or []),
                      'new_rows': made, 'skills': skills}, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())