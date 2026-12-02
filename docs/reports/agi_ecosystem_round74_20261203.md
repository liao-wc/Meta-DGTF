# AGI 生态闭环 · 第 74 轮：官方 n=270 + 浏览器表单输入

## A5 官方 prompt 扩大

```text
offset 500 n=100: judge 62%（CI 52.2–70.9）
offset 600 n=100: judge 50%（CI 40.4–59.6）
合并 n=270:      judge 48.1%（CI 42.3–54.1）
```

结论：

- 四个子集差异大（15%–62%）；
- 48.1% 是当前官方口径的保守合并估计；
- 不能挑单个高值当总体水平。

## A2 浏览器表单输入

新增：

```text
web_research.browser_type
agent_loop browser_type 工具
浏览器填写 <url> <selector> 内容: <text> 快路径
```

实测：

```text
selenium web-form 输入 hello → value=hello
browser 评测 6/6 = 100%
App 2.16.444 工具数 25
```

## 状态

```text
APP 2.16.444
warnings=[]
pending=0
余额 ¥10.73
```

## 测试

```text
38 passed
```