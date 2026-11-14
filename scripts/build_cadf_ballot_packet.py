import json
from pathlib import Path
root = Path(r"D:\Meta-DGTF-道生三阶模型")
src = json.loads((root/"docs/context_ab_blind_latest.json").read_text(encoding="utf-8"))
rows = src.get("rows") or []
lines = ["# CADF 人工盲评包（10题）", "",
         "用途：降低人工盲评操作成本。请只看问题与 A/B 两个回答，不参考 expected。", "",
         "投票入口：App https://127.0.0.1:8765 → Super Agent 面板 → CADF 盲评。", "",
         "当前人工票数：0；满 10 票后再决定是否开启灰度。", ""]
for i, r in enumerate(rows[:10], 1):
    lines += ["## 第 %d 题" % i, "",
              "**问题**", "", str(r.get("question") or ""), "",
              "**A 回答**", "", str(r.get("baseline_answer") or "")[:1200], "",
              "**B 回答**", "", str(r.get("pruned_answer") or "")[:1200], "",
              "**你的选择**：A / B / 平局", ""]
out = root/"docs/cadf_ballot_packet.md"
out.write_text("\n".join(lines), encoding="utf-8")
print("wrote", out, "cases", min(10, len(rows)))
