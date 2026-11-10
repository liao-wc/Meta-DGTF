from pathlib import Path

p = Path("元DGTF-V1.21.12.py")
s = p.read_text(encoding="utf-8")

if "plain_speak" in s:
    print("源文件已有 plain_speak，无需改动。")
    raise SystemExit(0)

old = '        "show_dual_judge": True,\n        "self_check": True,'
new = ('        "show_dual_judge": True,\n'
       '        "self_check": True,\n'
       '        # v1.21.13 [fixes15-A1] 展示层开关（默认关）\n'
       '        "plain_speak": False,\n'
       '        "layer_summary": False,')

n = s.count(old)
print(f"锚点命中次数：{n}")

if n == 1:
    p.write_text(s.replace(old, new), encoding="utf-8")
    print("已改，写回源文件。")
elif n == 0:
    # 兜底：只匹配 self_check 行
    old2 = '        "self_check": True,'
    n2 = s.count(old2)
    print(f"两行锚点未命中，回退到单行 self_check：{n2} 次")
    if n2 == 1:
        new2 = ('        "self_check": True,\n'
                '        # v1.21.13 [fixes15-A1] 展示层开关（默认关）\n'
                '        "plain_speak": False,\n'
                '        "layer_summary": False,')
        p.write_text(s.replace(old2, new2), encoding="utf-8")
        print("已用单行锚点改，写回源文件。")
    else:
        print("单行也命中多/0 次，请手工检查。")
else:
    print(f"锚点出现 {n} 次，不唯一，请手工检查。")