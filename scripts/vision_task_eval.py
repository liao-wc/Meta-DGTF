# -*- coding: utf-8 -*-
"""Multimodal baseline tasks on local Qwen2.5-VL (controlled images)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "dgtf_memory" / "evals" / "vision_tasks"
OUT.mkdir(parents=True, exist_ok=True)


def images():
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 44)
    small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 30)

    p1 = OUT / "read.png"
    img = Image.new("RGB", (1000, 300), "white")
    ImageDraw.Draw(img).text((50, 110), "ALPHA BETA 42", fill="black", font=font)
    img.save(p1)

    p2 = OUT / "buttons.png"
    img = Image.new("RGB", (1000, 500), "white")
    d = ImageDraw.Draw(img)
    boxes = {"Submit": (80, 180, 300, 260),
             "Cancel": (340, 180, 560, 260),
             "Help": (600, 180, 780, 260)}
    for name, (x0, y0, x1, y1) in boxes.items():
        d.rectangle((x0, y0, x1, y1), outline="black", width=3,
                    fill="#e8eefc")
        d.text((x0 + 35, y0 + 18), name, fill="black", font=small)
    img.save(p2)

    p3 = OUT / "shapes.png"
    img = Image.new("RGB", (900, 400), "white")
    d = ImageDraw.Draw(img)
    d.ellipse((80, 100, 300, 320), fill="red")
    d.rectangle((520, 120, 800, 300), fill="blue")
    img.save(p3)

    p4 = OUT / "icons.png"
    img = Image.new("RGB", (1000, 500), "white")
    d = ImageDraw.Draw(img)
    d.ellipse((80, 120, 320, 360), fill="red")
    d.rectangle((420, 140, 680, 340), fill="blue")
    d.polygon([(820, 340), (900, 160), (980, 340)], fill="green")
    img.save(p4)

    p5 = OUT / "icons2.png"
    img = Image.new("RGB", (1000, 450), "white")
    d = ImageDraw.Draw(img)
    d.ellipse((80, 120, 320, 360), fill="#7b2cbf")
    d.rectangle((420, 140, 680, 340), fill="#ffd60a")
    d.polygon([(760, 340), (870, 130), (980, 340)], fill="#00b050")
    img.save(p5)
    return p1, p2, p3, boxes, p4, p5


def main():
    from dgtf_super_agent.src import vision
    p1, p2, p3, boxes, p4, p5 = images()
    rows = []

    def add(name, ok, detail):
        rows.append({"task": name, "ok": bool(ok), "detail": detail})

    t = time.time()
    r = vision.describe_image(str(p1), "Read all text in the image. "
                                       "Answer only the text.")
    txt = str(r.get("text") or "")
    add("read_text", "ALPHA" in txt.upper() and "42" in txt,
        {"text": txt[:200], "provider": r.get("provider"),
         "elapsed_s": round(time.time() - t, 1), "ok_api": r.get("ok")})

    for target in ("Submit", "Cancel"):
        t = time.time()
        g = vision.ground_image(str(p2), target)
        box = g.get("bbox") or {}
        exp = boxes[target]
        cx = float(box.get("x", 0)) + float(box.get("width", 0)) / 2
        cy = float(box.get("y", 0)) + float(box.get("height", 0)) / 2
        inside = (exp[0] - 30 <= cx <= exp[2] + 30 and
                  exp[1] - 30 <= cy <= exp[3] + 30)
        add("ground_" + target.lower(), bool(g.get("ok")) and inside,
            {"target": target, "bbox": box, "center": [cx, cy],
             "expected": exp, "inside": inside,
             "elapsed_s": round(time.time() - t, 1),
             "provider": g.get("provider")})

    t = time.time()
    r = vision.describe_image(str(p2), "How many buttons are there and what "
                                       "are their labels? Be concise.")
    txt = str(r.get("text") or "")
    add("buttons_semantics",
        ("3" in txt and "Submit" in txt and "Cancel" in txt and
         "Help" in txt), {"text": txt[:300],
                          "elapsed_s": round(time.time() - t, 1),
                          "provider": r.get("provider")})

    t = time.time()
    r = vision.describe_image(str(p3), "Describe the shapes and colors in "
                                       "this image briefly.")
    txt = str(r.get("text") or "")
    low = txt.lower()
    add("shapes", ("red" in low or "红" in txt) and
        ("blue" in low or "蓝" in txt),
        {"text": txt[:300], "elapsed_s": round(time.time() - t, 1),
         "provider": r.get("provider")})

    icon_boxes = {"red circle": (80, 120, 320, 360),
                  "blue square": (420, 140, 680, 340)}
    for target in ("red circle", "blue square"):
        t = time.time()
        g = vision.ground_image(str(p4), target)
        box = g.get("bbox") or {}
        exp = icon_boxes[target]
        cx = float(box.get("x", 0)) + float(box.get("width", 0)) / 2
        cy = float(box.get("y", 0)) + float(box.get("height", 0)) / 2
        inside = (exp[0] - 20 <= cx <= exp[2] + 20 and
                  exp[1] - 20 <= cy <= exp[3] + 20)
        add("ground_icon_" + target.replace(" ", "_"), inside,
            {"target": target, "bbox": box, "center": [cx, cy],
             "expected": exp, "inside": inside,
             "elapsed_s": round(time.time() - t, 2),
             "provider": g.get("provider")})

    icon2_boxes = {"purple circle": (80, 120, 320, 360),
                   "yellow square": (420, 140, 680, 340),
                   "green triangle": (760, 130, 980, 340)}
    for target in ("purple circle", "yellow square", "green triangle"):
        t = time.time()
        g = vision.ground_image(str(p5), target)
        box = g.get("bbox") or {}
        exp = icon2_boxes[target]
        cx = float(box.get("x", 0)) + float(box.get("width", 0)) / 2
        cy = float(box.get("y", 0)) + float(box.get("height", 0)) / 2
        inside = (exp[0] - 25 <= cx <= exp[2] + 25 and
                  exp[1] - 25 <= cy <= exp[3] + 25)
        add("ground_icon2_" + target.replace(" ", "_"), inside,
            {"target": target, "bbox": box, "center": [cx, cy],
             "expected": exp, "inside": inside,
             "elapsed_s": round(time.time() - t, 2),
             "provider": g.get("provider")})

    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.vision.tasks.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "provider": vision.provider_status(),
           "n": len(rows), "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_tasks_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    md = ["# 本地视觉任务集", "",
          "- provider: %s" % out["provider"].get("provider"),
          "- n=%d pass=%d" % (len(rows), passed), "",
          "| task | ok | detail |", "|---|---|---|"]
    for x in rows:
        md.append("| %s | %s | %s |" % (
            x["task"], x["ok"],
            json.dumps(x["detail"], ensure_ascii=False)[:220]))
    fp.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"n": len(rows), "pass": passed, "out": str(fp)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
