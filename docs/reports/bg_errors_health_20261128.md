# 后台异常健康检查（2026-11-28）

## 新增

```text
_bg_errors_snapshot()
checks.bg_errors
health.warnings 含 bg_errors 时表示后台异常
payload.bg_errors：ok/count/last/size
```

## 实测

```text
无异常：warnings=[]，bg_errors={ok:true,count:0}
注入 probe 后：warnings=[bg_errors]，count=1
删除 probe 后：warnings=[]，ok=true
```

## 意义

tick 静默失败不再只靠日志文件；健康检查可直接暴露。