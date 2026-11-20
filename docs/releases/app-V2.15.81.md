# App V2.15.81（2026-11-20）

## 全局性能优化 Round 10（产物批量导出 + 面板聚合缓存）
- /api/export/outputs：原来每条记录都 glob 一次 outputs/（4167 文件 × 300 条），
  实测 6.9s / 6.7MB。改为一次 os.scandir 建排序名字表 + bisect 前缀区间找旁挂
  文件，匹配语义与 glob(stamp+"*") 一致。
- /api/agent/closed_loop/queue（320ms/418KB）、sa_eml（99ms）延长缓存；
  missions / critiques / workers / improvement_actions 加 5s 展示缓存。
- 均为只读聚合缓存，不改接口字段。

## 验证
- 导出 zip 文件名/内容语义不变（同名旁挂全带）；收尾跑 App 全检/系统检查/门禁。
