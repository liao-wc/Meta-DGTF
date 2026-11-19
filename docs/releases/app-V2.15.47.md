# App V2.15.47（2026-11-19）

## SA 真实能力实机验证 + 选择留痕
- live chat：14.19s，sa_core，真实回答。
- live file read：9.26s，task_class=tool，读取 acceptance_latest 回答 40/9/0，tool://read_file 证据。
- backup create：2.97s，dgtf_backup_20261119_215317.dgtfbak。
- backup verify：150 files，bad=[]。
- route trace 回填 effective_backend/fast_path/selection_reason：
  plan=dsh → actual=sa_core（fast_answer / sa_core_tool）。
- diagnostics：profile=standard，permission=danger-full-access，circuit 动态。

## 验证
- real_capability_live 6/6 PASS
- quick gate