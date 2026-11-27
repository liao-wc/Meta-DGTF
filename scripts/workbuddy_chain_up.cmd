@echo off
chcp 65001 >NUL
cd /d "D:\Meta-DGTF-道生三阶模型"
"local_model\envs\dgtf_llm_env\Scripts\python.exe" "scripts\workbuddy_chain_watchdog.py" --interval 20 >> "dgtf_memory\workbuddy_chain_watchdog_console.log" 2>&1
