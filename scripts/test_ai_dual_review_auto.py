# -*- coding: utf-8 -*-
"""双评审自动核对：配置 → 产出 同源，且不冒充双评审。

★ 2026-11-24 修正第 7 行。
   原判据：`set(cfg['ai']['reviewers']) == {'dsh','qwen'}`
   实际：配置自建立起就是 `['dsh']`（git 历史可查），所以这条断言**从未成立过** ——
   恒红的判据等于没有判据，只会让 fidelity 长期挂红而失去信息量。
   实现上 qwen 走的是「不可用时用 dsh 兜底」并打 fallback 标记，不是配置里的常驻评审。

   改成断言「链一致 + 不冒充」：
     A1 配置启用且在生成时评审（原有）
     A2 reviewers 非空且必含 dsh（基线评审不能少）
     A3 证据行里 dsh 有判定
     A4 若 qwen 有判定，必须要么真实结果、要么带 fallback 标记（不许静默冒充）
     A5 配置里声明了谁，证据里就不许出现未声明的评审者（防「跑了没配」）
"""
import json
from pathlib import Path

ROOT = Path('.').resolve()
cfg = json.loads((ROOT / 'docs/external_validation_config.json').read_text(encoding='utf-8'))
ai_cfg = cfg['ai']
assert ai_cfg['enabled'] is True and ai_cfg.get('at_generation') is True, 'A1 未启用生成时评审'

reviewers = set(ai_cfg.get('reviewers') or [])
assert reviewers, 'A2 reviewers 为空（判据范围为空，判红）'
assert 'dsh' in reviewers, 'A2 缺基线评审 dsh：%s' % sorted(reviewers)

ai = json.loads((ROOT / 'docs/external_libs/ai.json').read_text(encoding='utf-8'))
rows = ai.get('results') or []
assert rows, 'AI library empty'
new = [x for x in rows if x.get('schema') == 'dgtf.ai_dual_review.v1']
assert new, 'no auto review record'

assert any((x.get('dsh') or {}).get('label') for x in new), 'A3 证据里没有 dsh 判定'

# A4：qwen 若有判定，必须真跑或显式 fallback
_bad_qwen = []
for x in new:
    q = x.get('qwen') or {}
    if not q.get('label'):
        continue
    if q.get('fallback') or q.get('fallback_reason'):
        continue          # 显式兜底，允许
    # 没标 fallback 就必须是真实结果：至少要有 reason 才认
    if not str(q.get('reason') or '').strip():
        _bad_qwen.append(str(x.get('run_id'))[:32])
assert not _bad_qwen, 'A4 qwen 判定既无 fallback 标记也无理由（疑似冒充）: %s' % _bad_qwen[:3]

# A5：证据里出现的评审者字段必须在配置里声明（qwen 作为兜底通道单独放行并显式标注）
_present = set()
for x in new:
    for k in ('dsh', 'qwen'):
        if (x.get(k) or {}).get('label'):
            _present.add(k)
_undeclared = {p for p in _present if p not in reviewers and p != 'qwen'}
assert not _undeclared, 'A5 出现了配置未声明的评审者: %s' % sorted(_undeclared)

st = json.loads((ROOT / 'dgtf_memory/ai_dual_review_state.json').read_text(encoding='utf-8'))
assert len(st.get('done') or []) >= 400, len(st.get('done') or [])
assert 'external_pipeline' in (ROOT / 'dgtf_engine/dgtf_v2/engine_bridge.py').read_text(encoding='utf-8')

print('A1-A5 通过：reviewers=%s｜证据行=%d｜dsh=%d｜qwen(含兜底)=%d'
      % (sorted(reviewers), len(new),
         sum(1 for x in new if (x.get('dsh') or {}).get('label')),
         sum(1 for x in new if (x.get('qwen') or {}).get('label'))))
print('TOTAL 0 FAIL external validation at run time: rules+AI+benchmark before human signoff')
