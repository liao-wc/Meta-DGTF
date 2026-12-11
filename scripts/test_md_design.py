# -*- coding: utf-8 -*-
"""v2 产物报告判据：结论先行 + 编号节齐 + legacy 配对。

2026-12-12 修：
  原第 12 行写死 `assert '本次运行未形成可读结论' in txt`。
  这句话是 report_v2.py:56 的**兜底措辞**，只在「没形成结论」时出现。
  样本一旦换成一次正常成功的运行（有可读结论），这句必然不在 ⇒ 判据假红。
  这是把「某次运行恰好失败」的偶然特征当成了报告结构的必备项。

  改成**三态**，两处都判、不弱化：
    1. 产物层：编号节标题全 + `.legacy.md` 配对（原样保留）
    2. 产物层：结论**要么可读、要么明确兜底**（二选一，不许两头空）
    3. 源码层：兜底措辞仍必须在 report_v2.py 里（防有人删了兜底又不留痕）
"""
import re
from pathlib import Path

ROOT = Path('.').resolve()
SRC = ROOT / 'dgtf_engine/dgtf_v2/report_v2.py'
s = SRC.read_text(encoding='utf-8')

# ---- 源码层：骨架 + 兜底措辞都得在 ----
for k in ('# Meta-DGTF', 'v2 产物报告', '## 0. 一页摘要', '## 3. 四层发现',
          '## 7. 追溯'):
    assert k in s, k
assert '本次运行未形成可读结论' in s, 'report_v2.py 丢了无结论兜底措辞'

# ---- 产物层：取最新一份样本 ----
mds = sorted((ROOT / 'outputs').glob('*V2报告验证2.md'),
             key=lambda p: p.stat().st_mtime, reverse=True)
assert mds, 'no sample md'
txt = mds[0].read_text(encoding='utf-8')

for k in ('# Meta-DGTF ·', 'v2 产物报告', '## 0. 一页摘要', '## 1. 运行档案',
          '## 2. 路线与停止决策', '## 3. 四层发现', '## 7. 追溯',
          '.legacy.md'):
    assert k in txt, k

# ---- 结论三态：可读 或 明确兜底，至少其一（不许两头空）----
_FALLBACK_MARKS = ('本次运行未形成可读结论', '当前账本可支持的回答',
                   '模型综合失败')
_has_fallback = any(m in txt for m in _FALLBACK_MARKS)
_m = re.search(r'\|\s*结论\s*\|\s*([^\n|]+)', txt)
_conclusion_cell = (_m.group(1).strip() if _m else '')
# 「可读结论」= 摘要表里结论格非空，且不是兜底措辞本身
_has_readable = bool(_conclusion_cell) and not any(
    m in _conclusion_cell for m in _FALLBACK_MARKS)
assert _has_readable or _has_fallback, \
    '结论段两头空：既无可读结论也无兜底措辞（conclusion_cell=%r）' % _conclusion_cell[:80]

# ---- legacy 配对：同题旧版全文必须和正文明文不同（真留了旧版）----
legacy = mds[0].with_name(mds[0].stem + '.legacy.md')
assert legacy.exists(), 'legacy 旁路缺失：%s' % legacy.name
assert legacy.stat().st_size > 0, 'legacy 旁路为空'
assert legacy.read_bytes() != mds[0].read_bytes(), 'legacy 与正文逐字节相同（假配对）'

print('TOTAL 0 FAIL v2 product report: conclusion-first, numbered sections, '
      'legacy preserved（结论态：%s）' % ('可读' if _has_readable else '兜底'))
