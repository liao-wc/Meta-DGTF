import sys
from pathlib import Path
import importlib.util

spec = importlib.util.spec_from_file_location(
    "dgtf", "DGTF v6.65.py"
)
dgtf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dgtf)

ws = dgtf.WebSearch({"provider": "baidu", "api_key": "", "max_results": 5})

query = "GPT-5 是什么时候发布的？"
print(f"查询: {query}")
print("=" * 60)

# 直接调底层解析（绕过质量检测）
try:
    raw = ws._search_baidu(query)
    print(f"百度原始返回 {len(raw)} 条：")
    for i, r in enumerate(raw, 1):
        print(f"\n[{i}] {r.get('title', '')}")
        print(f"    URL: {r.get('url', '')[:80]}")
        print(f"    snippet: {r.get('snippet', '')[:150]}")
except Exception as e:
    print(f"百度调用失败: {e}")

print()
print("=" * 60)

# 完整调用（含质量检测）
results = ws.search(query)
print(f"质量检测后返回 {len(results)} 条")