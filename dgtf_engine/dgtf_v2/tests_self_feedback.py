# -*- coding: utf-8 -*-
import json
from dgtf_v2.self_feedback import collect_feedback, candidates
P=[];F=[]
def ck(n,ok,info=""):
 (P if ok else F).append(n);print(("PASS " if ok else "FAIL ")+n+(" :: "+str(info) if info and not ok else ""))
def pack(bthreads=2,third=True,du=None,clean=True,left=0,res=0,prov=2,acts=1,dec=True,flags=None):
 return {"id":"R1","quality":{"flags":flags or []},
  "views":{"0":{"candidates":[{},{}]},"1":{"sub_questions":[{"citations":["W1"]}]},
   "both":{"threads":[{}]*bthreads,"adjudications":[],
   "collision":"c" if third else "","manifest":"m" if third else "",
   "duel_suspensions":du or []},
   "all":{"meta_closure":{"clean":clean,"leftover":left},
    "residual_risks":[{}]*res,"provenance":[{}]*prov,
    "actions":[{}]*acts,"decision":"d" if dec else ""}}}
def test():
 s=collect_feedback(pack()); ck("signals both",s["both"]["threads"]==2)
 ck("signals all",s["all"]["clean"] is True)
 ck("no candidate clean",candidates(pack())==[])
 c=candidates(pack(bthreads=3,third=False,du=[{"status":"unstable"}]))
 ck("both unresolved rounds",any(x["action"].get("key")=="rounds_delta" for x in c),c)
 ck("both thinking",any(x["action"].get("key")=="thinking_hint" for x in c))
 c2=candidates(pack(clean=False,left=2,flags=["all_closure_gaps"]))
 ck("all closure rounds",any(x["action"].get("key")=="rounds_delta" and x["action"].get("layer")=="all" for x in c2),c2)
 c3=candidates(pack(res=1,flags=["core_audit_gaps"]))
 ck("all residual carve",any(x["action"].get("key")=="carve_first" for x in c3),c3)
 c4=candidates(pack(acts=0))
 ck("actions hint",any(x["action"].get("key")=="action_hint" for x in c4),c4)
 ck("json",json.dumps(c4,ensure_ascii=False).startswith("["))
 ck("deterministic",candidates(pack(clean=False))==candidates(pack(clean=False)))
 ck("no content",all(k not in json.dumps(c4,ensure_ascii=False) for k in ("answer_text","verdict_claim")))
 p01=pack();p01["views"]["0"]={"candidates":[],"amps":[],"duty":{"S":.2},"quality_flags":["self_check"]};p01["views"]["1"]={"sub_questions":[],"duty":{"S":.2},"quality_flags":["p"]}
 c01=candidates(p01)
 ck("0 rounds",any(x["action"].get("key")=="rounds_delta" and x["action"].get("layer")=="0" for x in c01))
 ck("0 carve",any(x["action"].get("key")=="carve_first" and "0" in (x["action"].get("layers") or []) for x in c01))
 ck("0 thinking",any(x["action"].get("key")=="thinking_hint" for x in c01))
 ck("1 rounds",any(x["action"].get("key")=="rounds_delta" and x["action"].get("layer")=="1" for x in c01))
 # [扩展信号] 质量/预算/EML/claim/证据 必须真实进 signals
 pe=pack(); pe.update({"quality":{"answer_ready":False,"process_ready":False,
  "answer_quality":"unverified","coverage":0.2,"tri_ratio":0.1,
  "decision_actions":0,"not_do":0,"answer_gates":{"verdict":"caveat",
  "relevance":"ok","agreement":"low"},"flags":["all_candidate_drift"]},
  "budget":{"used_tokens":12345,"hard_hit":True},
  "playbook":{"mode":"on","used":[{"id":"x"}],"applied":[{"id":"x","action":{"key":"rounds_delta"}}],
   "gated_out":[],"promoted":[],"retired":[],"strengthen":{"strengthened":1,"negative":0}},
  "claim_gaps":{"resolved":1,"unresolved":2},
  "external_anchor":{"anchors":3,"claims":2,"summary":{"supported":1,"conflicted":1,"unmatched":0}}})
 se=collect_feedback(pe)
 ck("signals quality",se["quality"]["answer_ready"] is False)
 ck("signals budget",se["budget"]["hard_hit"] is True)
 ck("signals eml",se["eml"]["applied_n"]==1)
 ck("signals claim",se["claim_gaps"]["unresolved"]==2)
 ck("signals evidence",se["evidence"]["conflicted"]==1)
 ce=candidates(pe)
 ck("answer not ready candidate",any(x["cond"].get("issue")=="answer_not_ready" for x in ce),ce)
 ck("budget hard hit candidate",any(x["cond"].get("issue")=="budget_hard_hit" for x in ce),ce)
 ck("claim gaps candidate",any(x["cond"].get("issue")=="claim_gaps_unresolved" for x in ce),ce)
 ck("evidence conflict candidate",any(x["cond"].get("issue")=="external_evidence_conflict" for x in ce),ce)
 print();print("PASS %d / FAIL %d"%(len(P),len(F)));return 1 if F else 0
if __name__=="__main__": raise SystemExit(test())
