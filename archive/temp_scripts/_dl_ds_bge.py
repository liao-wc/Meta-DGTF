import os,subprocess,time
os.environ['HF_ENDPOINT']='https://hf-mirror.com'; os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import snapshot_download
# BGE（小）
p=snapshot_download('BAAI/bge-small-zh-v1.5', local_dir='D:/dgtf_models/bge-small-zh-v1.5', local_dir_use_symlinks=False)
print('BGE_OK',p,flush=True)
# DeepSeek 权重直接下载 + 小文件
out='D:/dgtf_models/DeepSeek-R1-Distill-Qwen-1.5B'
os.makedirs(out,exist_ok=True)
url='https://hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B/resolve/main/model.safetensors?download=true'
r=subprocess.run(['curl.exe','-L','--retry','3','--retry-delay','5','-o',os.path.join(out,'model.safetensors'),url])
print('DS_WEIGHT_EXIT',r.returncode,flush=True)
# 小文件用 snapshot（不下载大权重）
snapshot_download('deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B', local_dir=out,
                  local_dir_use_symlinks=False, allow_patterns=['*.json','*.txt','*.md','LICENSE','.gitattributes'])
print('DS_OK',out,flush=True)
