# -*- coding: utf-8 -*-
"""导入外部盲评 JSON；只做格式/独立性校验，不伪造评分。

用法：
  python scripts/import_external_blind_review.py path/to/review.json
"""
import hashlib, json, sys
from pathlib import Path

ROOT = Path('.').resolve()
DEFAULT_ANS = ROOT / 'outputs/20261105_150202_如何理解创造与秩序的关系.packed.json'
ANS = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_ANS
if not ANS.is_absolute():
    ANS = ROOT / ANS


def main() -> int:
    if len(sys.argv) < 2:
        print('用法: python scripts/import_external_blind_review.py <review.json>')
        return 2
    src = Path(sys.argv[1])
    review = json.loads(src.read_text(encoding='utf-8-sig'))
    d = json.loads(ANS.read_text(encoding='utf-8'))
    ans = str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
    sha = hashlib.sha256(ans.encode('utf-8')).hexdigest()
    required = ('reviewer', 'independent', 'blind', 'scores', 'verdict')
    missing = [k for k in required if k not in review]
    assert not missing, 'missing: %s' % missing
    assert review['independent'] is True, '独立盲评必须 independent=true'
    assert review['blind'] is True, '盲评必须 blind=true'
    assert str(review.get('answer_sha256') or '') == sha, (
        'answer_sha256 不匹配：需要评审的是当前答案，sha256=%s' % sha)
    scores = review['scores']
    for k in ('direct_answer', 'falsifier_specific', 'residual_risks',
              'unknowns_marked', 'process_not_answer'):
        assert 1 <= int(scores[k]) <= 5, (k, scores.get(k))
    out = {
        'schema': 'dgtf.external_blind_review.v1',
        'source': src.name,
        'answer_source': ANS.name,
        'answer_sha256': sha,
        'review': review,
        'confirmed': True,
    }
    (ROOT / 'docs/external_blind_review_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('OK 外部盲评已导入 docs/external_blind_review_latest.json')
    print('reviewer=%s independent=%s blind=%s' % (
        review['reviewer'], review['independent'], review['blind']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
