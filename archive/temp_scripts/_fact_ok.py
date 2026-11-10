from dgtf_v2.fact_flow import FactCard
for gaps in [["no_official_source","uncovered:q"],["no_official_source"],["conflict_unresolved"]]:
 c=FactCard(status='answered',answer='x',gaps=gaps)
 print(gaps,c.ok)
