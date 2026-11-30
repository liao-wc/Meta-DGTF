# SA 依赖审计修复（Round 125，2026-11-30）

## 问题
```text
SA 自我审计仍报缺失：
  exe:ffmpeg
  jq:cli
  ffmpeg:cli
但本机 winget 已安装 ffmpeg/jq，且 where 可见。
审计把依赖路径硬编码为 D:\DGTF_runtime_deps\bin。
```

## 修复
```text
capability_audit：
  exe:ffmpeg 失败时回退 shutil.which("ffmpeg")；
  jq:cli 硬编码路径不存在时回退 shutil.which("jq")；
  ffmpeg:cli 同样回退 shutil.which("ffmpeg")。
```

## 实测
```text
exe:ffmpeg：ok=true，winget ffmpeg 9.1
jq:cli：ok=true，jq-1.8.2
ffmpeg:cli：ok=true
remaining missing：module:jq、content:day2_real、content:day3_real
```

## 边界
```text
只读审计修复，不改依赖安装；
Douyin 内容缺失按约束不操作。
普通模式未动。
```

## 当前
```text
App：2.16.175
warnings：[]
```