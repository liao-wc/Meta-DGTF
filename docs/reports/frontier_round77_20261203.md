# 前沿路线 · 第 77 轮：真实 SWE-bench 9/9

## 新实例 psf__requests-2148

- base commit fe693c49…
- 问题：Response.iter_content 读取 raw stream 时 socket.error 泄漏
- 离线测试：mock raw.stream 抛 socket.error
  期望 requests.exceptions.ConnectionError
- before=False（裸 socket.error）

## 修复

- models.py 导入 socket / ConnectionError
- generate() 异常链新增 except socket.error → ConnectionError
- 10 steps，43.3s，after=True，无回滚

## 汇总

- requests×6 + flask×3 = 9/9
- swebench_real_lite：100%（CI 70.1–100）

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥28.31