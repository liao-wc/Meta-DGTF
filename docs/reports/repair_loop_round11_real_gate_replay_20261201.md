# 续作第11轮：真实产物答案门回放与全链回归

## 真实产物

- outputs/patrol_20261201_economy_fixver.md
- 问题含 PMI 49.4%/49.7%/50.x。
- 答案正文含 49.4。

## 回放结果

- relevance verdict=ok。
- reason=“数字锚 '49.4' 命中答案（数值归一比较）”。
- 与修复前子串判据相比，中文/单位/小数/全角均归一。

## 回归

- 全量审计：65 项，0 fail。
- 执行链路：backend_total=12，native=12，effective=12，active=12。
- all_owned_by_sa=true。
- health warnings=[]。
- pending=0，人工门=1，外部门=2。
- 余额 ¥18.12。

## 结论

答案门修复在真实产物上验证通过，全链路无回归。