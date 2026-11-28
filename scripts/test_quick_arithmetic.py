import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_app"))
from server import _quick_arithmetic

assert _quick_arithmetic("2+3") == 5
assert _quick_arithmetic("2加3等于几？只回答数字") == 5
print("QUICK_ARITHMETIC_TEST_OK")