# 专用工程代理验收

- score: 10/11 = 90.9%

- [OK] health: {"version": "2.16.440", "warnings": [], "balance": 2.35}
- [OK] agent_codebase: {"ok": true, "adapter": "tool_loop_fastpath", "step_count": 1}
- [OK] tool_catalog: {"count": 23, "read_only": 19}
- [OK] audit: {"recent": 20}
- [OK] long_task_checkpoint: {"task_id": "acc_032237", "run_ok": true, "status": "done"}
- [OK] release_history: {"ok": true}
- [OK] release_dry_run: {"returncode": 0, "tail": "Y-RUN pending-block: <!-- AUTO:RELEASE_STATUS:BEGIN --> | 最后发布：App 2.16.441（2026-12-03） | <!-- AUTO:RELEASE_STATUS:END -->\nDRY-RUN pending-outside-lines: 332（标记区外待发布清单/人工批注保留）\nDRY-RUN changelog: would-add（幂等，已存在同版本条目不重复插入）\nDRY-RUN 写盘后将同步 README 数字并跑 app_version_check；任一失败即阻断发布\nDRY-RUN 未写入任何文件、未创建备份\n"}
- [FAIL] rollback_restore_sandbox: "UnboundLocalError: cannot access local variable 'snaps' where it is not associated with a value"
- [OK] write_test_chain: {"write": [true, true], "tests": true, "returncode": 0}
- [OK] release_snapshot: {"count": 38, "latest": "20261203_031707", "manifest_files": 10}
- [OK] eval_artifact: {"count": 15, "latest": "agent_eval_loop_20261203_032140.json"}
