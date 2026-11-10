import os,time
os.environ['HF_ENDPOINT']='https://hf-mirror.com'; os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import snapshot_download
t=time.time()
p=snapshot_download('Qwen/Qwen2.5-1.5B-Instruct', local_dir='D:/dgtf_models/Qwen2.5-1.5B-Instruct', local_dir_use_symlinks=False)
print('DOWNLOADED',p,'sec',round(time.time()-t,1))
