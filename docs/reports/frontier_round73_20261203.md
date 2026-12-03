# 前沿路线 · 第 73 轮：browser_probe 主动探测

## 前沿检索

- Probe to Act（P2A）：点击前主动探测 DOM/视觉，降低误点；
- 结论：给浏览器工具加元素元数据探测。

## 新工具 browser_probe

参数：{url, selector}
返回：
- tag / text
- rect (x,y,width,height)
- displayed / enabled
- attrs (id,name,type,href,value,aria-label,placeholder,class)
- text_body

工具数：47

## 本地验证

auth 页面：
- #submit → button，displayed=true，rect.width>0
- #user → input，displayed=true
- 2/2 通过（CI 34.2–100）

## 发布

APP 2.16.493
warnings=[]
pending=0
余额 ¥29.44

## 下一步

- P3：真实站点/截图+DOM 融合
- P2：更多真实 issue
- P5：多智能体基础