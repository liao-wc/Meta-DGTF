import sys

sys.path.insert(0, r"D:\Meta-DGTF-道生三阶模型\dgtf_memory\evals\work\repo_swe2317")
import requests

m = requests.Request(b"GET", "http://x").prepare().method
print("METHOD", type(m).__name__, repr(m))
