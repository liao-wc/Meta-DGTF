# -*- coding: utf-8 -*-
"""终写：把 _patch_20261116_ds_noguide.py 的输出行修成单行转义。"""
from pathlib import Path
p = Path("_patch_20261116_ds_noguide.py")
lines = p.read_text(encoding="utf-8").splitlines()
out = []
skip = 0
for i, ln in enumerate(lines):
    if skip:
        skip -= 1
        continue
    if ln.startswith('out = t.encode("utf-8").replace(b"'):
        out.append('out = t.encode("utf-8").replace(b"\\n", b"\\r\\n")')
        skip = 2          # 跳过被折断的两行
        continue
    out.append(ln)
p.write_text("\n".join(out) + "\n", encoding="utf-8")
print("fixed output line")
