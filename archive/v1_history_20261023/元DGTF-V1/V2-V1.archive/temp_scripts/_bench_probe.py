from pathlib import Path
import json
p=Path('outputs/20261022_123029_用一句话说明服务账户隔离的作用.packed.json')
print(p.exists(),p.stat().st_size)
try:
 d=json.loads(p.read_text(encoding='utf-8',errors='replace')); print('KEYS',list(d)[:20]); print('ACTIONS',len(d.get('actions') or []),len(d.get('not_do') or []))
except Exception as e: print('ERR',repr(e))
