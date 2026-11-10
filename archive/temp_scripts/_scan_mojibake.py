from pathlib import Path
ROOT=Path(r'D:\元DGTF-多模并行架构')
patterns=['鍏僁GTF','鏈湴','浠ｇ爜','鏂囦欢','璺緞','妫€鏌','鎿嶄綔']
exts={'.py','.ps1','.md','.yaml','.yml','.json','.js','.cmd','.bat'}
for p in ROOT.rglob('*'):
    if not p.is_file() or p.suffix.lower() not in exts: continue
    if any(x in p.parts for x in ('local_model','dgtf_memory','archive','outputs','cache','runs','.git')):
        continue
    try: s=p.read_text(encoding='utf-8',errors='ignore')
    except: continue
    hits=[x for x in patterns if x in s]
    if hits: print(p.relative_to(ROOT),hits)
