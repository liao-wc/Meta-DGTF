# Reviewer 安装/生成类确定性认可（2026-11-29）

## 规则

```text
1) 修复类：
   目标含 修复/修补/修好
   + file_patch/write_run/file_write ok
   + verifier.ok
   → repair_patch_verified

2) 安装类：
   目标含 安装/依赖/工具链/软件包/pip install
   + shell rc=0 且命令含 pip install
     （或 output 含 Successfully installed）
   → install_shell_evidence

3) 生成类：
   目标含 生成/创建/导出/产出/绘制
   + shell rc=0 且命令含 savefig/save(/write_text/...
   + verifier.ok
   → artifact_generated
```

## 单测

```text
test_repair_patch_verified PASS
test_pip_install_verified PASS
test_generated_artifact_verified PASS
```

## 实际效果

```text
修复探针2：done attempts1
cowsay / qrcode / reportlab+pypdf / matplotlib：安装全部 done
QR 1150B、PDF 1356B、图表 20332B 均实际生成并验证。
```