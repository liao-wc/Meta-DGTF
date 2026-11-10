import sys,json
sys.path.insert(0,'bench')
import bench_score as b
p='outputs/20261022_113206_元DGTF是什么？.packed.json'
packed,path=b._packed_for(p)
print('PACKED',bool(packed),path)
print('STRUCT',b.score_actions(packed.get('actions') if packed else None, packed.get('not_do') if packed else None))
