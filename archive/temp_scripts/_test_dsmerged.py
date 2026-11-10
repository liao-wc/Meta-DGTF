import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
p='D:/元DGTF-多模并行架构/local_model/models/DeepSeek-R1-Distill-Qwen-1.5B-merged-v1'
tok=AutoTokenizer.from_pretrained(p,trust_remote_code=True)
m=AutoModelForCausalLM.from_pretrained(p,dtype=torch.float16,trust_remote_code=True).to('cuda');m.eval()
q='只输出 JSON：{"route":["0"],"rounds":{"0":2},"why":"测试"}'
ids=tok(q,return_tensors='pt').to('cuda')
with torch.no_grad():g=m.generate(**ids,max_new_tokens=64,do_sample=False,pad_token_id=tok.pad_token_id)
print(tok.decode(g[0][ids['input_ids'].shape[1]:],skip_special_tokens=True))
