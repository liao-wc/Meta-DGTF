import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import browser_auto

r = browser_auto.goto("")
assert r.get("ok") is False and r.get("error") == "url_required", r
r = browser_auto.fill("", "x")
assert r.get("ok") is False and r.get("error") == "selector_required", r
print("BROWSER_VALIDATION_OK")