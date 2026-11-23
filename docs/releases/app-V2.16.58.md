# App V2.16.58（2026-11-24）

## 硬件身体画像 + 反馈自修复
- 新增 hardware_body.py：测量 CPU/内存/磁盘读写/GPU/屏幕，生成 body_profile.json 与算力建议 workers。
- 实测：12 逻辑核/6 物理核、31.88GB 内存、磁盘写 1215MB/s 读 232MB/s、GTX 1660 Ti 4GB、1920×1080。
- 接入 AutonomyLoop 每小时刷新；新增 GET /api/self/body_profile；心跳包含 body 摘要；Self 能力 hardware_body。
- self_tooling.tick 在工具检查失败时自动调用 failure_repair 修复并重试一次。

## 边界
- 基准测试使用 16MB 临时文件，测完删除；只在本机执行。