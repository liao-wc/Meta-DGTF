import sys
from pathlib import Path

f = Path(sys.argv[1])
text = f.read_text(encoding="utf-8")
fixes = 0

for name, sig in [
    ("_extract_items", "    def _extract_items(text: str) -> List[dict]:"),
    ("_is_ing_complete", "    def _is_ing_complete(text: str) -> bool:"),
]:
    if sig not in text:
        print(f"○ 找不到 {name}，跳过")
        continue
    idx = text.find(sig)
    before = text[max(0, idx - 30):idx]
    if "@staticmethod" in before:
        print(f"○ {name} 已有 @staticmethod")
        continue
    text = text[:idx] + "    @staticmethod\n" + text[idx:]
    fixes += 1
    print(f"✓ 已为 {name} 补上 @staticmethod")

if fixes:
    f.write_text(text, encoding="utf-8")
    print(f"\n✓ 共修复 {fixes} 处，已保存")
else:
    print("\n○ 无需修复")