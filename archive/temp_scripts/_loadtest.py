import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
p='D:/dgtf_models/Qwen2.5-0.5B-Instruct'
print('CUDA',torch.cuda.is_available(),torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')
tok=AutoTokenizer.from_pretrained(p,trust_remote_code=True)
m=AutoModelForCausalLM.from_pretrained(p,torch_dtype=torch.float16,trust_remote_code=True).to('cuda')
print('LOADED',sum(x.numel() for x in m.parameters())/1e6,'M','MEM',round(torch.cuda.memory_allocated()/1e9,2),'GB')
print('PAD',tok.pad_token,tok.eos_token)
print(tok.apply_chat_template([{'role':'user','content':'你好'}],tokenize=False,add_generation_prompt=True)[:200])
