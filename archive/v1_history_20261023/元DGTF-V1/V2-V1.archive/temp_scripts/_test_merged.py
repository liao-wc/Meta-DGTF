import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
p='D:/元DGTF-多模并行架构/local_model/models/Qwen2.5-0.5B-Instruct-merged-v1'
tok=AutoTokenizer.from_pretrained(p,trust_remote_code=True)
m=AutoModelForCausalLM.from_pretrained(p,dtype=torch.float16,trust_remote_code=True).to('cuda');m.eval()
sysmsg='你是元DGTF的调度规划器。阅读用户问题，输出严格 JSON：{"route": ["0","1","both","all"] 的子集, "rounds": {"0":int,"1":int,"both":int,"all":int}, "why": "不超过20字的理由"}。route 只放需要的层；rounds 给每层圈数（1-8）；不要输出 JSON 以外内容。'
text=tok.apply_chat_template([{'role':'system','content':sysmsg},{'role':'user','content':'为什么需要把事件记忆接入调度？'}],tokenize=False,add_generation_prompt=True)
ids=tok(text,return_tensors='pt').to('cuda')
with torch.no_grad(): g=m.generate(**ids,max_new_tokens=96,do_sample=False,pad_token_id=tok.pad_token_id)
print('OUT',tok.decode(g[0][ids['input_ids'].shape[1]:],skip_special_tokens=True))
