import os,sys,time
os.environ['HF_ENDPOINT']='https://hf-mirror.com'
import torch
print('TORCH',torch.__version__,'CUDA',torch.cuda.is_available(),torch.version.cuda)
if torch.cuda.is_available(): print('GPU',torch.cuda.get_device_name(0))
from huggingface_hub import snapshot_download
t=time.time()
p=snapshot_download('Qwen/Qwen2.5-0.5B-Instruct', local_dir='D:/dgtf_models/Qwen2.5-0.5B-Instruct', local_dir_use_symlinks=False)
print('DOWNLOADED',p,'sec',round(time.time()-t,1))
