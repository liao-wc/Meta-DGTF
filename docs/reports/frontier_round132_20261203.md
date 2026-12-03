# 前沿路线 · 第 132 轮：grounding 验证入证据链 5/5

## 新能力

_grounding_verified_ok(steps)：
- vision_ground.verified == false → 证据无效
- vision_verify_bbox.match == false → 证据无效

多智能体：
- 每个子任务保留 tools 步骤（tool + result）
- postcheck 增加 grounding_unverified 标记
- 失败证据不再只靠最终 verifier 兜底

## 评测

1. 无工具步骤 → ok
2. vision_ground verified=true → ok
3. vision_ground verified=false → 拒绝
4. vision_verify_bbox match=true → ok
5. vision_verify_bbox match=false → 拒绝

5/5 = 100%（CI 56.6–100）

## 发布

APP 2.16.524
warnings=[]
pending=0
余额 ¥17.14

## 限制

- verified=true 也可能是 VLM 误判
- 仅 vision_ground/vision_verify_bbox 两类工具
- 步骤截断 20 条，极长轨迹可能漏检