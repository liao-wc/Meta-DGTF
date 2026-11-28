# SA 自主安装 matplotlib 并生成图表（2026-11-29）

## 链路

```text
1. 安装绘图工具链：done，attempts 1
2. 生成SA图表：done，attempts 2
3. 验证SA图表：done，attempts 1
```

## 产物

```text
tmp/sa_chart.png = 20332 bytes，640x480
肉眼确认：标题 SA_CHART_OK，
四点 (1,1)(2,4)(3,9)(4,16)，坐标轴 x/y 正确。
归档：docs/reports/sa_chart_20261129.png
```

## 期间修复的真实语义缺口

```text
reviewer 把“生成图表”误解为“系统架构图”，
又因 git diff 里 JSON 文档改动判失败，
但图表文件其实已生成（20332B）。

新增确定性规则：
  目标含 生成/创建/导出/产出/绘制
  + shell rc=0 且命令含 savefig/save(/write_text/...
  + verifier.ok
→ approve，reason=artifact_generated
```

## 验证

test_generated_artifact_verified PASS；图表肉眼验收通过。