import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); base='https://127.0.0.1:8765'
def post(path, payload):
 req=urllib.request.Request(base+path+'?t='+urllib.parse.quote(t), data=json.dumps(payload,ensure_ascii=False).encode('utf-8'), headers={'Content-Type':'application/json'}, method='POST')
 with urllib.request.urlopen(req,timeout=30,context=ctx) as r: return json.loads(r.read())
resolve = {
'prop-1792647593497-50346c':'probe_link_dangling 属 E4 设计性留痕；误报硬化提案 024a9e 已 applied(commit 0282bbf)；源跑已回收，当前 V1.30 不再作为阻断问题。',
'prop-1792647593483-4f48c1':'thinking_hint 已在 playbook L0022 active(n_ev=21)，10-22 11:32 V1.30 真跑 used/applied=true；无需重复应用。',
'prop-1792647593499-c440fb':'config_hint 已在 playbook L0024 active(n_ev=18)，10-22 11:32 V1.30 真跑 used/applied=true；无需重复应用。',
'prop-1792647593504-ed0929':'V1.30 已增加 expand_imbalanced_benign 分支并改变判定；近期真跑未复现旧 expand_imbalanced，源产物已回收。',
'prop-1792647593507-261625':'同 probe_link_dangling：E4 只留痕设计 + 误报硬化已 applied(commit 0282bbf)，当前不再阻断。',
'prop-1792647593514-1a8095':'10-22 11:32 V1.30 完整预算真跑 all_closure.ok=True、gaps=[]；10-21 薄跑缺项已不复现。',
'prop-1792647593519-d81190':'引擎判定 structural diversity 为结构性一致非坍缩；同题变体已 applied(commit 0282bbf)，当前为良性读数。',
'prop-1792647593512-3526fa':'复述检测已改主判据 _sim3 并修复 rephrase_ratio 显示吞值；无 source_run，近期真跑未复现。',
'prop-1792647593518-2b53a4':'常驻消费已验证：agent_daemon.log 2278+行、cycle>=114、results 落盘；state=stopped 是手动 stop，非失败。',
'prop-1792647593517-1e9927':'同 ing_rephrased_direct：_sim3 主判据已上线，近期真跑未复现。',
'prop-1792647593525-af4cf4':'E3 语义双查已接线(CHANGELOG 2610-2613)；编号对只是必要条件；当前 V1.30 未复现。',
'prop-1792647593529-cb05cb':'actions schema 接线与硬约束修复已落地(CHANGELOG 4488-4497/4612-4618)，近期真跑未复现 action_incomplete。',
'prop-1792647593530-a9183d':'not_do schema 接线修复已落地(CHANGELOG 4430-4438/4612-4618)，近期真跑未复现 not_do_missing。',
'prop-1792647593482-92f2fc':'carve_first 已在 playbook L0020 active(n_ev=24)，10-22 11:32 V1.30 真跑 used/applied=true；无需重复应用。',
'prop-1792647593481-94b3aa':'rounds_delta 已在 playbook L0018 active(n_ev=21)，10-22 11:32 V1.30 真跑 used/applied=true；无需重复应用。',
}
reject = {
'prop-1792647593485-1135dd':'action_hint 候选证据不足，但当前 action_hint 相关 flag 属旧跑；按 EML 晋升闸不人工 force，待后续有自然证据再重开。',
'prop-1792647593505-60d405':'position_all_same_structural 为结构性一致（why 多样）非坍缩；源跑回收，历史多次 expired。',
'prop-1792647593503-d2f46d':'candidates_backfilled 是自省留痕（候选后补），非缺陷；无 source_run，不可复现。',
'prop-1792647593508-45d034':'too_many_amp_candidates 在 0/1 层锚点收敛时偏高属正常；both/all 才关注，判为良性。',
'prop-1792647593511-25c91b':'当前配置 web_enabled=true 时 tools_calls=4 已复现；原 detail 为 web_enabled=false 的预期 0 调用，属旧配置。',
'prop-1792647593510-e97115':'all_closure_unavailable 是 route 裁层时的预期读数；route=0 真跑必然出现，非缺陷。',
'prop-1792647593509-2ccc48':'unsaid_overused 是自省阈值诊断，且高置信已回写为动作；阈值可配，本次为诊断读数。',
'prop-1792647593513-50ce99':'no_amp_at_all 按上游空/开关关/确实无可通约分派，非判断缺陷；近期 V1.30 未复现。',
'prop-1792647593520-03e3cf':'unsaid_overused(5) 为诊断读数；源跑已回收，无源不可复现。',
'prop-1792647593526-414c84':'unsaid_overused(7) 为诊断读数；源跑已回收，无源不可复现。',
'prop-1792647593527-e4bff4':'expand_imbalanced_benign 引擎判定为良性（另一边输出足够多，问题性质决定），非失败。',
'prop-1792647593500-566e00':'产物文本逐字来自 smoke_test.py 夹具，属闸前遗留；队列闸已过滤 mock/夹具文本。',
}
plans = {
'prop-1792647593498-d30bf5':'文件：元DGTF-V1.30.0.py、playbook.jsonl。步骤：选同题固定 3 次真实 A/B（web_hint 开/关），记录 web stage calls、context_score、coverage、tokens，并按 EML 双侧记账；达到 n_ev>=3 且 context 提升、成本可接受后自然晋升；验证：fast_gate + 对比 packed 指标。',
'prop-1792647593485-1135dd':'文件：元DGTF-V1.30.0.py、playbook.jsonl。步骤：对 all_actions_missing 同题补 1-2 次真跑，观察 action_hint 在 used 中是否 applied、actions 数量是否 >0；达到 _EML_PROMOTE_N>=3 后按既有晋升闸生效；验证：packed quality.actions 与 playbook n_ev。',
'prop-1792647593496-a17c3c':'文件：元DGTF-V1.30.0.py（layer1 duty/probe 逻辑）、dgtf_config.yaml。步骤：用同题对照 rounds_delta/carve_first 生效组 vs 关闭组，检查 layer1 standard_ok、citations、duty_S；仅在两组差异稳定且不损 coverage 时调整配置/prompt；验证：真实 packed 质量 + fast_gate/selftest。',
}
ok=[]; bad=[]
for pid,reason in resolve.items():
 try:
  r=post('/api/dsh/proposals/'+pid+'/resolve',{'action':'superseded','reason':reason})
  ok.append((pid,r.get('proposal',{}).get('status')))
 except Exception as e: bad.append((pid,str(e)[:120]))
for pid,reason in reject.items():
 try:
  r=post('/api/dsh/proposals/'+pid+'/resolve',{'action':'reject','reason':reason})
  ok.append((pid,r.get('proposal',{}).get('status')))
 except Exception as e: bad.append((pid,str(e)[:120]))
for pid,plan in plans.items():
 try:
  r=post('/api/dsh/proposals/'+pid+'/plan',{'plan':plan})
  ok.append((pid,'plan_updated'))
 except Exception as e: bad.append((pid,str(e)[:120]))
print('OK',len(ok)); print('STATUS',ok)
print('BAD',len(bad)); print(bad)
