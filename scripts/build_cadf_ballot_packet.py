import hashlib
import json
from pathlib import Path

root = Path(r"D:\Meta-DGTF-道生三阶模型")
src = json.loads((root/"docs/context_ab_blind_latest.json").read_text(encoding="utf-8"))
rows = src.get("rows") or []
lines = ["# CADF 人工盲评包（10题，A/B随机）", "",
         "用途：降低人工盲评操作成本。请只看问题与 A/B 两个回答，不参考 expected。", "",
         "投票入口：App https://127.0.0.1:8765 → Super Agent 面板 → CADF 盲评。", "",
         "当前人工票数：0；满 10 票后再决定是否开启灰度。", ""]
mapping = {}
for i, r in enumerate(rows[:10], 1):
    seed = hashlib.sha1(("cadf|" + str(r.get("id") or i)).encode()).hexdigest()
    swapped = ((int(seed[:2], 16) + i) % 2 == 1)
    first = str(r.get("pruned_answer") if swapped else r.get("baseline_answer") or "")
    second = str(r.get("baseline_answer") if swapped else r.get("pruned_answer") or "")
    mapping[str(r.get("id") or i)] = {
        "A": "pruned" if swapped else "baseline",
        "B": "baseline" if swapped else "pruned"}
    lines += ["## 第 %d 题" % i, "",
              "**问题**", "", str(r.get("question") or ""), "",
              "**A 回答**", "", first[:1200], "",
              "**B 回答**", "", second[:1200], "",
              "**你的选择**：A / B / 平局", ""]
out = root/"docs/cadf_ballot_packet.md"
out.write_text("\n".join(lines), encoding="utf-8")
(root/"docs/cadf_ballot_mapping.json").write_text(
    json.dumps({"schema": "dgtf.cadf_ballot_mapping.v1", "mapping": mapping},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", out, "cases", min(10, len(rows)), "swapped", sum(
    1 for v in mapping.values() if v["A"] == "pruned"))
