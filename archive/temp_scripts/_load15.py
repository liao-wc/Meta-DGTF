import torch, json
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import LoraConfig, get_peft_model
p='D:/dgtf_models/Qwen2.5-1.5B-Instruct'
print('CUDA',torch.cuda.is_available())
tok=AutoTokenizer.from_pretrained(p,trust_remote_code=True)
if tok.pad_token is None: tok.pad_token=tok.eos_token
m=AutoModelForCausalLM.from_pretrained(p,dtype=torch.float16,trust_remote_code=True).to('cuda')
print('LOAD_MEM_GB',round(torch.cuda.memory_allocated()/1e9,2))
m.gradient_checkpointing_enable(); m.config.use_cache=False
lc=LoraConfig(r=8,lora_alpha=16,target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'],lora_dropout=0.05,bias='none',task_type='CAUSAL_LM')
m=get_peft_model(m,lc); m.print_trainable_parameters()
print('LORA_MEM_GB',round(torch.cuda.memory_allocated()/1e9,2))
text='问题：元DGTF四层是什么？\n回答：'
ids=tok(text,return_tensors='pt').to('cuda')
m.train()
with torch.cuda.amp.autocast():
 out=m(input_ids=ids['input_ids'],labels=ids['input_ids'])
print('FORWARD_OK loss',float(out.loss),'PEAK_GB',round(torch.cuda.max_memory_allocated()/1e9,2))
